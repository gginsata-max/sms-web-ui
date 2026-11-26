# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""WebSocket package exports."""

from app.websocket.manager import ConnectionManager, ws_manager

__all__ = ["ConnectionManager", "ws_manager"]
