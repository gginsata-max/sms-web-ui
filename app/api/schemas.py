# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Pydantic data models for request validation and response schemas."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class SendSMSRequest(BaseModel):
    """Payload to send an outgoing SMS message."""

    recipient: str = Field(..., min_length=1, description="Recipient phone number")
    text: str = Field(..., min_length=1, max_length=1600, description="SMS message body")


class SendSMSResponse(BaseModel):
    """Result of an SMS send request."""

    success: bool
    message_id: int
    status: str
    modem_sms_id: Optional[str] = None
    error: Optional[str] = None


class UpdateReadRequest(BaseModel):
    """Payload to toggle read/unread state of a message."""

    read: bool = Field(..., description="True if marked as read, False if unread")


class MessageResponse(BaseModel):
    """Complete message record returned to clients."""

    id: int
    direction: str
    sender: Optional[str] = None
    recipient: Optional[str] = None
    text: Optional[str] = None
    read: int
    status: str
    modem_sms_id: Optional[str] = None
    storage: Optional[str] = None
    smsc: Optional[str] = None
    timestamp: Optional[str] = None
    created_at: str
    sent_at: Optional[str] = None
    error: Optional[str] = None


class MessagesListResponse(BaseModel):
    """Paginated list of messages with summary metadata."""

    messages: List[MessageResponse]
    total: int
    limit: int
    offset: int
    stats: Dict[str, int]


class DeviceInfoResponse(BaseModel):
    """Host Linux device and runtime backend metadata."""

    label: str
    model: str
    os: str
    hostname: str
    arch: str
    backend: str


class HealthResponse(BaseModel):
    """System health check response."""

    status: str
    service: str
    database: str
    modem: str
    timestamp: str


class LoginRequest(BaseModel):
    """Authentication login request payload."""

    password: str = Field(..., min_length=1)


class LoginResponse(BaseModel):
    """Authentication login response payload."""

    success: bool
    token: Optional[str] = None
    message: Optional[str] = None
