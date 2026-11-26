# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Authentication and session management module."""

import hashlib
import hmac
import time
from typing import Optional
from fastapi import APIRouter, Cookie, Header, HTTPException, Query, status

from app.api.schemas import LoginRequest, LoginResponse
from app.config import config

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
TOKEN_TTL_SECONDS = 30 * 86400


def _sign_token_payload(password: str, ts_str: str, secret: str) -> str:
    """Compute HMAC-SHA256 signature for an auth token timestamp."""
    payload = f"{password}:{secret}:{ts_str}"
    return hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _extract_token(
    authorization: Optional[str],
    x_api_key: Optional[str],
    sms_token: Optional[str],
    token_param: Optional[str],
) -> Optional[str]:
    """Extract credential token from headers, cookie, or query string."""
    if authorization and authorization.startswith("Bearer "):
        return authorization[7:].strip()
    if x_api_key:
        return x_api_key.strip()
    if sms_token:
        return sms_token.strip()
    if token_param:
        return token_param.strip()
    return None


def create_auth_token(password: str) -> str:
    """Create a cryptographically signed HMAC token for authentication."""
    ts_str = str(int(time.time()))
    secret = config.get_session_secret()
    signature = _sign_token_payload(password, ts_str, secret)
    return f"{ts_str}:{signature}"


def verify_auth_token(token: Optional[str]) -> bool:
    """Validate token signature and expiration (valid for 30 days)."""
    if not config.ADMIN_PASSWORD:
        return True

    if not token or ":" not in token:
        return False

    try:
        ts_str, signature = token.split(":", 1)
        ts = int(ts_str)
        age = time.time() - ts
        if age < -60 or age > TOKEN_TTL_SECONDS:
            return False

        secret = config.get_session_secret()
        expected = _sign_token_payload(config.ADMIN_PASSWORD, ts_str, secret)
        return hmac.compare_digest(signature, expected)
    except Exception:
        return False


def require_auth(
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
    sms_token: Optional[str] = Cookie(None),
    token_param: Optional[str] = Query(None, alias="token"),
) -> bool:
    """FastAPI dependency verifying client credentials across headers, cookies, or params."""
    if not config.ADMIN_PASSWORD:
        return True

    token = _extract_token(authorization, x_api_key, sms_token, token_param)
    if not verify_auth_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required or invalid session token",
        )
    return True


@auth_router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest) -> LoginResponse:
    """Verify administrator password and return session token."""
    if not config.ADMIN_PASSWORD:
        return LoginResponse(
            success=True, token="", message="Authentication disabled"
        )

    if hmac.compare_digest(req.password, config.ADMIN_PASSWORD):
        token = create_auth_token(config.ADMIN_PASSWORD)
        return LoginResponse(
            success=True, token=token, message="Authentication successful"
        )
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid password",
    )


@auth_router.get("/status")
async def check_status(
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None),
    sms_token: Optional[str] = Cookie(None),
    token_param: Optional[str] = Query(None, alias="token"),
) -> dict:
    """Return whether the current client session is authenticated."""
    token = _extract_token(authorization, x_api_key, sms_token, token_param)
    is_valid = verify_auth_token(token)
    return {"authenticated": is_valid, "auth_required": bool(config.ADMIN_PASSWORD)}
