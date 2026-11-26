# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""API routes package exports."""

from app.api.auth import auth_router, require_auth
from app.api.modem import modem_router
from app.api.sms import sms_router

__all__ = ["auth_router", "sms_router", "modem_router", "require_auth"]
