# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Shared pytest fixtures for isolated DB and mock modem tests."""

import sys
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import config
from app.database.db import init_db
from app.main import app
from app.modem import get_modem_client, modem_watcher, reset_modem_client


def _reset_watcher_state() -> None:
    """Reset internal watcher state between isolated test runs."""
    modem_watcher._running = False
    modem_watcher._task = None
    modem_watcher._registered_modem_path = None
    modem_watcher._last_signal = None
    modem_watcher._last_state = None
    modem_watcher._last_sim_status = None


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide an isolated SQLite DB, mock modem backend, and clean config."""
    db_file = tmp_path / "test_sms.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("MODEM_BACKEND", "mock")
    monkeypatch.setenv("ADMIN_PASSWORD", "test-secret")
    monkeypatch.setenv("SESSION_SECRET", "")
    monkeypatch.setenv("MODEM_POLL_INTERVAL", "60")
    monkeypatch.setenv("MODEM_AUTO_CLEAR_SIM", "true")
    monkeypatch.setenv("MODEM_MULTIPART_TIMEOUT", "1.0")
    monkeypatch.setenv("DEVICE_LABEL", "")

    config.reload()
    reset_modem_client()
    _reset_watcher_state()
    init_db()

    yield get_modem_client()

    reset_modem_client()
    _reset_watcher_state()


@pytest.fixture()
def api_client(isolated_env) -> Iterator[TestClient]:
    """Yield a FastAPI TestClient running with lifespan and mock modem."""
    with TestClient(app) as client:
        yield client
