"""
app/comms/websocket_manager.py
WebSocket connection manager.
Tracks all connected iPad clients and provides broadcast / targeted send helpers.
"""

import asyncio
import json
import logging
import uuid
from typing import Dict, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """
    Manages the pool of connected WebSocket clients.

    Each connected websocket is assigned a unique client_id (UUID4 string).
    All broadcasts and targeted sends are fire-and-forget with graceful
    disconnection on error.
    """

    def __init__(self):
        # Maps websocket object -> client_id string
        self._clients: Dict[WebSocket, str] = {}
        self._lock = asyncio.Lock()

    # ── Connection lifecycle ───────────────────────────────────────────────────

    async def connect(self, websocket: WebSocket) -> str:
        """
        Accept and register a new WebSocket connection.
        Returns the assigned client_id.
        """
        await websocket.accept()
        client_id = str(uuid.uuid4())[:8]   # short ID for logging
        async with self._lock:
            self._clients[websocket] = client_id
        logger.info("WebSocket client connected: %s (total: %d)", client_id, len(self._clients))
        return client_id

    async def disconnect(self, websocket: WebSocket) -> None:
        """
        Remove a websocket from the registry.
        Safe to call multiple times for the same socket.
        """
        async with self._lock:
            client_id = self._clients.pop(websocket, None)
        if client_id:
            logger.info("WebSocket client disconnected: %s (remaining: %d)",
                        client_id, len(self._clients))

    # ── Sending messages ──────────────────────────────────────────────────────

    async def broadcast(self, message: dict) -> None:
        """
        Send a JSON message to every connected client.
        Disconnected/errored clients are pruned automatically.
        """
        if not self._clients:
            return

        text = json.dumps(message)
        dead: list = []

        # Iterate over a snapshot to avoid mutation during iteration
        async with self._lock:
            snapshot = list(self._clients.items())

        for ws, cid in snapshot:
            try:
                await ws.send_text(text)
            except Exception as exc:
                logger.warning("Failed to send to client %s: %s — marking dead", cid, exc)
                dead.append(ws)

        # Clean up dead connections
        for ws in dead:
            await self.disconnect(ws)

    async def send_to(self, client_id: str, message: dict) -> bool:
        """
        Send a JSON message to a specific client by client_id.
        Returns True if the message was sent, False if client not found.
        """
        text = json.dumps(message)
        async with self._lock:
            target: Optional[WebSocket] = None
            for ws, cid in self._clients.items():
                if cid == client_id:
                    target = ws
                    break

        if target is None:
            logger.debug("send_to: client %s not found", client_id)
            return False

        try:
            await target.send_text(text)
            return True
        except Exception as exc:
            logger.warning("send_to %s failed: %s", client_id, exc)
            await self.disconnect(target)
            return False

    # ── Status helpers ────────────────────────────────────────────────────────

    @property
    def connection_count(self) -> int:
        """Number of currently connected clients."""
        return len(self._clients)

    def get_client_ids(self) -> list:
        """Return list of all connected client IDs."""
        return list(self._clients.values())

    def is_connected(self, client_id: str) -> bool:
        return client_id in self._clients.values()

    async def send_ping(self) -> None:
        """Send a lightweight ping to all clients to keep connections alive."""
        await self.broadcast({"type": "ping", "data": {}})


# Module-level singleton
ws_manager = WebSocketManager()
