"""
app/main.py
Doorstep Troll Robot — FastAPI application entry point.
Initialises and wires together all system components, then starts uvicorn.
"""

import asyncio
import logging
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# ── Local imports ──────────────────────────────────────────────────────────────
from app.config import config
from app.services.event_bus import event_bus
from app.comms.websocket_manager import ws_manager
from app.suspicion import SuspicionEngine
from app.dialogue.providers import create_dialogue_provider
from app.dialogue.manager import DialogueManager
from app.state_machine import TrollStateMachine
from app.services.tts import create_tts_service
from app.vision.camera import create_camera
from app.vision.detector import PersonDetector
from app.vision.zones import ZoneMonitor
from app.api.routes import router, inject_dependencies
from app.services.event_bus import Event, EventType

# Configure logging
config.configure_logging()
logger = logging.getLogger(__name__)

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Doorstep Troll Robot",
    description="UNIT-7 — Local AI doorstep deterrence system",
    version="1.0.0",
)

# Allow all origins (local network only; no auth required)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static web files
web_dir = config.WEB_DIR
if web_dir.exists():
    app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")
    logger.info("Serving static files from: %s", web_dir)
else:
    logger.warning("Web directory not found: %s", web_dir)

# Include API routes
app.include_router(router)

# ── Global singletons (populated in startup) ───────────────────────────────────
_camera = None
_detector = None
_zone_monitor = None
_suspicion_engine = None
_dialogue_manager = None
_state_machine = None
_tts_service = None
_background_tasks: list = []


# ── Application lifecycle ──────────────────────────────────────────────────────

@app.on_event("startup")
async def startup_event():
    global _camera, _detector, _zone_monitor
    global _suspicion_engine, _dialogue_manager, _state_machine, _tts_service

    logger.info("=" * 60)
    logger.info("UNIT-7 Doorstep Troll Robot — starting up")
    logger.info("Simulation mode: %s", config.SIMULATION_MODE)
    logger.info("=" * 60)

    # ── Create sub-components ──────────────────────────────────────────────────

    # TTS service
    _tts_service = create_tts_service(engine=config.TTS_ENGINE)

    # Dialogue provider + manager
    dialogue_provider = create_dialogue_provider(
        engine=config.DIALOGUE_ENGINE,
        api_key=config.LLM_API_KEY,
        model=config.LLM_MODEL,
    )
    _dialogue_manager = DialogueManager(
        provider=dialogue_provider,
        ws_manager=ws_manager,
        event_bus=event_bus,
    )
    _dialogue_manager.roast_interval_min = config.ROAST_INTERVAL_MIN
    _dialogue_manager.roast_interval_max = config.ROAST_INTERVAL_MAX

    # Suspicion engine
    _suspicion_engine = SuspicionEngine()

    # State machine
    _state_machine = TrollStateMachine(
        event_bus=event_bus,
        ws_manager=ws_manager,
        dialogue_manager=_dialogue_manager,
        suspicion_engine=_suspicion_engine,
        config=config,
    )

    # Vision components
    _camera = create_camera(simulation_mode=config.SIMULATION_MODE)
    _detector = PersonDetector(
        model_path=config.DETECTION_MODEL,
        confidence_threshold=config.DETECTION_CONFIDENCE,
        simulation_mode=config.SIMULATION_MODE,
    )
    _zone_monitor = ZoneMonitor(
        frame_width=config.CAMERA_WIDTH,
        frame_height=config.CAMERA_HEIGHT,
    )

    # Subscribe TTS to SPEAK_LINE events
    async def _tts_handler(event: Event):
        text = event.data.get("text", "")
        await _tts_service.speak(text)

    event_bus.subscribe(EventType.SPEAK_LINE, _tts_handler)

    # Inject dependencies into route handlers
    inject_dependencies(
        state_machine=_state_machine,
        ws_manager=ws_manager,
        event_bus=event_bus,
        config=config,
        camera=_camera,
    )

    # ── Start camera ───────────────────────────────────────────────────────────
    camera_ok = await _camera.start(
        camera_index=config.CAMERA_INDEX,
        width=config.CAMERA_WIDTH,
        height=config.CAMERA_HEIGHT,
        fps=config.CAMERA_FPS,
    )
    if not camera_ok and not config.SIMULATION_MODE:
        logger.error("Camera failed to start — continuing anyway (check CAMERA_INDEX)")

    # ── Start background tasks ─────────────────────────────────────────────────
    eb_task = asyncio.create_task(event_bus.process_events(), name="event_bus")
    sm_task = asyncio.create_task(_state_machine.run(), name="state_machine")
    vision_task = asyncio.create_task(_vision_loop(), name="vision_loop")
    keepalive_task = asyncio.create_task(_keepalive_loop(), name="keepalive")

    _background_tasks.extend([eb_task, sm_task, vision_task, keepalive_task])

    # ── Ensure logs directory exists ───────────────────────────────────────────
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    logger.info("UNIT-7 ready. Connect iPad to: http://<jetson-ip>:%d/", config.PORT)
    logger.info("WebSocket endpoint: ws://<jetson-ip>:%d/ws", config.PORT)


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("UNIT-7 shutting down...")

    # Stop state machine
    if _state_machine:
        _state_machine.stop()
    if _dialogue_manager:
        await _dialogue_manager.stop_roast_loop()

    # Stop event bus
    event_bus.stop()

    # Stop camera
    if _camera:
        _camera.stop()

    # Cancel background tasks
    for task in _background_tasks:
        if not task.done():
            task.cancel()

    logger.info("UNIT-7 offline.")


