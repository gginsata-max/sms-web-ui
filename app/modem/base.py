# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Abstract modem client contract and shared ModemManager status mappings."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Tuple

MODEM_STATE_MAP: Dict[int, str] = {
    -1: "failed",
    0: "unknown",
    1: "initializing",
    2: "locked",
    3: "disabled",
    4: "disabling",
    5: "enabling",
    6: "enabled",
    7: "searching",
    8: "registered",
    9: "disconnecting",
    10: "connecting",
    11: "connected",
}

SMS_STATE_MAP: Dict[int, str] = {
    0: "unknown",
    1: "stored",
    2: "receiving",
    3: "received",
    4: "sending",
    5: "sent",
}

STORAGE_MAP: Dict[int, str] = {
    0: "unknown",
    1: "sm",
    2: "me",
    3: "mt",
    4: "sr",
    5: "bm",
    6: "ta",
}

SmsAddedCallback = Callable[[str, bool], None]


class ModemClient(ABC):
    """Abstract interface for cellular modem telemetry and SMS operations."""

    @abstractmethod
    async def get_modems(self) -> List[str]:
        """Discover all active modem object paths."""

    @abstractmethod
    async def get_primary_modem_path(self) -> Optional[str]:
        """Select the primary modem path according to configuration."""

    @abstractmethod
    async def get_modem_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetch modem hardware metadata, registration state, and signal quality."""

    @abstractmethod
    async def get_sim_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetch active SIM status and operator information."""

    @abstractmethod
    async def get_signal_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetch current signal quality percentage and state."""

    @abstractmethod
    async def list_modem_sms(
        self, modem_path: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List SMS objects currently stored on the modem."""

    @abstractmethod
    async def get_sms_properties(self, sms_path: str) -> Optional[Dict[str, Any]]:
        """Fetch metadata and body properties for a single SMS object."""

    @abstractmethod
    async def send_sms(
        self, recipient: str, text: str, modem_path: Optional[str] = None
    ) -> Tuple[bool, str, Optional[str]]:
        """Send an SMS and return (success, detail_message, modem_sms_path)."""

    @abstractmethod
    async def delete_modem_sms(
        self, sms_path: str, modem_path: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Delete an SMS object from modem/SIM storage."""

    @abstractmethod
    async def register_sms_added_callback(
        self, callback: SmsAddedCallback, modem_path: Optional[str] = None
    ) -> Optional[str]:
        """Subscribe to incoming SMS events and return the bound modem path."""

    @abstractmethod
    async def close(self) -> None:
        """Release underlying transport resources."""
