# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""API routes for device info, modem telemetry, SIM state, signal, and health."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends

from app.api.auth import require_auth
from app.api.schemas import DeviceInfoResponse, HealthResponse
from app.database.db import get_connection
from app.device import get_device_info
from app.modem import get_modem_client

modem_router = APIRouter(prefix="/api", tags=["modem"])


@modem_router.get("/device", response_model=DeviceInfoResponse)
async def get_host_device(_: bool = Depends(require_auth)) -> DeviceInfoResponse:
    """Retrieve host Linux device model, OS, architecture, and backend info."""
    return DeviceInfoResponse(**get_device_info())


@modem_router.get("/modem")
async def get_modem_status(_: bool = Depends(require_auth)) -> dict:
    """Retrieve detailed modem hardware, connection, and registration details."""
    return await get_modem_client().get_modem_info()


@modem_router.get("/sim")
async def get_sim_status(_: bool = Depends(require_auth)) -> dict:
    """Retrieve SIM card status, subscriber identity, and readiness."""
    return await get_modem_client().get_sim_info()


@modem_router.get("/signal")
async def get_signal_status(_: bool = Depends(require_auth)) -> dict:
    """Retrieve current cellular signal quality percentage."""
    return await get_modem_client().get_signal_info()


@modem_router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """System health check endpoint used by init services and monitoring."""
    db_status = "ok"
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception:
        db_status = "error"

    modem_status = "ok"
    try:
        modem_info = await get_modem_client().get_modem_info()
        if not modem_info.get("available"):
            modem_status = "unavailable"
    except Exception:
        modem_status = "error"

    overall_status = "ok" if db_status == "ok" and modem_status == "ok" else "degraded"

    return HealthResponse(
        status=overall_status,
        service="sms-web-ui",
        database=db_status,
        modem=modem_status,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
