# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Integration tests for REST endpoints, auth, static UI, and WebSockets."""

import pytest
from starlette.websockets import WebSocketDisconnect

from app.config import config


def _login(api_client, password: str = "test-secret") -> str:
    res = api_client.post("/api/auth/login", json={"password": password})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["token"]
    return data["token"]


def test_static_and_spa_served_without_device_hardcoding(api_client) -> None:
    res = api_client.get("/")
    assert res.status_code == 200
    assert "SMS WEB UI" in res.text
    assert "Samsung" not in res.text

    css = api_client.get("/static/css/app.css")
    assert css.status_code == 200
    js = api_client.get("/static/js/app.js")
    assert js.status_code == 200


def test_health_and_auth_guards(api_client) -> None:
    health = api_client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["service"] == "sms-web-ui"
    assert body["database"] == "ok"
    assert body["modem"] == "ok"
    assert body["status"] == "ok"

    assert api_client.get("/api/sms").status_code == 401
    assert api_client.get("/api/device").status_code == 401
    assert api_client.get("/api/modem").status_code == 401

    wrong = api_client.post("/api/auth/login", json={"password": "wrong"})
    assert wrong.status_code == 401

    token = _login(api_client)

    # Verify Bearer, X-API-Key, and Cookie auth mechanisms
    assert api_client.get(
        "/api/auth/status", headers={"Authorization": f"Bearer {token}"}
    ).json()["authenticated"] is True
    assert api_client.get(
        "/api/auth/status", headers={"X-API-Key": token}
    ).json()["authenticated"] is True
    api_client.cookies.set("sms_token", token)
    assert api_client.get("/api/auth/status").json()["authenticated"] is True


def test_open_mode_when_admin_password_empty(api_client, monkeypatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    config.reload()

    status_res = api_client.get("/api/auth/status").json()
    assert status_res == {"authenticated": True, "auth_required": False}
    assert api_client.get("/api/device").status_code == 200


def test_device_modem_and_sms_crud_flow(api_client, isolated_env) -> None:
    token = _login(api_client)
    headers = {"Authorization": f"Bearer {token}"}

    dev = api_client.get("/api/device", headers=headers)
    assert dev.status_code == 200
    dev_json = dev.json()
    assert dev_json["backend"] == "mock"
    assert dev_json["label"]

    assert api_client.get("/api/modem", headers=headers).json()["available"] is True
    assert api_client.get("/api/sim", headers=headers).json()["ready"] is True
    assert api_client.get("/api/signal", headers=headers).json()["signal_percent"] == 82

    # Send valid SMS
    send_ok = api_client.post(
        "/api/sms/send",
        headers=headers,
        json={"recipient": "+15551234567", "text": "Hello from Linux phone"},
    )
    assert send_ok.status_code == 200
    sent_data = send_ok.json()
    assert sent_data["success"] is True
    assert sent_data["status"] == "sent"
    msg_id = sent_data["message_id"]

    # Send simulated failed SMS (+0)
    send_fail = api_client.post(
        "/api/sms/send",
        headers=headers,
        json={"recipient": "+0", "text": "Should fail"},
    )
    assert send_fail.status_code == 200
    assert send_fail.json()["success"] is False
    assert send_fail.json()["status"] == "failed"

    # List, search, get, read-toggle, delete with modem cleanup
    listed = api_client.get("/api/sms?search=Hello", headers=headers).json()
    assert listed["total"] == 1
    assert listed["messages"][0]["id"] == msg_id

    single = api_client.get(f"/api/sms/{msg_id}", headers=headers)
    assert single.status_code == 200
    assert single.json()["text"] == "Hello from Linux phone"

    patched = api_client.patch(
        f"/api/sms/{msg_id}/read", headers=headers, json={"read": False}
    )
    assert patched.status_code == 200
    assert patched.json()["message"]["read"] == 0

    deleted = api_client.delete(
        f"/api/sms/{msg_id}?delete_from_modem=true", headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["modem_storage"] == "deleted"
    assert sent_data["modem_sms_id"] in isolated_env.deleted_paths
    assert api_client.get(f"/api/sms/{msg_id}", headers=headers).status_code == 404


def test_websocket_auth_snapshot_ping_and_live_events(api_client) -> None:
    with pytest.raises(WebSocketDisconnect):
        with api_client.websocket_connect("/ws?token=invalid-token") as ws:
            ws.receive_json()

    token = _login(api_client)
    headers = {"Authorization": f"Bearer {token}"}

    with api_client.websocket_connect(f"/ws?token={token}") as ws:
        initial_types = [
            ws.receive_json()["type"],
            ws.receive_json()["type"],
            ws.receive_json()["type"],
        ]
        assert initial_types == [
            "modem_status_changed",
            "sim_status_changed",
            "signal_changed",
        ]

        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}

        send_res = api_client.post(
            "/api/sms/send",
            headers=headers,
            json={"recipient": "+15559876543", "text": "WS live probe"},
        ).json()
        event_sent = ws.receive_json()
        assert event_sent["type"] == "sms_sent"
        assert event_sent["data"]["id"] == send_res["message_id"]

        api_client.patch(
            f"/api/sms/{send_res['message_id']}/read",
            headers=headers,
            json={"read": False},
        )
        event_updated = ws.receive_json()
        assert event_updated["type"] == "sms_updated"
        assert event_updated["data"]["read"] == 0
