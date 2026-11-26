# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Async unit tests for ModemWatcher signal ingestion, cleanup, and rebinding."""

import asyncio

from app.config import config
from app.database.db import get_messages
from app.modem.watcher import ModemWatcher
from app.websocket.manager import ws_manager


def test_watcher_ingests_incoming_sms_and_clears_sim(
    isolated_env, monkeypatch
) -> None:
    events = []

    async def fake_broadcast(event_type: str, data) -> None:
        events.append((event_type, data))

    monkeypatch.setattr(ws_manager, "broadcast", fake_broadcast)

    async def scenario() -> None:
        watcher = ModemWatcher()
        assert await watcher._ensure_signals() is True

        sms_path = isolated_env.inject_incoming_sms(
            sender="+15554443322",
            text="Incoming via signal",
            emit_signal=False,
        )
        await watcher._handle_incoming_sms(sms_path)

        rows, total = get_messages(direction="incoming")
        assert total == 1
        assert rows[0]["text"] == "Incoming via signal"
        assert rows[0]["read"] == 0
        assert sms_path in isolated_env.deleted_paths
        assert len(events) == 1
        assert events[0][0] == "sms_received"

    asyncio.run(scenario())


def test_watcher_respects_auto_clear_sim_false_and_ignores_non_deliver(
    isolated_env, monkeypatch
) -> None:
    monkeypatch.setenv("MODEM_AUTO_CLEAR_SIM", "false")
    config.reload()

    async def scenario() -> None:
        watcher = ModemWatcher()
        # Non-deliver PDU (e.g. pdu_type=2 SUBMIT) must be ignored
        submit_path = isolated_env.inject_incoming_sms(
            sender="+15550009999",
            text="Outgoing artifact",
            pdu_type=2,
            emit_signal=False,
        )
        await watcher._handle_incoming_sms(submit_path)
        assert get_messages()[1] == 0

        deliver_path = isolated_env.inject_incoming_sms(
            sender="+15550008888",
            text="Keep on SIM",
            pdu_type=1,
            emit_signal=False,
        )
        await watcher._handle_incoming_sms(deliver_path)
        assert get_messages()[1] == 1
        assert deliver_path not in isolated_env.deleted_paths
        assert await isolated_env.get_sms_properties(deliver_path) is not None

    asyncio.run(scenario())


def test_watcher_boot_sync_marks_read_and_rebinds_modem_path(isolated_env) -> None:
    async def scenario() -> None:
        watcher = ModemWatcher()
        assert await watcher._ensure_signals() is True
        assert watcher._registered_modem_path == "/org/freedesktop/ModemManager1/Modem/0"

        isolated_env.inject_incoming_sms(
            sender="+15557776655",
            text="Buffered before boot",
            emit_signal=False,
        )
        await watcher.sync_existing_messages(is_boot=True)

        rows, total = get_messages()
        assert total == 1
        assert rows[0]["read"] == 1

        # Simulate suspend/resume modem re-enumeration onto a new D-Bus object path
        isolated_env.modem_path = "/org/freedesktop/ModemManager1/Modem/1"
        assert await watcher._ensure_signals() is True
        assert watcher._registered_modem_path == "/org/freedesktop/ModemManager1/Modem/1"

    asyncio.run(scenario())
