# SPDX-License-Identifier: MIT
# Copyright (c) 2026 SMS Web UI Contributors.

"""Background watcher listening for incoming SMS signals and modem state changes."""

import asyncio
import logging
from typing import Optional

from app.config import config
from app.database.db import get_message_by_id, save_message
from app.modem.registry import get_modem_client
from app.websocket.manager import ws_manager

logger = logging.getLogger("sms_web_ui.watcher")


class ModemWatcher:
    """Watches modem events and synchronizes incoming messages and telemetry."""

    def __init__(self) -> None:
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._registered_modem_path: Optional[str] = None
        self._last_signal: Optional[int] = None
        self._last_state: Optional[str] = None
        self._last_sim_status: Optional[str] = None
        self._incoming_lock = asyncio.Lock()

    async def start(self) -> None:
        """Start the background watcher service."""
        if self._running:
            return
        self._running = True
        logger.info("Starting ModemWatcher service (backend=%s)...", config.MODEM_BACKEND)
        await self.sync_existing_messages(is_boot=True)
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        """Stop background watcher and release modem transport resources."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self._registered_modem_path = None
        try:
            await get_modem_client().close()
        except Exception:
            pass
        logger.info("ModemWatcher service stopped.")

    async def sync_existing_messages(self, is_boot: bool = False) -> None:
        """Scan modem storage, import received SMS into SQLite, and optionally clear SIM."""
        client = get_modem_client()
        try:
            messages = await client.list_modem_sms()
            if not messages:
                return

            for msg in messages:
                path = msg.get("modem_sms_id")
                state_code = msg.get("state_code", 0)
                pdu_type = msg.get("pdu_type", 0)

                # Process only incoming DELIVER PDUs (PduType 1) that are received (State 3)
                if pdu_type != 1 or state_code != 3:
                    continue

                sender = msg.get("number")
                text = msg.get("text", "")
                timestamp = msg.get("timestamp")
                storage = msg.get("storage")
                smsc = msg.get("smsc")

                msg_id, is_new = save_message(
                    direction="incoming",
                    sender=sender,
                    recipient=None,
                    text=text,
                    status="received",
                    read=1 if is_boot else 0,
                    modem_sms_id=path,
                    storage=storage,
                    smsc=smsc,
                    timestamp=timestamp,
                )

                if is_new and not is_boot:
                    logger.info(
                        "New SMS captured via sweep (id=%d, sender=%s)", msg_id, sender
                    )
                    record = get_message_by_id(msg_id)
                    await ws_manager.broadcast("sms_received", record)

                if path and config.MODEM_AUTO_CLEAR_SIM:
                    del_ok, del_err = await client.delete_modem_sms(path)
                    if del_ok:
                        logger.info("Cleared SMS %s from modem storage", path)
                    else:
                        logger.warning(
                            "Could not clear SMS %s from modem storage: %s",
                            path,
                            del_err,
                        )
        except Exception as exc:
            logger.error("Failed during SMS sync: %s", exc)

    async def _ensure_signals(self) -> bool:
        """Register or re-register SMS Added signal handler if modem path changed."""
        client = get_modem_client()
        try:
            primary_path = await client.get_primary_modem_path()
            if not primary_path:
                self._registered_modem_path = None
                return False

            if primary_path == self._registered_modem_path:
                return True

            def on_sms_added(path: str, received: bool) -> None:
                logger.info(
                    "Modem signal Added: sms_path=%s, received=%s", path, received
                )
                if not received:
                    return
                asyncio.create_task(self._handle_incoming_sms(path))

            bound_path = await client.register_sms_added_callback(
                on_sms_added, modem_path=primary_path
            )
            if bound_path:
                self._registered_modem_path = bound_path
                logger.info("SMS signal handler registered on %s", bound_path)
                return True

            self._registered_modem_path = None
            return False
        except Exception as exc:
            self._registered_modem_path = None
            logger.error("Failed to register modem signals: %s", exc)
            return False

    async def _handle_incoming_sms(self, sms_path: str) -> None:
        """Wait for multipart assembly, persist incoming SMS, broadcast, and free slot."""
        client = get_modem_client()
        async with self._incoming_lock:
            try:
                props = None
                step_sleep = 0.25
                max_attempts = max(1, int(config.MODEM_MULTIPART_TIMEOUT / step_sleep))

                for _ in range(max_attempts):
                    props = await client.get_sms_properties(sms_path)
                    if not props:
                        await asyncio.sleep(step_sleep)
                        continue

                    if props.get("pdu_type") != 1:
                        logger.debug(
                            "Ignoring SMS %s with non-deliver PduType=%s",
                            sms_path,
                            props.get("pdu_type"),
                        )
                        return

                    if props.get("state_code", 0) == 3:
                        break
                    await asyncio.sleep(step_sleep)

                if not props or props.get("pdu_type") != 1 or props.get("state_code", 0) != 3:
                    logger.debug(
                        "Ignoring SMS %s: incomplete or non-deliver PDU", sms_path
                    )
                    return

                sender = props.get("number")
                text = props.get("text", "")
                timestamp = props.get("timestamp")
                storage = props.get("storage")
                smsc = props.get("smsc")

                msg_id, is_new = save_message(
                    direction="incoming",
                    sender=sender,
                    recipient=None,
                    text=text,
                    status="received",
                    read=0,
                    modem_sms_id=sms_path,
                    storage=storage,
                    smsc=smsc,
                    timestamp=timestamp,
                )

                if is_new:
                    logger.info("New incoming SMS saved (id=%d, sender=%s)", msg_id, sender)
                    msg_record = get_message_by_id(msg_id)
                    await ws_manager.broadcast("sms_received", msg_record)
                else:
                    logger.info(
                        "Duplicate incoming SMS skipped for %s (id=%d)", sms_path, msg_id
                    )

                if config.MODEM_AUTO_CLEAR_SIM:
                    del_ok, del_err = await client.delete_modem_sms(sms_path)
                    if del_ok:
                        logger.info("Auto-freed modem SMS slot %s", sms_path)
                    else:
                        logger.warning(
                            "Could not auto-free modem SMS slot %s: %s",
                            sms_path,
                            del_err,
                        )
            except Exception as exc:
                logger.error("Error handling incoming SMS %s: %s", sms_path, exc)

    async def _poll_status_changes(self) -> None:
        """Poll modem, signal, and SIM status and broadcast changes if any."""
        client = get_modem_client()
        try:
            await self.sync_existing_messages(is_boot=False)

            modem_info = await client.get_modem_info()
            current_state = modem_info.get("state")
            current_signal = modem_info.get("signal_quality")

            if current_state != self._last_state:
                self._last_state = current_state
                logger.info("Modem state changed to: %s", current_state)
                await ws_manager.broadcast("modem_status_changed", modem_info)

            if current_signal != self._last_signal:
                self._last_signal = current_signal
                logger.info("Signal quality changed to: %s%%", current_signal)
                await ws_manager.broadcast(
                    "signal_changed",
                    {
                        "signal_percent": current_signal or 0,
                        "state": current_state or "unavailable",
                        "operator": modem_info.get("operator_name", "N/A"),
                    },
                )

            sim_info = await client.get_sim_info()
            current_sim_status = sim_info.get("status")
            if current_sim_status != self._last_sim_status:
                self._last_sim_status = current_sim_status
                logger.info("SIM status changed to: %s", current_sim_status)
                await ws_manager.broadcast("sim_status_changed", sim_info)
        except Exception as exc:
            logger.debug("Status polling check exception: %s", exc)

    async def _run_loop(self) -> None:
        """Continuous background monitoring loop."""
        await self._ensure_signals()

        while self._running:
            try:
                await self._ensure_signals()
                await self._poll_status_changes()
            except Exception as exc:
                logger.error("Error in watcher loop: %s", exc)

            try:
                await asyncio.sleep(config.MODEM_POLL_INTERVAL)
            except asyncio.CancelledError:
                break


modem_watcher = ModemWatcher()
