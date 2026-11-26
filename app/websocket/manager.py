# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""WebSocket connection manager for real-time client notifications."""

import asyncio
import json
import logging
from typing import Any, Set
from fastapi import WebSocket

logger = logging.getLogger("sms_web_ui.websocket")


class ConnectionManager:
    """Manages active WebSocket connections and thread-safe broadcasts."""

    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)
        logger.info(
            "WebSocket client connected. Active connections: %d",
            len(self.active_connections),
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a disconnected WebSocket client."""
        async with self._lock:
            self.active_connections.discard(websocket)
        logger.info(
            "WebSocket client disconnected. Active connections: %d",
            len(self.active_connections),
        )

    async def broadcast(self, event_type: str, data: Any) -> None:
        """Broadcast an event payload to all currently connected clients."""
        payload = json.dumps({"type": event_type, "data": data})
        async with self._lock:
            connections = list(self.active_connections)

        if not connections:
            return

        dead_connections = []
        for connection in connections:
            try:
                await connection.send_text(payload)
            except Exception as exc:
                logger.debug("Failed sending to client: %s", exc)
                dead_connections.append(connection)

        if dead_connections:
            async with self._lock:
                for dead in dead_connections:
                    self.active_connections.discard(dead)


ws_manager = ConnectionManager()
