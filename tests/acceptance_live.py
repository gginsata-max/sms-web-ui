# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Portable live acceptance test against a running SMS Web UI instance.

Usage:
    SMS_TEST_BASE=http://127.0.0.1:7002 SMS_ADMIN_PASSWORD=secret python3 tests/acceptance_live.py
    python3 tests/acceptance_live.py --base https://127.0.0.1:7002 --env-file .env
"""

import argparse
import asyncio
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

results: list[Tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    """Record a single check outcome and print it immediately."""
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


def load_password(env_file: Optional[str]) -> str:
    """Read ADMIN_PASSWORD from environment or an optional .env file."""
    env_pw = os.environ.get("SMS_ADMIN_PASSWORD") or os.environ.get("ADMIN_PASSWORD")
    if env_pw:
        return env_pw

    if env_file and Path(env_file).is_file():
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            if line.startswith("ADMIN_PASSWORD="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call(base: str, method: str, path: str, token: Optional[str] = None, body: Optional[dict] = None):
    """Perform an HTTP/HTTPS JSON request and return (status, parsed_body)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=60) as resp:
            raw = resp.read()
            ctype = resp.headers.get("content-type", "")
            return resp.status, (json.loads(raw) if "json" in ctype else raw.decode())
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode(errors="replace")


async def ws_event_on_action(base: str, token: Optional[str], action) -> list[str]:
    """Connect to /ws, run an action, and collect emitted event types."""
    import websockets

    ws_base = base.replace("https://", "wss://").replace("http://", "ws://")
    query = f"?token={token}" if token else ""
    ws_kwargs = {"ssl": CTX} if ws_base.startswith("wss://") else {}
    seen: list[str] = []

    async with websockets.connect(f"{ws_base}/ws{query}", **ws_kwargs) as ws:
        try:
            while True:
                await asyncio.wait_for(ws.recv(), timeout=1.5)
        except asyncio.TimeoutError:
            pass
        await asyncio.to_thread(action)
        try:
            while True:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                seen.append(msg.get("type", "?"))
        except asyncio.TimeoutError:
            pass
    return seen


def main() -> int:
    parser = argparse.ArgumentParser(description="Live acceptance test for SMS Web UI")
    parser.add_argument(
        "--base",
        default=os.environ.get("SMS_TEST_BASE", "http://127.0.0.1:7002"),
        help="Running server base URL",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Optional .env file path to read ADMIN_PASSWORD from",
    )
    args = parser.parse_args()
    base = args.base.rstrip("/")

    pw = load_password(args.env_file)
    s, auth_status = call(base, "GET", "/api/auth/status")
    auth_required = bool(isinstance(auth_status, dict) and auth_status.get("auth_required", True))
    check("auth status readable", s == 200)

    s, body = call(base, "GET", "/")
    check("index served", s == 200 and "<html" in str(body).lower(), f"status={s}")

    s, body = call(base, "GET", "/api/health")
    check("health endpoint", s == 200 and body.get("database") == "ok", str(body))

    token: Optional[str] = None
    if auth_required:
        if not pw:
            print("ERROR: auth is enabled; set SMS_ADMIN_PASSWORD or pass --env-file.")
            return 1
        s, _ = call(base, "GET", "/api/sms")
        check("unauthenticated list rejected", s == 401, f"status={s}")
        s, body = call(base, "POST", "/api/auth/login", body={"password": pw})
        token = body.get("token") if isinstance(body, dict) else None
        check("login", s == 200 and bool(token), f"status={s}")
        if not token:
            return 1

    s, device = call(base, "GET", "/api/device", token)
    check("device endpoint", s == 200 and "label" in device, json.dumps(device)[:200])
    s, modem = call(base, "GET", "/api/modem", token)
    check("modem status", s == 200, json.dumps(modem)[:200])

    marker = "acceptance-probe-live"
    send_events = asyncio.run(
        ws_event_on_action(
            base,
            token,
            lambda: call(base, "POST", "/api/sms/send", token, {"recipient": "+0", "text": marker}),
        )
    )
    s, srch = call(base, "GET", f"/api/sms?search={marker}", token)
    probe = srch["messages"][0] if s == 200 and srch.get("messages") else None
    check("send probe stored in db", probe is not None, f"status={probe and probe['status']}")
    check("ws send event emitted", any(e in ("sms_sent", "sms_failed") for e in send_events), str(send_events))

    if probe:
        pid = probe["id"]
        s, dl = call(base, "DELETE", f"/api/sms/{pid}", token)
        s2, _ = call(base, "GET", f"/api/sms/{pid}", token)
        check("delete probe from db", s == 200 and s2 == 404, json.dumps(dl))

    failed = [r for r in results if not r[1]]
    print(f"\nPassed: {len(results) - len(failed)}  Failed: {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
