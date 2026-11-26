# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Unit tests for SQLite persistence, deduplication, search, and stats."""

from app.database.db import (
    delete_message,
    get_database_stats,
    get_message_by_id,
    get_messages,
    save_message,
    update_message_status,
    update_read_status,
)


def test_init_db_empty_stats(isolated_env) -> None:
    stats = get_database_stats()
    assert stats == {"total": 0, "unread": 0, "incoming": 0, "outgoing": 0}


def test_incoming_dedup_handles_sim_slot_reuse(isolated_env) -> None:
    slot_path = "/org/freedesktop/ModemManager1/SMS/1"
    msg_id, is_new = save_message(
        direction="incoming",
        sender="+15550001111",
        recipient=None,
        text="First delivery",
        status="received",
        read=0,
        modem_sms_id=slot_path,
        timestamp="2026-11-26T10:00:00Z",
    )
    assert is_new is True
    assert msg_id > 0

    # Same content/sender/timestamp is deduplicated even with different slot path
    dup_id, dup_new = save_message(
        direction="incoming",
        sender="+15550001111",
        recipient=None,
        text="First delivery",
        status="received",
        read=0,
        modem_sms_id="/org/freedesktop/ModemManager1/SMS/2",
        timestamp="2026-11-26T10:00:00Z",
    )
    assert dup_new is False
    assert dup_id == msg_id

    # Different incoming message reusing the same hardware slot path MUST be saved
    reused_id, reused_new = save_message(
        direction="incoming",
        sender="+15550002222",
        recipient=None,
        text="Second delivery on recycled SIM slot",
        status="received",
        read=0,
        modem_sms_id=slot_path,
        timestamp="2026-11-26T10:05:00Z",
    )
    assert reused_new is True
    assert reused_id != msg_id


def test_outgoing_identical_text_is_not_deduplicated(isolated_env) -> None:
    id1, new1 = save_message(
        direction="outgoing",
        sender=None,
        recipient="+15550003333",
        text="Ping",
        status="sent",
        read=1,
    )
    id2, new2 = save_message(
        direction="outgoing",
        sender=None,
        recipient="+15550003333",
        text="Ping",
        status="sent",
        read=1,
    )
    assert new1 is True
    assert new2 is True
    assert id1 != id2


def test_search_filter_pagination_and_updates(isolated_env) -> None:
    in_id, _ = save_message(
        direction="incoming",
        sender="+15551110000",
        recipient=None,
        text="Verification code 123456",
        status="received",
        read=0,
        smsc="+15559990000",
    )
    out_id, _ = save_message(
        direction="outgoing",
        sender=None,
        recipient="+15552220000",
        text="Reply confirmation",
        status="pending",
        read=1,
    )

    rows, total = get_messages(search="123456")
    assert total == 1
    assert rows[0]["id"] == in_id

    rows, total = get_messages(direction="outgoing")
    assert total == 1
    assert rows[0]["id"] == out_id

    rows, total = get_messages(read=0)
    assert total == 1
    assert rows[0]["id"] == in_id

    assert update_read_status(in_id, True) is True
    assert get_message_by_id(in_id)["read"] == 1

    assert update_message_status(out_id, status="failed", error="No signal") is True
    updated_out = get_message_by_id(out_id)
    assert updated_out["status"] == "failed"
    assert updated_out["error"] == "No signal"

    stats = get_database_stats()
    assert stats == {"total": 2, "unread": 0, "incoming": 1, "outgoing": 1}

    deleted = delete_message(in_id)
    assert deleted is not None
    assert deleted["id"] == in_id
    assert get_message_by_id(in_id) is None
