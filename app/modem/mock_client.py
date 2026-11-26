# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""In-memory mock modem client for local development and automated testing."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.modem.base import (
    MODEM_STATE_MAP,
    SMS_STATE_MAP,
    STORAGE_MAP,
    ModemClient,
    SmsAddedCallback,
)


class MockModemClient(ModemClient):
    """Simulates a ModemManager cellular modem without real hardware or D-Bus."""

    def __init__(self) -> None:
        self.available: bool = True
        self.modem_path: str = "/org/freedesktop/ModemManager1/Modem/0"
        self.manufacturer: str = "Generic Linux Modem"
        self.model: str = "Virtual Cellular LTE"
        self.state_code: int = 8  # registered
        self.signal_quality: int = 82
        self.operator_name: str = "MockMobile"
        self.operator_code: str = "00101"
        self.sim_active: bool = True
        self.sim_path: Optional[str] = "/org/freedesktop/ModemManager1/SIM/0"
        self.equipment_id: str = "000000000000000"
        self._sms_counter: int = 0
        self._sms_store: Dict[str, Dict[str, Any]] = {}
        self._callbacks: List[SmsAddedCallback] = []
        self.deleted_paths: List[str] = []

    async def get_modems(self) -> List[str]:
        return [self.modem_path] if self.available else []

    async def get_primary_modem_path(self) -> Optional[str]:
        return self.modem_path if self.available else None

    async def get_modem_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        target_path = modem_path or await self.get_primary_modem_path()
        if not self.available or not target_path:
            return {
                "available": False,
                "path": None,
                "status": "unavailable",
                "error": "No mock modem available",
            }
        return {
            "available": True,
            "path": target_path,
            "manufacturer": self.manufacturer,
            "model": self.model,
            "state_code": self.state_code,
            "state": MODEM_STATE_MAP.get(self.state_code, "unknown"),
            "power_state": 3,
            "signal_quality": self.signal_quality,
            "operator_name": self.operator_name,
            "operator_code": self.operator_code,
            "registration_state": 1,
            "sim_path": self.sim_path,
            "equipment_id": self.equipment_id,
        }

    async def get_sim_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self.available or not self.sim_path:
            return {
                "ready": False,
                "path": None,
                "status": "Missing",
                "operator_name": None,
            }
        return {
            "ready": True,
            "path": self.sim_path,
            "active": self.sim_active,
            "status": "Ready" if self.sim_active else "Inactive",
            "operator_name": self.operator_name,
            "operator_id": self.operator_code,
            "imsi": "001010000000001",
        }

    async def get_signal_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        info = await self.get_modem_info(modem_path)
        return {
            "signal_percent": info.get("signal_quality", 0),
            "state": info.get("state", "unknown"),
            "operator": info.get("operator_name", "N/A"),
        }

    async def list_modem_sms(
        self, modem_path: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.available:
            return []
        return [dict(item) for item in self._sms_store.values()]

    async def get_sms_properties(self, sms_path: str) -> Optional[Dict[str, Any]]:
        item = self._sms_store.get(sms_path)
        return dict(item) if item else None

    async def send_sms(
        self, recipient: str, text: str, modem_path: Optional[str] = None
    ) -> Tuple[bool, str, Optional[str]]:
        if not self.available:
            return False, "No active modem available", None

        clean_recipient = recipient.strip()
        if clean_recipient == "+0":
            return False, "Simulated invalid recipient", None

        self._sms_counter += 1
        sms_path = f"/org/freedesktop/ModemManager1/SMS/{self._sms_counter}"
        return True, "SMS sent successfully (mock)", sms_path

    async def delete_modem_sms(
        self, sms_path: str, modem_path: Optional[str] = None
    ) -> Tuple[bool, str]:
        self.deleted_paths.append(sms_path)
        self._sms_store.pop(sms_path, None)
        return True, "SMS deleted from mock storage"

    async def register_sms_added_callback(
        self, callback: SmsAddedCallback, modem_path: Optional[str] = None
    ) -> Optional[str]:
        target_path = modem_path or await self.get_primary_modem_path()
        if not target_path:
            return None
        if callback not in self._callbacks:
            self._callbacks.append(callback)
        return target_path

    async def close(self) -> None:
        self._callbacks.clear()

    def inject_incoming_sms(
        self,
        sender: str,
        text: str,
        timestamp: Optional[str] = None,
        pdu_type: int = 1,
        state_code: int = 3,
        storage_code: int = 1,
        smsc: str = "+0000000000",
        emit_signal: bool = True,
    ) -> str:
        """Insert a synthetic SMS into mock hardware storage and trigger Added signal."""
        self._sms_counter += 1
        sms_path = f"/org/freedesktop/ModemManager1/SMS/{self._sms_counter}"
        ts = timestamp or datetime.now(timezone.utc).isoformat()
        self._sms_store[sms_path] = {
            "modem_sms_id": sms_path,
            "number": sender,
            "text": text,
            "timestamp": ts,
            "smsc": smsc,
            "state_code": state_code,
            "state": SMS_STATE_MAP.get(state_code, f"state_{state_code}"),
            "storage_code": storage_code,
            "storage": STORAGE_MAP.get(storage_code, f"storage_{storage_code}"),
            "pdu_type": pdu_type,
        }
        if emit_signal:
            received = pdu_type == 1
            for cb in list(self._callbacks):
                cb(sms_path, received)
        return sms_path
