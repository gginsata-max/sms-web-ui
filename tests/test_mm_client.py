# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Unit tests for ModemManagerClient D-Bus interaction flows using a fake bus."""

import asyncio
from typing import Any, Dict, List

import pytest

from app.config import config
from app.modem import mm_client as mm_client_mod
from app.modem.mm_client import ModemManagerClient


class FakeVariant:
    """Minimal stand-in for dbus_fast.Variant."""

    def __init__(self, signature: str, value: Any) -> None:
        self.signature = signature
        self.value = value


class FakeBusType:
    SYSTEM = "system"


class FakeInterface:
    """Dispatches D-Bus interface calls to the fake bus state."""

    def __init__(self, bus: "FakeMessageBus", path: str, iface_name: str) -> None:
        self.bus = bus
        self.path = path
        self.iface_name = iface_name

    async def call_get_managed_objects(self) -> Dict[str, Any]:
        if self.bus.fail_get_managed_objects:
            raise RuntimeError("Simulated D-Bus failure")
        return self.bus.managed_objects

    async def call_get_all(self, target_iface: str) -> Dict[str, FakeVariant]:
        return self.bus.properties.get((self.path, target_iface), {})

    async def call_list(self) -> List[str]:
        return list(self.bus.modem_sms_lists.get(self.path, []))

    async def call_create(self, props: Dict[str, FakeVariant]) -> str:
        self.bus.created_sms_payloads.append((self.path, props))
        sms_path = f"/org/freedesktop/ModemManager1/SMS/{len(self.bus.created_sms_payloads)}"
        return sms_path

    async def call_send(self) -> None:
        self.bus.sent_sms_paths.append(self.path)
        if self.bus.fail_send:
            raise RuntimeError("Simulated modem send failure")

    async def call_delete(self, sms_path: str) -> None:
        self.bus.deleted_sms_paths.append((self.path, sms_path))

    def on_added(self, cb) -> None:
        self.bus.added_callbacks.append(cb)

    def off_added(self, cb) -> None:
        self.bus.removed_callbacks.append(cb)


class FakeProxy:
    def __init__(self, bus: "FakeMessageBus", path: str) -> None:
        self.bus = bus
        self.path = path

    def get_interface(self, iface_name: str) -> FakeInterface:
        return FakeInterface(self.bus, self.path, iface_name)


class FakeMessageBus:
    """In-memory D-Bus MessageBus double for ModemManagerClient tests."""

    def __init__(self) -> None:
        self.connected = False
        self.disconnected_count = 0
        self.fail_get_managed_objects = False
        self.fail_send = False
        self.managed_objects: Dict[str, Any] = {}
        self.properties: Dict[tuple, Dict[str, FakeVariant]] = {}
        self.modem_sms_lists: Dict[str, List[str]] = {}
        self.created_sms_payloads: List[Any] = []
        self.sent_sms_paths: List[str] = []
        self.deleted_sms_paths: List[tuple] = []
        self.added_callbacks: List[Any] = []
        self.removed_callbacks: List[Any] = []

    async def connect(self) -> "FakeMessageBus":
        self.connected = True
        return self

    def disconnect(self) -> None:
        self.connected = False
        self.disconnected_count += 1

    async def introspect(self, service: str, path: str) -> Dict[str, str]:
        return {"service": service, "path": path}

    def get_proxy_object(self, service: str, path: str, intro: Any) -> FakeProxy:
        return FakeProxy(self, path)


@pytest.fixture()
def fake_mm(monkeypatch: pytest.MonkeyPatch):
    """Patch _import_dbus_fast to yield a fresh FakeMessageBus and ModemManagerClient."""
    bus = FakeMessageBus()
    monkeypatch.setattr(
        mm_client_mod,
        "_import_dbus_fast",
        lambda: (FakeBusType, FakeVariant, lambda bus_type=None: bus),
    )
    return ModemManagerClient(), bus


