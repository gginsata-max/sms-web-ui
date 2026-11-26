# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Automated online SQLite database backup script."""

import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import config


def backup_database() -> str:
    """Perform an online, non-blocking backup of the SMS SQLite database."""
    source_path = config.DATABASE_PATH
    if not os.path.exists(source_path):
        raise FileNotFoundError(f"Database not found at {source_path}")

    backup_dir = Path(source_path).parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    target_path = backup_dir / f"sms_backup_{timestamp}.db"

    source_conn = sqlite3.connect(source_path)
    target_conn = sqlite3.connect(str(target_path))
    try:
        with target_conn:
            source_conn.backup(target_conn)
    finally:
        source_conn.close()
        target_conn.close()

    print(f"Database successfully backed up to: {target_path}")
    return str(target_path)


if __name__ == "__main__":
    backup_database()
