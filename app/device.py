# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Runtime Linux device and OS detection helpers."""

import platform
import socket
from pathlib import Path
from typing import Dict

from app.config import config


def _read_clean_text(path: Path) -> str:
    """Read a sysfs or proc text file and strip NUL bytes and whitespace."""
    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        return raw.replace("\x00", "").strip()
    except OSError:
        return ""


def _detect_device_model() -> str:
    """Detect hardware model from devicetree, DMI, or CPU architecture."""
    dt_model = _read_clean_text(Path("/sys/firmware/devicetree/base/model"))
    if dt_model:
        return dt_model

    dmi_name = _read_clean_text(Path("/sys/class/dmi/id/product_name"))
    if dmi_name:
        return dmi_name

    return platform.machine() or "Linux Device"


def _detect_os_name() -> str:
    """Detect Linux distribution PRETTY_NAME from /etc/os-release."""
    os_release = Path("/etc/os-release")
    if os_release.is_file():
        try:
            for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("PRETTY_NAME="):
                    val = line.split("=", 1)[1].strip()
                    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                        val = val[1:-1]
                    if val:
                        return val
        except OSError:
            pass
    return platform.system() or "Linux"


def get_device_info() -> Dict[str, str]:
    """Return dynamic host device metadata for UI and telemetry."""
    model = _detect_device_model()
    os_name = _detect_os_name()
    hostname = socket.gethostname() or "linux"
    arch = platform.machine() or "unknown"

    if config.DEVICE_LABEL:
        label = config.DEVICE_LABEL
    elif model and os_name and model != os_name:
        label = f"{model} • {os_name}"
    else:
        label = model or os_name or "Linux Cellular Gateway"

    return {
        "label": label,
        "model": model,
        "os": os_name,
        "hostname": hostname,
        "arch": arch,
        "backend": config.MODEM_BACKEND,
    }
