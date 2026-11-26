# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Modem client factory and lifecycle registry."""

from typing import Optional

from app.config import config
from app.modem.base import ModemClient
from app.modem.mm_client import ModemManagerClient
from app.modem.mock_client import MockModemClient

_client_instance: Optional[ModemClient] = None
_client_backend: Optional[str] = None


def get_modem_client() -> ModemClient:
    """Return the active ModemClient singleton matching config.MODEM_BACKEND."""
    global _client_instance, _client_backend
    backend = config.MODEM_BACKEND.strip().lower()
    if _client_instance is None or _client_backend != backend:
        if backend == "mock":
            _client_instance = MockModemClient()
        else:
            _client_instance = ModemManagerClient()
        _client_backend = backend
    return _client_instance


def reset_modem_client() -> None:
    """Clear the cached ModemClient instance (used when switching config/tests)."""
    global _client_instance, _client_backend
    _client_instance = None
    _client_backend = None
