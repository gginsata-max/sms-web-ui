# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Environment configuration loader and runtime settings for SMS Web UI."""

import os
import secrets
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent


def _parse_bool(value: str, default: bool = True) -> bool:
    """Parse common boolean strings from environment variables."""
    normalized = value.strip().lower()
    if normalized in ("1", "true", "yes", "on"):
        return True
    if normalized in ("0", "false", "no", "off"):
        return False
    return default


def load_dotenv_file(path: Path) -> None:
    """Load key=value pairs from a .env file without overriding OS env vars."""
    if not path.is_file():
        return

    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue

        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            continue

        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].rstrip()

        os.environ.setdefault(key, val)


class Config:
    """Runtime configuration container populated from environment variables."""

    BASE_DIR: Path = BASE_DIR

    def __init__(self) -> None:
        self._cached_secret: Optional[str] = None
        self._cached_secret_db: Optional[str] = None
        self.reload()

    def reload(self) -> None:
        """Reload configuration values from .env and process environment."""
        load_dotenv_file(self.BASE_DIR / ".env")

        self.APP_NAME: str = os.getenv("APP_NAME", "SMS Web UI").strip() or "SMS Web UI"
        self.HOST: str = os.getenv("HOST", "0.0.0.0")
        self.PORT: int = int(os.getenv("PORT", "7002"))
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

        default_db = str(self.BASE_DIR / "data" / "sms.db")
        self.DATABASE_PATH: str = os.getenv("DATABASE_PATH", default_db)

        default_cert = str(self.BASE_DIR / "certs" / "server.crt")
        default_key = str(self.BASE_DIR / "certs" / "server.key")
        self.CERT_PATH: str = os.getenv("CERT_PATH", default_cert)
        self.KEY_PATH: str = os.getenv("KEY_PATH", default_key)

        self.ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin")
        self.SESSION_SECRET: str = os.getenv("SESSION_SECRET", "").strip()

        self.MODEM_BACKEND: str = (
            os.getenv("MODEM_BACKEND", "modemmanager").strip().lower()
        )
        self.MODEM_SELECTOR: str = os.getenv("MODEM_SELECTOR", "auto").strip() or "auto"
        self.MODEM_POLL_INTERVAL: int = max(
            1, int(os.getenv("MODEM_POLL_INTERVAL", "5"))
        )
        self.MODEM_AUTO_CLEAR_SIM: bool = _parse_bool(
            os.getenv("MODEM_AUTO_CLEAR_SIM", "true"), default=True
        )
        self.MODEM_MULTIPART_TIMEOUT: float = max(
            0.5, float(os.getenv("MODEM_MULTIPART_TIMEOUT", "7.5"))
        )
        self.DEVICE_LABEL: str = os.getenv("DEVICE_LABEL", "").strip()

        # Invalidate cached generated secret so updated env/db path takes effect
        self._cached_secret = None
        self._cached_secret_db = None

    def get_session_secret(self) -> str:
        """Return configured session secret or persist a generated one beside the DB."""
        if self.SESSION_SECRET:
            return self.SESSION_SECRET

        if self._cached_secret and self._cached_secret_db == self.DATABASE_PATH:
            return self._cached_secret

        secret_file = Path(self.DATABASE_PATH).parent / ".session_secret"
        if secret_file.is_file():
            try:
                stored = secret_file.read_text(encoding="utf-8").strip()
                if stored:
                    self._cached_secret = stored
                    self._cached_secret_db = self.DATABASE_PATH
                    return stored
            except OSError:
                pass

        generated = secrets.token_hex(32)
        try:
            secret_file.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(
                str(secret_file),
                os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                0o600,
            )
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(generated)
        except OSError:
            pass

        self._cached_secret = generated
        self._cached_secret_db = self.DATABASE_PATH
        return generated


config = Config()
