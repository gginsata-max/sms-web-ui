# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""ModemManager D-Bus client for cross-device Linux cellular hardware."""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple

from app.config import config
from app.modem.base import (
    MODEM_STATE_MAP,
    SMS_STATE_MAP,
    STORAGE_MAP,
    ModemClient,
    SmsAddedCallback,
)

logger = logging.getLogger("sms_web_ui.modem")

_PREFERRED_STATE_RANK = {
    11: 0,  # connected
    8: 1,   # registered
    10: 2,  # connecting
    7: 3,   # searching
    6: 4,   # enabled
}


def _import_dbus_fast():
    """Import dbus-fast lazily so non-D-Bus environments and mock tests still run."""
    try:
        from dbus_fast import BusType, Variant
        from dbus_fast.aio import MessageBus

        return BusType, Variant, MessageBus
    except ImportError as exc:
        raise RuntimeError(
            "dbus-fast is not installed. Install dbus-fast or set MODEM_BACKEND=mock."
        ) from exc


class ModemManagerClient(ModemClient):
    """Async D-Bus client communicating with org.freedesktop.ModemManager1."""

    def __init__(self) -> None:
        self._bus: Any = None
        self._lock = asyncio.Lock()
        self._signal_iface: Any = None
        self._signal_callback: Optional[SmsAddedCallback] = None

    async def get_bus(self) -> Any:
        """Get or initialize the system D-Bus connection."""
        BusType, _, MessageBus = _import_dbus_fast()
        async with self._lock:
            if self._bus is None or not self._bus.connected:
                self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
            return self._bus

    async def _reset_bus(self) -> None:
        """Reset cached D-Bus connection after transport errors."""
        async with self._lock:
            bus = self._bus
            self._bus = None
            self._signal_iface = None
            self._signal_callback = None
        if bus is not None:
            try:
                bus.disconnect()
            except Exception:
                pass

    async def close(self) -> None:
        """Disconnect active D-Bus session."""
        await self._reset_bus()

    async def get_modems(self) -> List[str]:
        """Discover all active modem object paths in ModemManager."""
        try:
            bus = await self.get_bus()
            intro = await bus.introspect(
                "org.freedesktop.ModemManager1", "/org/freedesktop/ModemManager1"
            )
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1",
                "/org/freedesktop/ModemManager1",
                intro,
            )
            om = proxy.get_interface("org.freedesktop.DBus.ObjectManager")
            objects = await om.call_get_managed_objects()

            modems = [
                path
                for path, ifaces in objects.items()
                if "org.freedesktop.ModemManager1.Modem" in ifaces
            ]
            return sorted(modems)
        except Exception as exc:
            logger.error("Failed to list modems: %s", exc)
            await self._reset_bus()
            return []

    async def get_primary_modem_path(self) -> Optional[str]:
        """Select primary modem using MODEM_SELECTOR or best available modem."""
        modems = await self.get_modems()
        if not modems:
            return None

        selector = config.MODEM_SELECTOR
        if selector and selector.lower() != "auto":
            needle = selector.lower()
            if selector in modems:
                return selector
            for path in modems:
                if needle in path.lower():
                    return path
                info = await self.get_modem_info(path)
                haystack = " ".join(
                    str(info.get(k) or "")
                    for k in ("equipment_id", "manufacturer", "model")
                ).lower()
                if needle in haystack:
                    return path
            logger.warning(
                "MODEM_SELECTOR=%r did not match any modem; falling back to first.",
                selector,
            )
            return modems[0]

        if len(modems) == 1:
            return modems[0]

        best_path = modems[0]
        best_rank = 999
        for path in modems:
            info = await self.get_modem_info(path)
            rank = _PREFERRED_STATE_RANK.get(info.get("state_code", 0), 50)
            if rank < best_rank:
                best_rank = rank
                best_path = path
        return best_path

    async def get_modem_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetch comprehensive modem metadata, status, and network info."""
        target_path = modem_path or await self.get_primary_modem_path()
        if not target_path:
            return {
                "available": False,
                "path": None,
                "status": "unavailable",
                "error": "No modem detected",
            }

        try:
            bus = await self.get_bus()
            intro = await bus.introspect(
                "org.freedesktop.ModemManager1", target_path
            )
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", target_path, intro
            )
            props_iface = proxy.get_interface("org.freedesktop.DBus.Properties")
            modem_props = await props_iface.call_get_all(
                "org.freedesktop.ModemManager1.Modem"
            )

            state_code = (
                modem_props.get("State").value if "State" in modem_props else 0
            )
            state_str = MODEM_STATE_MAP.get(state_code, f"code_{state_code}")

            signal_tuple = (
                modem_props.get("SignalQuality").value
                if "SignalQuality" in modem_props
                else (0, False)
            )
            signal_pct = signal_tuple[0] if signal_tuple else 0

            operator_name = None
            operator_code = None
            registration_state = None
            try:
                modem_3gpp = await props_iface.call_get_all(
                    "org.freedesktop.ModemManager1.Modem.Modem3gpp"
                )
                operator_name = (
                    modem_3gpp.get("OperatorName").value
                    if "OperatorName" in modem_3gpp
                    else None
                )
                operator_code = (
                    modem_3gpp.get("OperatorCode").value
                    if "OperatorCode" in modem_3gpp
                    else None
                )
                registration_state = (
                    modem_3gpp.get("RegistrationState").value
                    if "RegistrationState" in modem_3gpp
                    else None
                )
            except Exception:
                pass

            sim_path = modem_props.get("Sim").value if "Sim" in modem_props else None
            if (not sim_path or sim_path == "/") and "SimSlots" in modem_props:
                slots = modem_props.get("SimSlots").value or []
                valid_slots = [s for s in slots if s and s != "/"]
                sim_path = valid_slots[0] if valid_slots else None

            return {
                "available": True,
                "path": target_path,
                "manufacturer": (
                    modem_props.get("Manufacturer").value
                    if "Manufacturer" in modem_props
                    else "Unknown"
                ),
                "model": (
                    modem_props.get("Model").value
                    if "Model" in modem_props
                    else "Unknown"
                ),
                "state_code": state_code,
                "state": state_str,
                "power_state": (
                    modem_props.get("PowerState").value
                    if "PowerState" in modem_props
                    else None
                ),
                "signal_quality": signal_pct,
                "operator_name": operator_name or "N/A",
                "operator_code": operator_code or "N/A",
                "registration_state": registration_state,
                "sim_path": sim_path if sim_path and sim_path != "/" else None,
                "equipment_id": (
                    modem_props.get("EquipmentIdentifier").value
                    if "EquipmentIdentifier" in modem_props
                    else None
                ),
            }
        except Exception as exc:
            logger.error("Error retrieving modem info for %s: %s", target_path, exc)
            return {
                "available": False,
                "path": target_path,
                "status": "error",
                "error": str(exc),
            }

    async def get_sim_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetch SIM status and subscriber information."""
        modem_info = await self.get_modem_info(modem_path)
        sim_path = modem_info.get("sim_path")

        if not sim_path:
            return {
                "ready": False,
                "path": None,
                "status": "Missing",
                "operator_name": None,
            }

        try:
            bus = await self.get_bus()
            intro = await bus.introspect("org.freedesktop.ModemManager1", sim_path)
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", sim_path, intro
            )
            props_iface = proxy.get_interface("org.freedesktop.DBus.Properties")
            sim_props = await props_iface.call_get_all(
                "org.freedesktop.ModemManager1.Sim"
            )

            active = bool(sim_props.get("Active").value) if "Active" in sim_props else False
            operator_name = (
                sim_props.get("OperatorName").value
                if "OperatorName" in sim_props
                else None
            )
            operator_id = (
                sim_props.get("OperatorId").value
                if "OperatorId" in sim_props
                else None
            )
            imsi = sim_props.get("Imsi").value if "Imsi" in sim_props else None

            return {
                "ready": True,
                "path": sim_path,
                "active": active,
                "status": "Ready" if active else "Inactive",
                "operator_name": operator_name or modem_info.get("operator_name"),
                "operator_id": operator_id,
                "imsi": imsi,
            }
        except Exception as exc:
            logger.error("Error retrieving SIM info: %s", exc)
            return {
                "ready": False,
                "path": sim_path,
                "status": "Error",
                "error": str(exc),
            }

    async def get_signal_info(
        self, modem_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetch current signal strength percentage and status."""
        modem_info = await self.get_modem_info(modem_path)
        return {
            "signal_percent": modem_info.get("signal_quality", 0),
            "state": modem_info.get("state", "unknown"),
            "operator": modem_info.get("operator_name", "N/A"),
        }

    async def list_modem_sms(
        self, modem_path: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List and retrieve all SMS objects stored on the modem."""
        target_path = modem_path or await self.get_primary_modem_path()
        if not target_path:
            return []

        try:
            bus = await self.get_bus()
            intro = await bus.introspect(
                "org.freedesktop.ModemManager1", target_path
            )
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", target_path, intro
            )
            messaging = proxy.get_interface(
                "org.freedesktop.ModemManager1.Modem.Messaging"
            )
            sms_paths = await messaging.call_list()

            messages = []
            for path in sms_paths:
                msg_data = await self.get_sms_properties(path)
                if msg_data:
                    messages.append(msg_data)
            return messages
        except Exception as exc:
            logger.error("Error listing modem SMS: %s", exc)
            return []

    async def get_sms_properties(self, sms_path: str) -> Optional[Dict[str, Any]]:
        """Fetch all metadata properties for an individual SMS object path."""
        try:
            bus = await self.get_bus()
            intro = await bus.introspect("org.freedesktop.ModemManager1", sms_path)
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", sms_path, intro
            )
            props_iface = proxy.get_interface("org.freedesktop.DBus.Properties")
            props = await props_iface.call_get_all("org.freedesktop.ModemManager1.Sms")

            state_code = props.get("State").value if "State" in props else 0
            storage_code = props.get("Storage").value if "Storage" in props else 0
            pdu_type = props.get("PduType").value if "PduType" in props else 0
            text_val = props.get("Text").value if "Text" in props else ""

            return {
                "modem_sms_id": sms_path,
                "number": props.get("Number").value if "Number" in props else "",
                "text": text_val or "",
                "timestamp": props.get("Timestamp").value if "Timestamp" in props else "",
                "smsc": props.get("SMSC").value if "SMSC" in props else "",
                "state_code": state_code,
                "state": SMS_STATE_MAP.get(state_code, f"state_{state_code}"),
                "storage_code": storage_code,
                "storage": STORAGE_MAP.get(storage_code, f"storage_{storage_code}"),
                "pdu_type": pdu_type,
            }
        except Exception as exc:
            logger.debug("Failed reading SMS properties for %s: %s", sms_path, exc)
            return None

    async def send_sms(
        self, recipient: str, text: str, modem_path: Optional[str] = None
    ) -> Tuple[bool, str, Optional[str]]:
        """Create and send an SMS via ModemManager."""
        target_path = modem_path or await self.get_primary_modem_path()
        if not target_path:
            return False, "No active modem available", None

        messaging = None
        sms_path: Optional[str] = None
        try:
            _, Variant, _ = _import_dbus_fast()
            bus = await self.get_bus()
            intro = await bus.introspect(
                "org.freedesktop.ModemManager1", target_path
            )
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", target_path, intro
            )
            messaging = proxy.get_interface(
                "org.freedesktop.ModemManager1.Modem.Messaging"
            )

            sms_props = {
                "number": Variant("s", recipient.strip()),
                "text": Variant("s", text.strip()),
            }
            sms_path = await messaging.call_create(sms_props)
            logger.info("SMS object created at %s", sms_path)

            sms_intro = await bus.introspect("org.freedesktop.ModemManager1", sms_path)
            sms_proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", sms_path, sms_intro
            )
            sms_iface = sms_proxy.get_interface("org.freedesktop.ModemManager1.Sms")
            await sms_iface.call_send()
            logger.info("SMS sent successfully via modem at %s", sms_path)
            return True, "SMS sent successfully", sms_path
        except Exception as exc:
            err_msg = str(exc)
            logger.error("Failed to send SMS to %s: %s", recipient, err_msg)
            return False, err_msg, None
        finally:
            if messaging is not None and sms_path and config.MODEM_AUTO_CLEAR_SIM:
                try:
                    await messaging.call_delete(sms_path)
                except Exception as del_err:
                    logger.debug("Outgoing SMS cleanup notice: %s", del_err)

    async def delete_modem_sms(
        self, sms_path: str, modem_path: Optional[str] = None
    ) -> Tuple[bool, str]:
        """Delete an SMS object directly from the modem's storage."""
        target_path = modem_path or await self.get_primary_modem_path()
        if not target_path:
            return False, "No modem available"

        try:
            bus = await self.get_bus()
            intro = await bus.introspect(
                "org.freedesktop.ModemManager1", target_path
            )
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", target_path, intro
            )
            messaging = proxy.get_interface(
                "org.freedesktop.ModemManager1.Modem.Messaging"
            )
            await messaging.call_delete(sms_path)
            logger.info("Deleted SMS %s from modem storage", sms_path)
            return True, "SMS deleted from modem storage"
        except Exception as exc:
            logger.error("Failed to delete SMS %s from modem: %s", sms_path, exc)
            return False, str(exc)

    async def register_sms_added_callback(
        self, callback: SmsAddedCallback, modem_path: Optional[str] = None
    ) -> Optional[str]:
        """Subscribe to ModemManager Messaging.Added signal for a modem."""
        target_path = modem_path or await self.get_primary_modem_path()
        if not target_path:
            return None

        try:
            if (
                self._signal_iface is not None
                and self._signal_callback is not None
                and hasattr(self._signal_iface, "off_added")
            ):
                try:
                    self._signal_iface.off_added(self._signal_callback)
                except Exception:
                    pass

            bus = await self.get_bus()
            intro = await bus.introspect(
                "org.freedesktop.ModemManager1", target_path
            )
            proxy = bus.get_proxy_object(
                "org.freedesktop.ModemManager1", target_path, intro
            )
            messaging = proxy.get_interface(
                "org.freedesktop.ModemManager1.Modem.Messaging"
            )
            messaging.on_added(callback)
            self._signal_iface = messaging
            self._signal_callback = callback
            return target_path
        except Exception as exc:
            logger.error("Failed to subscribe Messaging.Added on %s: %s", target_path, exc)
            return None