def test_modem_selector_auto_and_explicit_matching(
    isolated_env, fake_mm, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, bus = fake_mm
    m0 = "/org/freedesktop/ModemManager1/Modem/0"
    m1 = "/org/freedesktop/ModemManager1/Modem/1"
    bus.managed_objects = {
        m0: {"org.freedesktop.ModemManager1.Modem": {}},
        m1: {"org.freedesktop.ModemManager1.Modem": {}},
    }
    bus.properties[(m0, "org.freedesktop.ModemManager1.Modem")] = {
        "State": FakeVariant("i", 6),  # enabled
        "Manufacturer": FakeVariant("s", "VendorA"),
        "Model": FakeVariant("s", "ModemAlpha"),
        "EquipmentIdentifier": FakeVariant("s", "111111111111111"),
    }
    bus.properties[(m1, "org.freedesktop.ModemManager1.Modem")] = {
        "State": FakeVariant("i", 8),  # registered (higher priority in auto mode)
        "Manufacturer": FakeVariant("s", "VendorB"),
        "Model": FakeVariant("s", "EG25-G"),
        "EquipmentIdentifier": FakeVariant("s", "222222222222222"),
    }

    async def scenario() -> None:
        assert await client.get_modems() == [m0, m1]

        monkeypatch.setenv("MODEM_SELECTOR", "auto")
        config.reload()
        assert await client.get_primary_modem_path() == m1

        monkeypatch.setenv("MODEM_SELECTOR", "111111111111111")
        config.reload()
        assert await client.get_primary_modem_path() == m0

        monkeypatch.setenv("MODEM_SELECTOR", "EG25-G")
        config.reload()
        assert await client.get_primary_modem_path() == m1

        monkeypatch.setenv("MODEM_SELECTOR", m0)
        config.reload()
        assert await client.get_primary_modem_path() == m0

    asyncio.run(scenario())


def test_modem_sim_slots_fallback_and_sms_listing(isolated_env, fake_mm) -> None:
    client, bus = fake_mm
    m0 = "/org/freedesktop/ModemManager1/Modem/0"
    sim1 = "/org/freedesktop/ModemManager1/SIM/1"
    sms1 = "/org/freedesktop/ModemManager1/SMS/10"

    bus.managed_objects = {m0: {"org.freedesktop.ModemManager1.Modem": {}}}
    bus.properties[(m0, "org.freedesktop.ModemManager1.Modem")] = {
        "State": FakeVariant("i", 8),
        "SignalQuality": FakeVariant("(ub)", (74, True)),
        "Manufacturer": FakeVariant("s", "PinePhone"),
        "Model": FakeVariant("s", "EG25"),
        "Sim": FakeVariant("o", "/"),
        "SimSlots": FakeVariant("ao", ["/", sim1]),
        "EquipmentIdentifier": FakeVariant("s", "999999999999999"),
    }
    bus.properties[(m0, "org.freedesktop.ModemManager1.Modem.Modem3gpp")] = {
        "OperatorName": FakeVariant("s", "Carrier3GPP"),
        "OperatorCode": FakeVariant("s", "90101"),
        "RegistrationState": FakeVariant("u", 1),
    }
    bus.properties[(sim1, "org.freedesktop.ModemManager1.Sim")] = {
        "Active": FakeVariant("b", True),
        "OperatorName": FakeVariant("s", ""),  # triggers fallback to Modem3gpp
        "OperatorId": FakeVariant("s", "90101"),
        "Imsi": FakeVariant("s", "901010000000001"),
    }
    bus.modem_sms_lists[m0] = [sms1]
    bus.properties[(sms1, "org.freedesktop.ModemManager1.Sms")] = {
        "Number": FakeVariant("s", "+15551112233"),
        "Text": FakeVariant("s", "Hello D-Bus"),
        "Timestamp": FakeVariant("s", "2026-11-26T12:00:00Z"),
        "SMSC": FakeVariant("s", "+15550000000"),
        "State": FakeVariant("u", 3),
        "Storage": FakeVariant("u", 1),
        "PduType": FakeVariant("u", 1),
    }

    async def scenario() -> None:
        info = await client.get_modem_info()
        assert info["available"] is True
        assert info["sim_path"] == sim1
        assert info["signal_quality"] == 74

        sim_info = await client.get_sim_info()
        assert sim_info["ready"] is True
        assert sim_info["operator_name"] == "Carrier3GPP"

        items = await client.list_modem_sms()
        assert len(items) == 1
        assert items[0]["state_code"] == 3
        assert items[0]["storage"] == "sm"
        assert items[0]["pdu_type"] == 1
        assert items[0]["text"] == "Hello D-Bus"

    asyncio.run(scenario())


def test_send_sms_cleanup_and_signal_rebinding(
    isolated_env, fake_mm, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, bus = fake_mm
    m0 = "/org/freedesktop/ModemManager1/Modem/0"
    bus.managed_objects = {m0: {"org.freedesktop.ModemManager1.Modem": {}}}

    async def scenario() -> None:
        # 1. Auto-clear enabled: successful send cleans up temporary modem SMS object
        monkeypatch.setenv("MODEM_AUTO_CLEAR_SIM", "true")
        config.reload()
        ok, _, path = await client.send_sms("+15551234567", "Test body", modem_path=m0)
        assert ok is True
        assert path == "/org/freedesktop/ModemManager1/SMS/1"
        assert (m0, path) in bus.deleted_sms_paths

        # 2. Failed call_send still cleans up temporary created SMS object
        bus.fail_send = True
        ok_fail, err, path_fail = await client.send_sms("+15551234567", "Fail body", modem_path=m0)
        assert ok_fail is False
        assert "Simulated modem send failure" in err
        assert path_fail is None
        assert (m0, "/org/freedesktop/ModemManager1/SMS/2") in bus.deleted_sms_paths

        # 3. Auto-clear disabled skips deletion
        bus.fail_send = False
        monkeypatch.setenv("MODEM_AUTO_CLEAR_SIM", "false")
        config.reload()
        ok_keep, _, path_keep = await client.send_sms("+15551234567", "Keep", modem_path=m0)
        assert ok_keep is True
        assert (m0, path_keep) not in bus.deleted_sms_paths

        # 4. Signal registration and unregistration on rebind
        cb1 = lambda p, r: None
        cb2 = lambda p, r: None
        assert await client.register_sms_added_callback(cb1, modem_path=m0) == m0
        assert await client.register_sms_added_callback(cb2, modem_path=m0) == m0
        assert cb1 in bus.removed_callbacks
        assert cb2 in bus.added_callbacks

        # 5. D-Bus failure resets cached bus connection cleanly
        bus.fail_get_managed_objects = True
        assert await client.get_modems() == []
        assert bus.disconnected_count >= 1

    asyncio.run(scenario())
