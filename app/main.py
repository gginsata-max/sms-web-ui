# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Main FastAPI application module configuring routes, WebSocket, and lifespan."""

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator, Optional

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.auth import auth_router, verify_auth_token
from app.api.modem import modem_router
from app.api.sms import sms_router
from app.config import config
from app.database.db import init_db
from app.modem import get_modem_client, modem_watcher
from app.websocket.manager import ws_manager

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("sms_web_ui.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application lifecycle, database initialization, and background watcher."""
    logger.info("Starting %s...", config.APP_NAME)
    init_db()
    logger.info("SQLite database verified at %s", config.DATABASE_PATH)

    if config.ADMIN_PASSWORD == "admin":
        logger.warning(
            "ADMIN_PASSWORD is set to the default 'admin'. Change it in .env for production."
        )

    await modem_watcher.start()
    logger.info("Modem watcher started successfully.")
    try:
        yield
    finally:
        logger.info("Shutting down %s...", config.APP_NAME)
        await modem_watcher.stop()
        logger.info("%s stopped.", config.APP_NAME)


app = FastAPI(
    title=config.APP_NAME,
    description="Lightweight Cellular SMS Gateway & Web UI for Linux + ModemManager",
    version="1.0.0",
    lifespan=lifespan,
)

# API Routers
app.include_router(auth_router)
app.include_router(sms_router)
app.include_router(modem_router)

# Static and Web UI assets
web_dir = Path(__file__).resolve().parent.parent / "web"
static_dir = web_dir / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=FileResponse)
async def serve_index() -> FileResponse:
    """Serve the single-page application entry point."""
    index_file = web_dir / "templates" / "index.html"
    return FileResponse(index_file)


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
) -> None:
    """Handle WebSocket connections with token authentication and initial snapshot."""
    cookie_token = websocket.cookies.get("sms_token")
    auth_candidate = token or cookie_token

    if config.ADMIN_PASSWORD and not verify_auth_token(auth_candidate):
        logger.warning("Unauthorized WebSocket connection attempt rejected.")
        await websocket.close(code=1008, reason="Authentication failed")
        return

    await ws_manager.connect(websocket)
    try:
        client = get_modem_client()
        modem_info = await client.get_modem_info()
        await websocket.send_text(
            json.dumps({"type": "modem_status_changed", "data": modem_info})
        )
        sim_info = await client.get_sim_info()
        await websocket.send_text(
            json.dumps({"type": "sim_status_changed", "data": sim_info})
        )
        signal_info = await client.get_signal_info()
        await websocket.send_text(
            json.dumps({"type": "signal_changed", "data": signal_info})
        )
    except Exception as err:
        logger.debug("Initial WebSocket snapshot send error: %s", err)

    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as exc:
        logger.debug("WebSocket exception: %s", exc)
        await ws_manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn

    cert_file = Path(config.CERT_PATH)
    key_file = Path(config.KEY_PATH)
    use_tls = cert_file.is_file() and key_file.is_file()
    if not use_tls:
        logger.info("TLS certificates not found; serving over HTTP.")

    uvicorn.run(
        "app.main:app",
        host=config.HOST,
        port=config.PORT,
        ssl_certfile=str(cert_file) if use_tls else None,
        ssl_keyfile=str(key_file) if use_tls else None,
        reload=False,
    )
