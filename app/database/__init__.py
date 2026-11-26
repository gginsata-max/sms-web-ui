# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Database package exports."""

from app.database.db import (
    delete_message,
    get_connection,
    get_database_stats,
    get_message_by_id,
    get_messages,
    init_db,
    message_exists,
    save_message,
    update_message_status,
    update_read_status,
)

__all__ = [
    "get_connection",
    "init_db",
    "message_exists",
    "save_message",
    "get_messages",
    "get_message_by_id",
    "update_read_status",
    "update_message_status",
    "delete_message",
    "get_database_stats",
]
