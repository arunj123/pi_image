#!/usr/bin/env python3
"""BlueZ D-Bus Pairing Agent exposing live PIN/Passkey prompts for Bluetooth keyboards/mice."""

from __future__ import annotations

import secrets
import threading
import time


class PairingState:
    """Thread-safe container tracking the latest Bluetooth pairing interaction."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._prompt: dict | None = None
        self._status: dict = {"state": "idle", "mac": "", "message": ""}

    def set_status(self, state: str, mac: str = "", message: str = "") -> None:
        with self._lock:
            self._status = {
                "state": state,
                "mac": mac,
                "message": message,
                "ts": time.time(),
            }
            if state in ("paired", "error", "idle"):
                if state != "error":
                    self._prompt = None

    def set_prompt(self, kind: str, mac: str, code: str = "", entered: int = 0) -> None:
        with self._lock:
            self._prompt = {
                "type": kind,
                "mac": mac,
                "code": code,
                "entered": entered,
                "ts": time.time(),
            }

    def clear_prompt(self) -> None:
        with self._lock:
            self._prompt = None

    def snapshot(self) -> dict:
        with self._lock:
            now = time.time()
            prompt = self._prompt
            if prompt and (now - prompt.get("ts", 0)) > 90:
                prompt = None
                self._prompt = None
            return {
                "prompt": dict(prompt) if prompt else None,
                "pairing": dict(self._status),
            }


def _mac_from_device_path(device_path: str) -> str:
    # /org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF -> AA:BB:CC:DD:EE:FF
    tail = device_path.rsplit("/", 1)[-1]
    if tail.startswith("dev_"):
        return tail[4:].replace("_", ":").upper()
    return tail


def start_agent_thread(pairing_state: PairingState) -> threading.Thread:
    """Start BlueZ D-Bus Agent1 in a background daemon thread."""

    def _worker() -> None:
        try:
            import dbus
            import dbus.exceptions
            import dbus.mainloop.glib
            import dbus.service
            from gi.repository import GLib
        except ImportError:
            return

        AGENT_IFACE = "org.bluez.Agent1"
        AGENT_PATH = "/org/pistream/agent"

        class Agent(dbus.service.Object):
            @dbus.service.method(AGENT_IFACE, in_signature="", out_signature="")
            def Release(self):
                pairing_state.clear_prompt()

            @dbus.service.method(AGENT_IFACE, in_signature="os", out_signature="")
            def AuthorizeService(self, device, uuid):
                return

            @dbus.service.method(AGENT_IFACE, in_signature="o", out_signature="s")
            def RequestPinCode(self, device):
                mac = _mac_from_device_path(str(device))
                pin = f"{secrets.randbelow(900000) + 100000:06d}"
                pairing_state.set_prompt("display_pin", mac, pin, 0)
                return pin

            @dbus.service.method(AGENT_IFACE, in_signature="o", out_signature="u")
            def RequestPasskey(self, device):
                mac = _mac_from_device_path(str(device))
                passkey = secrets.randbelow(900000) + 100000
                pairing_state.set_prompt("display_passkey", mac, f"{passkey:06d}", 0)
                return dbus.UInt32(passkey)

            @dbus.service.method(AGENT_IFACE, in_signature="ouq", out_signature="")
            def DisplayPasskey(self, device, passkey, entered):
                mac = _mac_from_device_path(str(device))
                pairing_state.set_prompt(
                    "display_passkey", mac, f"{int(passkey):06d}", int(entered)
                )

            @dbus.service.method(AGENT_IFACE, in_signature="os", out_signature="")
            def DisplayPinCode(self, device, pincode):
                mac = _mac_from_device_path(str(device))
                pairing_state.set_prompt("display_pin", mac, str(pincode), 0)

            @dbus.service.method(AGENT_IFACE, in_signature="ou", out_signature="")
            def RequestConfirmation(self, device, passkey):
                mac = _mac_from_device_path(str(device))
                pairing_state.set_prompt("confirm_passkey", mac, f"{int(passkey):06d}", 0)
                return

            @dbus.service.method(AGENT_IFACE, in_signature="o", out_signature="")
            def RequestAuthorization(self, device):
                return

            @dbus.service.method(AGENT_IFACE, in_signature="", out_signature="")
            def Cancel(self):
                pairing_state.clear_prompt()

        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        bus = dbus.SystemBus()
        agent = Agent(bus, AGENT_PATH)
        mainloop = GLib.MainLoop()

        while True:
            try:
                mgr = dbus.Interface(
                    bus.get_object("org.bluez", "/org/bluez"),
                    "org.bluez.AgentManager1",
                )
                try:
                    mgr.UnregisterAgent(AGENT_PATH)
                except dbus.exceptions.DBusException:
                    pass
                mgr.RegisterAgent(AGENT_PATH, "KeyboardDisplay")
                mgr.RequestDefaultAgent(AGENT_PATH)
                break
            except dbus.exceptions.DBusException:
                time.sleep(2)

        _ = agent
        mainloop.run()

    t = threading.Thread(target=_worker, name="bluez-agent", daemon=True)
    t.start()
    return t
