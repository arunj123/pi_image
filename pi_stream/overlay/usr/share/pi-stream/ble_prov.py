#!/usr/bin/env python3
"""BlueZ D-Bus BLE GATT Wi-Fi Provisioning daemon for Pi 4 Streaming Browser.

Coexists cleanly with Bluetooth keyboards, mice, and audio through BlueZ D-Bus
(never claims raw HCI). Protocol matches web/app.js:
  Service UUID : 4fafc201-1fb5-459e-8fcc-c5c9c331914b
  WiFi Char    : beb5483e-36e1-4688-b7f5-ea07361b26a8  (Read / Write / WriteWithoutResponse)
  Loc/Cfg Char : 0000ff02-0000-1000-8000-00805f9b34fb  (Read / Write)
"""

from __future__ import annotations

import json
import os
import pathlib
import signal
import subprocess
import sys
import time

SERVICE_UUID = "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
WIFI_CHAR_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
LOC_CHAR_UUID = "0000ff02-0000-1000-8000-00805f9b34fb"
LOCAL_NAME = "PiStream-Setup"

STATE_DIR = pathlib.Path("/var/lib/pi-stream")
RUN_DIR = pathlib.Path("/run/pi-stream")
BLE_MODE_FILE = STATE_DIR / "ble_prov"
BLE_STATE_FILE = RUN_DIR / "ble_prov_state"
LOC_FILE = STATE_DIR / "ble_location.json"


class BleProvParser:
    """Stateful chunk-reassembling parser for BLE Wi-Fi & config writes."""

    def __init__(self, initial_ssid: str = "", initial_loc: str = "{}") -> None:
        self.ssid = initial_ssid
        self.password = ""
        self.loc_json = initial_loc
        self._wifi_mode: str | None = None
        self._transaction_active = False
        self._loc_buf = ""

    def feed_wifi_chunk(self, raw_bytes: bytes | bytearray) -> str | None:
        """Process a chunk written to WIFI_CHAR_UUID.

        Returns 'SAVE', 'EXIT', or None if buffering / updating field.
        """
        payload = bytes(raw_bytes).decode("utf-8", errors="replace")
        if not payload:
            return None

        if payload == "SAVE":
            self._wifi_mode = None
            self._transaction_active = False
            return "SAVE"

        if payload == "EXIT":
            self._wifi_mode = None
            self._transaction_active = False
            return "EXIT"

        if payload.startswith("S:"):
            if not self._transaction_active:
                self.password = ""
                self._transaction_active = True
            self.ssid = payload[2:]
            self._wifi_mode = "ssid"
            return None

        if payload.startswith("P:"):
            self._transaction_active = True
            self.password = payload[2:]
            self._wifi_mode = "pass"
            return None

        if self._wifi_mode == "ssid":
            self.ssid += payload
        elif self._wifi_mode == "pass":
            self.password += payload
        return None

    def feed_loc_chunk(self, raw_bytes: bytes | bytearray) -> bool:
        """Process a chunk written to LOC_CHAR_UUID. Returns True when JSON complete."""
        payload = bytes(raw_bytes).decode("utf-8", errors="replace")
        if not payload:
            return False

        if payload.startswith("{") and not self._loc_buf:
            self._loc_buf = payload
        elif self._loc_buf:
            self._loc_buf += payload
        else:
            return False

        if len(self._loc_buf) > 4096:
            self._loc_buf = ""
            return False

        if self._loc_buf.rstrip().endswith("}"):
            try:
                parsed = json.loads(self._loc_buf)
                self.loc_json = json.dumps(parsed, separators=(",", ":"))
                self._loc_buf = ""
                return True
            except json.JSONDecodeError:
                return False
        return False


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=False, text=True, capture_output=True)


def get_network_summary() -> tuple[str, str]:
    """Return (active_wifi_ssid, first_ipv4_address)."""
    ssid = ""
    ip_addr = ""
    res = _run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])
    if res.returncode == 0:
        for line in res.stdout.splitlines():
            if line.startswith("yes:"):
                ssid = line.split(":", 1)[1].strip()
                break
    ip_res = _run(["ip", "-4", "-o", "addr", "show", "scope", "global"])
    if ip_res.returncode == 0:
        for line in ip_res.stdout.splitlines():
            parts = line.split()
            for part in parts:
                if "/" in part and part[0].isdigit():
                    ip_addr = part.split("/", 1)[0]
                    break
            if ip_addr:
                break
    return ssid, ip_addr


