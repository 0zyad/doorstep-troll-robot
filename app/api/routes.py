"""
app/api/routes.py
FastAPI route definitions for the Doorstep Troll Robot.
Serves the web frontend, provides status/config endpoints, simulation
controls, and the main WebSocket endpoint.
"""

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

# Module-level references — injected by main.py after startup
_state_machine = None
_ws_manager = None
_event_bus = None
_config = None
_camera = None
_start_time = time.time()


def inject_dependencies(state_machine, ws_manager, event_bus, config, camera=None):
    """Called from main.py to inject live singletons into the routes module."""
    global _state_machine, _ws_manager, _event_bus, _config, _camera
    _state_machine = state_machine
    _ws_manager = ws_manager
    _event_bus = event_bus
    _config = config
    _camera = camera


# ── Static file serving ───────────────────────────────────────────────────────

@router.get("/")
async def serve_index():
    """Serve the iPad web app entry point."""
    web_dir = Path(__file__).parent.parent.parent / "web"
    index_path = web_dir / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="index.html not found")
    return FileResponse(str(index_path), media_type="text/html")


# ── Health / Status ───────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    """Quick health check."""
    uptime = round(time.time() - _start_time, 1)
    state_name = _state_machine.ctx.current_state.name if _state_machine else "unknown"
    return {
        "status": "ok",
        "uptime_seconds": uptime,
        "state": state_name,
        "simulation_mode": _config.SIMULATION_MODE if _config else False,
        "connected_clients": _ws_manager.connection_count if _ws_manager else 0,
    }


@router.get("/status")
async def status():
    """Full system status snapshot."""
    if _state_machine is None:
        return JSONResponse({"error": "not initialised"}, status_code=503)

    s = _state_machine.get_status()
    s["uptime_seconds"] = round(time.time() - _start_time, 1)
    s["connected_clients"] = _ws_manager.connection_count
    s["simulation_mode"] = _config.SIMULATION_MODE
    return s


@router.get("/config")
async def get_config():
    """Return non-sensitive configuration."""
    if _config is None:
        return {}
    return _config.summary()


# ── MJPEG camera stream ───────────────────────────────────────────────────────

async def _mjpeg_generator():
    """Yield MJPEG frames from the camera at ~10 fps."""
    try:
        import cv2
    except ImportError:
        return

    interval = 1 / 10  # 10 fps is plenty for a preview
    while True:
        frame = _camera.get_frame() if _camera else None
        if frame is not None:
            small = cv2.resize(frame, (320, 180))
            ret, buf = cv2.imencode('.jpg', small, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ret:
                yield (
                    b'--frame\r\n'
                    b'Content-Type: image/jpeg\r\n\r\n'
                    + buf.tobytes()
                    + b'\r\n'
                )
        await asyncio.sleep(interval)


@router.get("/video_feed")
async def video_feed():
    """Live MJPEG stream from the camera (320×180 @ ~10 fps)."""
    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ── Simulation controls ───────────────────────────────────────────────────────

class SimTriggerRequest(BaseModel):
    action: str
    data: Dict[str, Any] = {}


@router.post("/sim/trigger")
async def sim_trigger(req: SimTriggerRequest):
    """
    Fire a simulation event.
    Actions: person_enter | person_leave | increase_suspicion | speak_transcript
    """
    if _state_machine is None:
        raise HTTPException(status_code=503, detail="State machine not ready")

    valid_actions = {
        "person_enter", "person_leave",
        "increase_suspicion", "speak_transcript",
    }
    if req.action not in valid_actions:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown action '{req.action}'. Valid: {sorted(valid_actions)}",
        )

    logger.info("Sim trigger via REST: action=%s data=%s", req.action, req.data)

    from app.services.event_bus import Event, EventType
    payload = {"action": req.action, **req.data}
    await _event_bus.publish(Event(type=EventType.SIM_TRIGGER, data=payload))

    return {"status": "ok", "action": req.action}


@router.post("/sim/scenario")
async def sim_scenario():
    """
    Run a full demonstration scenario in the background:
    1. Person arrives
    2. Suspicion rises over 5 seconds
    3. Active roasting for 15 seconds
    4. Person departs
    """
    if _state_machine is None:
        raise HTTPException(status_code=503, detail="State machine not ready")

    async def _run_scenario():
        from app.services.event_bus import Event, EventType

        async def trigger(action: str, delay: float = 0):
            if delay:
                await asyncio.sleep(delay)
            await _event_bus.publish(Event(
                type=EventType.SIM_TRIGGER,
                data={"action": action},
            ))

        logger.info("Starting simulation scenario")
        await trigger("person_enter")
        await asyncio.sleep(3)
        await trigger("increase_suspicion")
        await asyncio.sleep(2)
        await trigger("increase_suspicion")
        await asyncio.sleep(15)
        await trigger("person_leave")
        logger.info("Simulation scenario complete")

    asyncio.create_task(_run_scenario())
    return {"status": "scenario_started"}


# ── WebSocket endpoint ────────────────────────────────────────────────────────

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Main WebSocket connection for iPad clients.

    On connect: sends current system state snapshot.
    On message: routes transcript and sim_trigger messages to state machine.
    """
    if _ws_manager is None:
        await websocket.close(code=1011)
        return

    client_id = await _ws_manager.connect(websocket)

    # Send current state immediately on connect
    try:
        if _state_machine:
            state_snap = _state_machine.get_status()
            await websocket.send_json({
                "type": "state_snapshot",
                "data": state_snap,
                "timestamp": time.time(),
            })
    except Exception as exc:
        logger.warning("Failed to send initial state to %s: %s", client_id, exc)

    try:
        while True:
            raw = await websocket.receive_text()
            await _handle_ws_message(client_id, raw)
    except WebSocketDisconnect:
        logger.info("Client %s disconnected", client_id)
    except Exception as exc:
        logger.error("WebSocket error for %s: %s", client_id, exc)
    finally:
        await _ws_manager.disconnect(websocket)


async def _handle_ws_message(client_id: str, raw: str) -> None:
    """Parse and route an incoming WebSocket message."""
    try:
        msg = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON from %s: %s", client_id, raw[:80])
        return

    msg_type = msg.get("type", "")
    data = msg.get("data", {})

    if msg_type == "transcript":
        text = data.get("text", "")
        if text and _state_machine:
            from app.services.event_bus import Event, EventType
            await _event_bus.publish(Event(
                type=EventType.TRANSCRIPT_RECEIVED,
                data={"text": text, "confidence": data.get("confidence", 1.0)},
            ))

    elif msg_type == "sim_trigger":
        action = data.get("action", "")
        if action and _event_bus:
            from app.services.event_bus import Event, EventType
            await _event_bus.publish(Event(
                type=EventType.SIM_TRIGGER,
                data={"action": action},
            ))

    elif msg_type == "ping":
        pass  # keep-alive, no response needed

    else:
        logger.debug("Unhandled WS message type from %s: %s", client_id, msg_type)
