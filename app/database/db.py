# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""SQLite database manager for storing SMS messages and metadata."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from app.config import config


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured for concurrent WAL mode and close it cleanly."""
    db_path = config.DATABASE_PATH
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Initialize database tables and performance indexes."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                direction TEXT NOT NULL,
                sender TEXT,
                recipient TEXT,
                text TEXT,
                read INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                modem_sms_id TEXT,
                storage TEXT,
                smsc TEXT,
                timestamp TEXT,
                created_at TEXT NOT NULL,
                sent_at TEXT,
                error TEXT
            )
            """
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_direction ON messages(direction)"
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_read ON messages(read)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_status ON messages(status)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at DESC)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_recipient ON messages(recipient)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_modem_sms_id ON messages(modem_sms_id)"
        )
        conn.commit()


def _find_existing_incoming_id(
    cursor: sqlite3.Cursor,
    sender: Optional[str],
    timestamp: Optional[str],
    text: Optional[str],
) -> Optional[int]:
    """Find an existing incoming message ID using content/timestamp heuristics.

    Note: modem_sms_id represents a hardware SIM/modem slot path reused by
    ModemManager after deletion, so it must not be used alone for deduplication.
    """
    if sender and timestamp and text is not None:
        cursor.execute(
            """
            SELECT id FROM messages
            WHERE direction = 'incoming' AND sender = ? AND timestamp = ? AND text = ?
            ORDER BY id DESC LIMIT 1
            """,
            (sender, timestamp, text),
        )
        row = cursor.fetchone()
        if row is not None:
            return int(row["id"])

    if timestamp and text is not None:
        cursor.execute(
            """
            SELECT id FROM messages
            WHERE direction = 'incoming' AND timestamp = ? AND text = ?
            ORDER BY id DESC LIMIT 1
            """,
            (timestamp, text),
        )
        row = cursor.fetchone()
        if row is not None:
            return int(row["id"])

    if sender and text is not None and not timestamp:
        cursor.execute(
            """
            SELECT id FROM messages
            WHERE direction = 'incoming' AND sender = ? AND text = ?
            AND datetime(created_at) >= datetime('now', '-5 minutes')
            ORDER BY id DESC LIMIT 1
            """,
            (sender, text),
        )
        row = cursor.fetchone()
        if row is not None:
            return int(row["id"])

    return None


def message_exists(
    modem_sms_id: Optional[str] = None,
    sender: Optional[str] = None,
    timestamp: Optional[str] = None,
    text: Optional[str] = None,
) -> bool:
    """Check if an incoming message is already recorded to avoid duplicates."""
    del modem_sms_id  # Hardware slot paths are reused by ModemManager after deletion.
    with get_connection() as conn:
        cursor = conn.cursor()
        return _find_existing_incoming_id(cursor, sender, timestamp, text) is not None


def save_message(
    direction: str,
    sender: Optional[str],
    recipient: Optional[str],
    text: Optional[str],
    status: str,
    read: int = 0,
    modem_sms_id: Optional[str] = None,
    storage: Optional[str] = None,
    smsc: Optional[str] = None,
    timestamp: Optional[str] = None,
    error: Optional[str] = None,
    sent_at: Optional[str] = None,
) -> Tuple[int, bool]:
    """Save a message record, deduplicating incoming modem deliveries.

    Returns:
        Tuple of (message_id, is_new).
    """
    if direction == "incoming":
        with get_connection() as conn:
            cursor = conn.cursor()
            existing_id = _find_existing_incoming_id(cursor, sender, timestamp, text)
            if existing_id is not None:
                return existing_id, False

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO messages (
                direction, sender, recipient, text, read, status,
                modem_sms_id, storage, smsc, timestamp, created_at, sent_at, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                direction,
                sender,
                recipient,
                text,
                read,
                status,
                modem_sms_id,
                storage,
                smsc,
                timestamp,
                now_iso,
                sent_at,
                error,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid), True


def get_messages(
    search: Optional[str] = None,
    direction: Optional[str] = None,
    read: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Retrieve messages matching search query and filters with total count."""
    conditions: List[str] = []
    params: List[Any] = []

    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            "(text LIKE ? OR sender LIKE ? OR recipient LIKE ? OR smsc LIKE ?)"
        )
        params.extend([pattern, pattern, pattern, pattern])

    if direction in ("incoming", "outgoing"):
        conditions.append("direction = ?")
        params.append(direction)

    if read in (0, 1):
        conditions.append("read = ?")
        params.append(read)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) as total FROM messages {where_clause}", params)
        total = int(cursor.fetchone()["total"])

        data_query = f"""
            SELECT * FROM messages
            {where_clause}
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
        """
        cursor.execute(data_query, params + [limit, offset])
        rows = [dict(row) for row in cursor.fetchall()]
        return rows, total


def get_message_by_id(msg_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single message by primary key."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM messages WHERE id = ?", (msg_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def update_read_status(msg_id: int, read: bool) -> bool:
    """Update read status of a message."""
    val = 1 if read else 0
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE messages SET read = ? WHERE id = ?", (val, msg_id))
        conn.commit()
        return cursor.rowcount > 0


def update_message_status(
    msg_id: int,
    status: str,
    error: Optional[str] = None,
    sent_at: Optional[str] = None,
    modem_sms_id: Optional[str] = None,
) -> bool:
    """Update outgoing message delivery status."""
    fields = ["status = ?"]
    params: List[Any] = [status]

    if error is not None:
        fields.append("error = ?")
        params.append(error)
    if sent_at is not None:
        fields.append("sent_at = ?")
        params.append(sent_at)
    if modem_sms_id is not None:
        fields.append("modem_sms_id = ?")
        params.append(modem_sms_id)

    params.append(msg_id)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"UPDATE messages SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()
        return cursor.rowcount > 0


def delete_message(msg_id: int) -> Optional[Dict[str, Any]]:
    """Delete message from database and return the deleted record."""
    msg = get_message_by_id(msg_id)
    if not msg:
        return None
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM messages WHERE id = ?", (msg_id,))
        conn.commit()
    return msg


def get_database_stats() -> Dict[str, int]:
    """Calculate aggregate counts for messages."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as total FROM messages")
        total = int(cursor.fetchone()["total"])

        cursor.execute(
            "SELECT COUNT(*) as unread FROM messages WHERE read = 0 AND direction = 'incoming'"
        )
        unread = int(cursor.fetchone()["unread"])

        cursor.execute(
            "SELECT COUNT(*) as incoming FROM messages WHERE direction = 'incoming'"
        )
        incoming = int(cursor.fetchone()["incoming"])

        cursor.execute(
            "SELECT COUNT(*) as outgoing FROM messages WHERE direction = 'outgoing'"
        )
        outgoing = int(cursor.fetchone()["outgoing"])

        return {
            "total": total,
            "unread": unread,
            "incoming": incoming,
            "outgoing": outgoing,
        }
