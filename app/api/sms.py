# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""API routes for SMS retrieval, sending, deletion, and status management."""

import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.auth import require_auth
from app.api.schemas import (
    MessageResponse,
    MessagesListResponse,
    SendSMSRequest,
    SendSMSResponse,
    UpdateReadRequest,
)
from app.database.db import (
    delete_message,
    get_database_stats,
    get_message_by_id,
    get_messages,
    save_message,
    update_message_status,
    update_read_status,
)
from app.modem import get_modem_client
from app.websocket.manager import ws_manager

logger = logging.getLogger("sms_web_ui.api.sms")
sms_router = APIRouter(prefix="/api/sms", tags=["sms"])


@sms_router.get("", response_model=MessagesListResponse)
async def list_messages(
    search: Optional[str] = Query(
        None, description="Search term across text, sender, or recipient"
    ),
    direction: Optional[str] = Query(None, description="'incoming' or 'outgoing'"),
    read: Optional[int] = Query(None, description="0 for unread, 1 for read"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _: bool = Depends(require_auth),
) -> MessagesListResponse:
    """Retrieve filtered and paginated SMS messages."""
    rows, total = get_messages(
        search=search, direction=direction, read=read, limit=limit, offset=offset
    )
    stats = get_database_stats()
    return MessagesListResponse(
        messages=[MessageResponse(**r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
        stats=stats,
    )


@sms_router.get("/{msg_id}", response_model=MessageResponse)
async def get_message(
    msg_id: int,
    _: bool = Depends(require_auth),
) -> MessageResponse:
    """Retrieve details for a single SMS message."""
    msg = get_message_by_id(msg_id)
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Message with ID {msg_id} not found",
        )
    return MessageResponse(**msg)


@sms_router.post("/send", response_model=SendSMSResponse)
async def send_sms_endpoint(
    req: SendSMSRequest,
    _: bool = Depends(require_auth),
) -> SendSMSResponse:
    """Send an SMS through the cellular modem and track its status."""
    recipient = req.recipient.strip()
    text = req.text.strip()
    if not recipient or not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Recipient and text must not be blank",
        )

    msg_id, _ = save_message(
        direction="outgoing",
        sender=None,
        recipient=recipient,
        text=text,
        status="pending",
        read=1,
    )

    success, msg_or_err, modem_path = await get_modem_client().send_sms(recipient, text)
    now_iso = datetime.now(timezone.utc).isoformat()

    if success:
        update_message_status(
            msg_id=msg_id,
            status="sent",
            sent_at=now_iso,
            modem_sms_id=modem_path,
        )
        updated_msg = get_message_by_id(msg_id)
        await ws_manager.broadcast("sms_sent", updated_msg)
        return SendSMSResponse(
            success=True,
            message_id=msg_id,
            status="sent",
            modem_sms_id=modem_path,
        )

    update_message_status(
        msg_id=msg_id,
        status="failed",
        error=msg_or_err,
    )
    failed_msg = get_message_by_id(msg_id)
    await ws_manager.broadcast("sms_failed", failed_msg)
    return SendSMSResponse(
        success=False,
        message_id=msg_id,
        status="failed",
        error=msg_or_err,
    )


@sms_router.delete("/{msg_id}")
async def delete_sms_endpoint(
    msg_id: int,
    delete_from_modem: bool = Query(
        False, description="Also delete from modem cellular storage if present"
    ),
    _: bool = Depends(require_auth),
) -> dict:
    """Delete message from database and optionally from modem hardware storage."""
    deleted = delete_message(msg_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Message with ID {msg_id} not found",
        )

    modem_status = "not_requested"
    modem_sms_id = deleted.get("modem_sms_id")
    if delete_from_modem and modem_sms_id:
        m_ok, m_msg = await get_modem_client().delete_modem_sms(modem_sms_id)
        modem_status = "deleted" if m_ok else f"failed: {m_msg}"

    await ws_manager.broadcast("sms_deleted", {"id": msg_id})
    return {
        "success": True,
        "message_id": msg_id,
        "database": "deleted",
        "modem_storage": modem_status,
    }


@sms_router.patch("/{msg_id}/read")
async def toggle_read_status(
    msg_id: int,
    req: UpdateReadRequest,
    _: bool = Depends(require_auth),
) -> dict:
    """Update read state (read=True/False) for a message."""
    ok = update_read_status(msg_id, req.read)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Message with ID {msg_id} not found",
        )
    updated_msg = get_message_by_id(msg_id)
    await ws_manager.broadcast("sms_updated", updated_msg)
    return {"success": True, "message": updated_msg}