# ── Background vision loop ────────────────────────────────────────────────────

async def _vision_loop():
    """
    Main vision processing loop.
    Runs at camera FPS, detects persons, computes suspicion, publishes events.
    Skipped in simulation mode (detections come via sim triggers instead).
    """
    logger.info("Vision loop started (simulation=%s)", config.SIMULATION_MODE)

    loop_interval = 1.0 / max(config.CAMERA_FPS, 1)
    consecutive_no_frame = 0

    while True:
        try:
            frame = _camera.get_frame()

            if frame is None:
                consecutive_no_frame += 1
                if consecutive_no_frame > 30:
                    logger.warning("No frames from camera for %d ticks", consecutive_no_frame)
                    consecutive_no_frame = 0
                await asyncio.sleep(loop_interval)
                continue

            consecutive_no_frame = 0

            # Run detection
            detections = _detector.detect(frame)

            if detections:
                # Take the highest-confidence detection
                best = max(detections, key=lambda d: d.confidence)

                # Determine active zones
                bbox = best.bbox
                zones_active = _zone_monitor.get_active_zones(bbox)
                primary_zone = zones_active[0] if zones_active else "DOOR_ZONE"

                # Update suspicion
                time_at_door = _state_machine.ctx.time_at_door if _state_machine else 0.0
                score = _suspicion_engine.update(best, time_at_door, zones_active)

                # Publish events
                await event_bus.publish(Event(
                    type=EventType.PERSON_DETECTED,
                    data={
                        "present": True,
                        "bbox": bbox,
                        "confidence": best.confidence,
                        "has_face_covering": best.has_face_covering,
                        "zone": primary_zone,
                        "zones_active": zones_active,
                    },
                ))
                await event_bus.publish(Event(
                    type=EventType.SUSPICION_UPDATE,
                    data={
                        "score": score.score,
                        "factors": score.factor_names(),
                    },
                ))

            else:
                # No detections this frame
                await event_bus.publish(Event(
                    type=EventType.PERSON_DETECTED,
                    data={"present": False},
                ))

            await asyncio.sleep(loop_interval)

        except asyncio.CancelledError:
            logger.info("Vision loop cancelled")
            break
        except Exception as exc:
            logger.error("Vision loop error: %s", exc, exc_info=True)
            await asyncio.sleep(1.0)


async def _keepalive_loop():
    """Send WebSocket pings every 30 seconds to keep iPad connections alive."""
    while True:
        try:
            await asyncio.sleep(30)
            if ws_manager.connection_count > 0:
                await ws_manager.send_ping()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.debug("Keepalive error: %s", exc)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import os

    # Allow --sim flag to force simulation mode at launch
    if "--sim" in sys.argv:
        os.environ["SIMULATION_MODE"] = "true"
        # Reload config with new env value
        config.SIMULATION_MODE = True
        logger.info("Simulation mode forced via --sim flag")

    logger.info("Starting uvicorn on %s:%d", config.HOST, config.PORT)
    uvicorn.run(
        "app.main:app",
        host=config.HOST,
        port=config.PORT,
        reload=False,
        log_level=config.LOG_LEVEL.lower(),
        ws_ping_interval=20,
        ws_ping_timeout=20,
    )