def has_default_route() -> bool:
    res = _run(["ip", "-4", "route", "show", "default"])
    return res.returncode == 0 and bool(res.stdout.strip())


def apply_wifi_credentials(ssid: str, password: str) -> bool:
    if not ssid:
        return False
    con_name = "pi-stream-ble"
    _run(["nmcli", "connection", "delete", con_name])
    cmd = [
        "nmcli",
        "connection",
        "add",
        "type",
        "wifi",
        "con-name",
        con_name,
        "ifname",
        "wlan0",
        "ssid",
        ssid,
        "connection.autoconnect",
        "yes",
        "connection.autoconnect-priority",
        "20",
    ]
    if password:
        cmd += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password]

    res = _run(cmd)
    if res.returncode != 0:
        return False
    up = _run(["nmcli", "--wait", "20", "connection", "up", con_name])
    return up.returncode == 0


def read_ble_mode() -> str:
    if BLE_MODE_FILE.is_file():
        val = BLE_MODE_FILE.read_text(encoding="utf-8").strip().lower()
        if val in ("auto", "always", "off"):
            return val
    return "auto"


def write_ble_state(state: str) -> None:
    try:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        BLE_STATE_FILE.write_text(state + "\n", encoding="utf-8")
    except OSError:
        pass


def run_daemon() -> int:
    import dbus
    import dbus.exceptions
    import dbus.mainloop.glib
    import dbus.service
    from gi.repository import GLib

    BLUEZ_SERVICE = "org.bluez"
    DBUS_OM_IFACE = "org.freedesktop.DBus.ObjectManager"
    DBUS_PROP_IFACE = "org.freedesktop.DBus.Properties"
    GATT_MANAGER_IFACE = "org.bluez.GattManager1"
    LE_ADV_MANAGER_IFACE = "org.bluez.LEAdvertisingManager1"
    GATT_SERVICE_IFACE = "org.bluez.GattService1"
    GATT_CHRC_IFACE = "org.bluez.GattCharacteristic1"
    LE_ADV_IFACE = "org.bluez.LEAdvertisement1"

    class InvalidArgsException(dbus.exceptions.DBusException):
        _dbus_error_name = "org.freedesktop.DBus.Error.InvalidArgs"

    class Advertisement(dbus.service.Object):
        def __init__(self, bus, index: int) -> None:
            self.path = f"/org/pistream/adv{index}"
            super().__init__(bus, self.path)

        def get_properties(self) -> dict:
            return {
                LE_ADV_IFACE: {
                    "Type": "peripheral",
                    "ServiceUUIDs": dbus.Array([SERVICE_UUID], signature="s"),
                    "LocalName": dbus.String(LOCAL_NAME),
                }
            }

        @dbus.service.method(DBUS_PROP_IFACE, in_signature="s", out_signature="a{sv}")
        def GetAll(self, interface):
            if interface != LE_ADV_IFACE:
                raise InvalidArgsException()
            return self.get_properties()[LE_ADV_IFACE]

        @dbus.service.method(LE_ADV_IFACE, in_signature="", out_signature="")
        def Release(self):
            pass

    class WifiCharacteristic(dbus.service.Object):
        def __init__(self, bus, path: str, service_path: str, parser: BleProvParser, on_save, on_exit) -> None:
            self.path = path
            self.service_path = service_path
            self.parser = parser
            self.on_save = on_save
            self.on_exit = on_exit
            super().__init__(bus, self.path)

        def get_properties(self) -> dict:
            return {
                GATT_CHRC_IFACE: {
                    "Service": dbus.ObjectPath(self.service_path),
                    "UUID": dbus.String(WIFI_CHAR_UUID),
                    "Flags": dbus.Array(["read", "write", "write-without-response"], signature="s"),
                }
            }

        @dbus.service.method(DBUS_PROP_IFACE, in_signature="s", out_signature="a{sv}")
        def GetAll(self, interface):
            if interface != GATT_CHRC_IFACE:
                raise InvalidArgsException()
            return self.get_properties()[GATT_CHRC_IFACE]

        @dbus.service.method(GATT_CHRC_IFACE, in_signature="a{sv}", out_signature="ay")
        def ReadValue(self, options):
            ssid, _ = get_network_summary()
            val = ssid or self.parser.ssid or ""
            return dbus.Array(val.encode("utf-8"), signature="y")

        @dbus.service.method(GATT_CHRC_IFACE, in_signature="aya{sv}", out_signature="")
        def WriteValue(self, value, options):
            action = self.parser.feed_wifi_chunk(bytes(value))
            if action == "SAVE":
                GLib.idle_add(self.on_save)
            elif action == "EXIT":
                GLib.idle_add(self.on_exit)

    class LocCharacteristic(dbus.service.Object):
        def __init__(self, bus, path: str, service_path: str, parser: BleProvParser) -> None:
            self.path = path
            self.service_path = service_path
            self.parser = parser
            super().__init__(bus, self.path)

        def get_properties(self) -> dict:
            return {
                GATT_CHRC_IFACE: {
                    "Service": dbus.ObjectPath(self.service_path),
                    "UUID": dbus.String(LOC_CHAR_UUID),
                    "Flags": dbus.Array(["read", "write"], signature="s"),
                }
            }

        @dbus.service.method(DBUS_PROP_IFACE, in_signature="s", out_signature="a{sv}")
        def GetAll(self, interface):
            if interface != GATT_CHRC_IFACE:
                raise InvalidArgsException()
            return self.get_properties()[GATT_CHRC_IFACE]

        @dbus.service.method(GATT_CHRC_IFACE, in_signature="a{sv}", out_signature="ay")
        def ReadValue(self, options):
            ssid, ip_addr = get_network_summary()
            try:
                data = json.loads(self.parser.loc_json) if self.parser.loc_json else {}
            except json.JSONDecodeError:
                data = {}
            data.setdefault("name", os.uname().nodename)
            if ssid:
                data["wifi"] = ssid
            if ip_addr:
                data["ip"] = ip_addr
            out = json.dumps(data, separators=(",", ":")).encode("utf-8")[:500]
            return dbus.Array(out, signature="y")

        @dbus.service.method(GATT_CHRC_IFACE, in_signature="aya{sv}", out_signature="")
        def WriteValue(self, value, options):
            self.parser.feed_loc_chunk(bytes(value))

    class ProvisioningService(dbus.service.Object):
        def __init__(self, bus, parser: BleProvParser, on_save, on_exit) -> None:
            self.path = "/org/pistream/service0"
            super().__init__(bus, self.path)
            self.wifi_char = WifiCharacteristic(
                bus, f"{self.path}/char0", self.path, parser, on_save, on_exit
            )
            self.loc_char = LocCharacteristic(bus, f"{self.path}/char1", self.path, parser)

        def get_properties(self) -> dict:
            return {
                GATT_SERVICE_IFACE: {
                    "UUID": dbus.String(SERVICE_UUID),
                    "Primary": dbus.Boolean(True),
                    "Characteristics": dbus.Array(
                        [dbus.ObjectPath(self.wifi_char.path), dbus.ObjectPath(self.loc_char.path)],
                        signature="o",
                    ),
                }
            }

    class GattApplication(dbus.service.Object):
        def __init__(self, bus, parser: BleProvParser, on_save, on_exit) -> None:
            self.path = "/org/pistream/app"
            super().__init__(bus, self.path)
            self.service = ProvisioningService(bus, parser, on_save, on_exit)

        @dbus.service.method(DBUS_OM_IFACE, out_signature="a{oa{sa{sv}}}")
        def GetManagedObjects(self):
            return {
                dbus.ObjectPath(self.service.path): self.service.get_properties(),
                dbus.ObjectPath(self.service.wifi_char.path): self.service.wifi_char.get_properties(),
                dbus.ObjectPath(self.service.loc_char.path): self.service.loc_char.get_properties(),
            }

    mode = read_ble_mode()
    if mode == "off":
        write_ble_state("off")
        return 0

    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SystemBus()
    mainloop = GLib.MainLoop()

    init_ssid, _ = get_network_summary()
    init_loc = "{}"
    if LOC_FILE.is_file():
        init_loc = LOC_FILE.read_text(encoding="utf-8", errors="replace").strip() or "{}"
    parser = BleProvParser(initial_ssid=init_ssid, initial_loc=init_loc)

    adapter_path = None
    for _ in range(30):
        try:
            om = dbus.Interface(bus.get_object(BLUEZ_SERVICE, "/"), DBUS_OM_IFACE)
            objects = om.GetManagedObjects()
            for obj_path, ifaces in objects.items():
                if GATT_MANAGER_IFACE in ifaces and LE_ADV_MANAGER_IFACE in ifaces:
                    adapter_path = str(obj_path)
                    break
            if adapter_path:
                break
        except dbus.exceptions.DBusException:
            pass
        time.sleep(1)

    if not adapter_path:
        print("ble_prov: BlueZ GATT/LEAdvertising adapter not found", file=sys.stderr)
        write_ble_state("unavailable")
        return 1

    adapter_obj = bus.get_object(BLUEZ_SERVICE, adapter_path)
    gatt_mgr = dbus.Interface(adapter_obj, GATT_MANAGER_IFACE)
    adv_mgr = dbus.Interface(adapter_obj, LE_ADV_MANAGER_IFACE)
    adapter_props = dbus.Interface(adapter_obj, DBUS_PROP_IFACE)

    try:
        adapter_props.Set("org.bluez.Adapter1", "Powered", dbus.Boolean(True))
    except dbus.exceptions.DBusException:
        pass

    adv = Advertisement(bus, 0)
    state = {
        "advertising": False,
        "window_until": time.monotonic() + 600.0,
        "forced_off": False,
    }

    def start_adv() -> None:
        if state["advertising"]:
            return
        try:
            adv_mgr.RegisterAdvertisement(dbus.ObjectPath(adv.path), {})
            state["advertising"] = True
            write_ble_state("advertising")
            print("ble_prov: advertising started", flush=True)
        except dbus.exceptions.DBusException as exc:
            print(f"ble_prov: failed to register advertisement: {exc}", file=sys.stderr)

    def stop_adv() -> None:
        if not state["advertising"]:
            write_ble_state("idle")
            return
        try:
            adv_mgr.UnregisterAdvertisement(dbus.ObjectPath(adv.path))
        except dbus.exceptions.DBusException:
            pass
        state["advertising"] = False
        write_ble_state("idle")
        print("ble_prov: advertising stopped", flush=True)

    def handle_save() -> bool:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        if parser.loc_json and parser.loc_json != "{}":
            LOC_FILE.write_text(parser.loc_json + "\n", encoding="utf-8")
        if parser.ssid:
            apply_wifi_credentials(parser.ssid, parser.password)
        state["forced_off"] = False
        state["window_until"] = time.monotonic() + 30.0
        return False

    def handle_exit() -> bool:
        state["forced_off"] = True
        stop_adv()
        return False

    app = GattApplication(bus, parser, handle_save, handle_exit)
    gatt_mgr.RegisterApplication(dbus.ObjectPath(app.path), {})

    def evaluate_adv() -> bool:
        cur_mode = read_ble_mode()
        if cur_mode == "off":
            stop_adv()
            write_ble_state("off")
            return True
        if cur_mode == "always":
            if not state["forced_off"]:
                start_adv()
            return True

        # auto mode: advertise while offline, or during boot/manual 10-minute window
        now = time.monotonic()
        if not state["forced_off"] and (not has_default_route() or now < state["window_until"]):
            start_adv()
        else:
            stop_adv()
        return True

    def on_sigusr1(_signum, _frame):
        state["forced_off"] = False
        state["window_until"] = time.monotonic() + 600.0
        GLib.idle_add(evaluate_adv)

    def on_sigusr2(_signum, _frame):
        state["forced_off"] = True
        GLib.idle_add(stop_adv)

    def on_sigterm(_signum, _frame):
        GLib.idle_add(mainloop.quit)

    signal.signal(signal.SIGUSR1, on_sigusr1)
    signal.signal(signal.SIGUSR2, on_sigusr2)
    signal.signal(signal.SIGTERM, on_sigterm)
    signal.signal(signal.SIGINT, on_sigterm)

    evaluate_adv()
    GLib.timeout_add_seconds(15, evaluate_adv)

    try:
        mainloop.run()
    finally:
        stop_adv()
        try:
            gatt_mgr.UnregisterApplication(dbus.ObjectPath(app.path))
        except dbus.exceptions.DBusException:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(run_daemon())
