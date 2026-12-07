#!/usr/bin/env python3
"""Local HTTP Control Server & TV Launcher API for Pi 4 Streaming Browser."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
import pathlib
import pwd
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, "/usr/share/pi-stream")
import bt_agent  # noqa: E402
import config_util  # noqa: E402
import vpn_manager  # noqa: E402

STATIC_DIR = pathlib.Path("/usr/share/pi-stream/static").resolve()
STATE_DIR = pathlib.Path("/var/lib/pi-stream")
RUN_DIR = pathlib.Path("/run/pi-stream")
BROWSER_FILE = STATE_DIR / "browser"
DISPLAY_MODE_FILE = STATE_DIR / "display_mode"
AUDIO_OUTPUT_FILE = STATE_DIR / "audio_output"
BLE_PROV_FILE = STATE_DIR / "ble_prov"
BLE_STATE_FILE = RUN_DIR / "ble_prov_state"
PAUSE_SENTINEL = RUN_DIR / "pause-browser"
MEDIA_USER = "media"
PORT = int(os.environ.get("PI_STREAM_PORT", "8080"))

PAIRING_STATE = bt_agent.PairingState()
SCAN_LOCK = threading.Lock()
SCAN_ACTIVE = False
UPDATE_LOCK = threading.Lock()
UPDATE_STATE: dict = {"state": "idle", "log": "", "updated_at": 0.0}


def run_cmd(cmd: list[str], timeout: int = 20) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=timeout)


def _media_uid() -> int:
    try:
        return pwd.getpwnam(MEDIA_USER).pw_uid
    except KeyError:
        return 1000


def run_as_media(cmd: list[str], timeout: int = 10) -> subprocess.CompletedProcess:
    uid = _media_uid()
    runtime_dir = f"/run/user/{uid}"
    wayland_disp = "wayland-0"
    run_path = pathlib.Path(runtime_dir)
    if run_path.is_dir():
        for sock in sorted(run_path.glob("wayland-*")):
            if not sock.name.endswith(".lock"):
                wayland_disp = sock.name
                break
    env_cmd = [
        "runuser",
        "-u",
        MEDIA_USER,
        "--",
        "env",
        f"XDG_RUNTIME_DIR={runtime_dir}",
        f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime_dir}/bus",
        f"WAYLAND_DISPLAY={wayland_disp}",
    ] + cmd
    return run_cmd(env_cmd, timeout=timeout)


def installed_browsers() -> list[str]:
    found = []
    if shutil.which("chromium"):
        found.append("chromium")
    if shutil.which("google-chrome-stable") or shutil.which("google-chrome"):
        found.append("chrome")
    return found


def active_browser() -> str:
    avail = installed_browsers()
    if BROWSER_FILE.is_file():
        val = BROWSER_FILE.read_text(encoding="utf-8").strip().lower()
        if val in avail:
            return val
    return avail[0] if avail else "chromium"


def _unescape_nmcli_field(raw: str) -> str:
    return raw.replace("\\:", ":").replace("\\\\", "\\")


def _split_nmcli_terse(line: str) -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    escaped = False
    for ch in line:
        if escaped:
            cur.append("\\" + ch if ch in (":", "\\") else ch)
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == ":":
            parts.append(_unescape_nmcli_field("".join(cur)))
            cur = []
        else:
            cur.append(ch)
    parts.append(_unescape_nmcli_field("".join(cur)))
    return parts


def get_wifi_status() -> dict:
    ssid = ""
    signal = 0
    res = run_cmd(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi"])
    if res.returncode == 0:
        for line in res.stdout.splitlines():
            cols = _split_nmcli_terse(line)
            if len(cols) >= 3 and cols[0] == "yes":
                ssid = cols[1]
                try:
                    signal = int(cols[2])
                except ValueError:
                    signal = 0
                break
    ips = {}
    ip_res = run_cmd(["ip", "-4", "-o", "addr", "show", "scope", "global"])
    if ip_res.returncode == 0:
        for line in ip_res.stdout.splitlines():
            tokens = line.split()
            if len(tokens) >= 4:
                iface = tokens[1]
                for tok in tokens:
                    if "/" in tok and tok[0].isdigit():
                        ips[iface] = tok.split("/", 1)[0]
                        break
    wg_ifaces = set(vpn_manager.active_wireguard_profiles())
    lan_ip = ""
    for candidate in ("wlan0", "eth0"):
        if candidate in ips and candidate not in wg_ifaces:
            lan_ip = ips[candidate]
            break
    if not lan_ip:
        for iface, addr in ips.items():
            if iface not in wg_ifaces:
                lan_ip = addr
                break
    return {"ssid": ssid, "signal": signal, "ips": ips, "lan_ip": lan_ip}


def get_memory_stats() -> dict:
    info: dict[str, int] = {}
    try:
        for line in pathlib.Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                num = v.strip().split()[0]
                if num.isdigit():
                    info[k] = int(num)  # KiB
    except OSError:
        return {}
    total_mb = round(info.get("MemTotal", 0) / 1024)
    avail_mb = round(info.get("MemAvailable", 0) / 1024)
    used_mb = max(0, total_mb - avail_mb)
    swap_total_mb = round(info.get("SwapTotal", 0) / 1024)
    swap_free_mb = round(info.get("SwapFree", 0) / 1024)
    swap_used_mb = max(0, swap_total_mb - swap_free_mb)
    return {
        "ram_total_mb": total_mb,
        "ram_used_mb": used_mb,
        "ram_avail_mb": avail_mb,
        "zram_total_mb": swap_total_mb,
        "zram_used_mb": swap_used_mb,
    }


def get_cpu_temp_c() -> float | None:
    try:
        raw = pathlib.Path("/sys/class/thermal/thermal_zone0/temp").read_text(encoding="utf-8").strip()
        return round(int(raw) / 1000.0, 1)
    except (OSError, ValueError):
        return None


def get_throttled_info() -> dict:
    if shutil.which("vcgencmd"):
        res = run_cmd(["vcgencmd", "get_throttled"], timeout=3)
        if res.returncode == 0 and res.stdout.strip():
            try:
                return config_util.decode_throttled(res.stdout.strip())
            except ValueError:
                pass
    return {"raw": "unknown", "ok": True, "active": [], "history": []}


def get_uptime_str() -> str:
    res = run_cmd(["uptime", "-p"], timeout=3)
    if res.returncode == 0:
        return res.stdout.strip()
    return ""


def get_status_payload() -> dict:
    disk = shutil.disk_usage("/")
    ble_state = "unknown"
    if BLE_STATE_FILE.is_file():
        ble_state = BLE_STATE_FILE.read_text(encoding="utf-8").strip()
    ble_mode = "auto"
    if BLE_PROV_FILE.is_file():
        ble_mode = BLE_PROV_FILE.read_text(encoding="utf-8").strip()
    disp_mode = "1920x1080@60"
    if DISPLAY_MODE_FILE.is_file():
        disp_mode = DISPLAY_MODE_FILE.read_text(encoding="utf-8").strip()

    with UPDATE_LOCK:
        update_snapshot = dict(UPDATE_STATE)

    try:
        audio_info = get_audio_sinks()
        sinks = audio_info.get("sinks", [])
        audio_summary = {
            "preferred": audio_info.get("preferred", "auto"),
            "active_category": audio_info.get("active_category", "none"),
            "active_name": audio_info.get("active_name", ""),
            "has_hdmi": any(s.get("category") == "hdmi" for s in sinks),
            "has_bluetooth": any(s.get("category") == "bluetooth" for s in sinks),
            "has_jack": any(s.get("category") == "jack" for s in sinks),
            "bt_audio_paired": audio_info.get("bt_audio_paired", []),
        }
    except Exception:
        audio_summary = {
            "preferred": get_audio_output_pref(),
            "active_category": "none",
            "active_name": "",
            "has_hdmi": False,
            "has_bluetooth": False,
            "has_jack": False,
            "bt_audio_paired": [],
        }

    return {
        "hostname": os.uname().nodename,
        "uptime": get_uptime_str(),
        "timezone": vpn_manager.current_timezone(),
        "browser": active_browser(),
        "installed_browsers": installed_browsers(),
        "display_mode": disp_mode,
        "wifi": get_wifi_status(),
        "vpn": vpn_manager.get_vpn_status(),
        "audio": audio_summary,
        "ble": {"state": ble_state, "mode": ble_mode},
        "cpu_temp_c": get_cpu_temp_c(),
        "throttled": get_throttled_info(),
        "memory": get_memory_stats(),
        "disk": {
            "total_gb": round(disk.total / (1024**3), 1),
            "used_gb": round(disk.used / (1024**3), 1),
            "free_gb": round(disk.free / (1024**3), 1),
        },
        "update": update_snapshot,
    }


def list_wifi_networks(rescan: bool = True) -> dict:
    if rescan:
        run_cmd(["nmcli", "dev", "wifi", "rescan"], timeout=10)
    res = run_cmd(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list"], timeout=10)
    by_ssid: dict[str, dict] = {}
    if res.returncode == 0:
        for line in res.stdout.splitlines():
            cols = _split_nmcli_terse(line)
            if len(cols) < 4:
                continue
            in_use = cols[0] == "*"
            ssid = cols[1].strip()
            if not ssid:
                continue
            try:
                signal = int(cols[2])
            except ValueError:
                signal = 0
            security = cols[3].strip() or "Open"
            prev = by_ssid.get(ssid)
            if not prev or in_use or (not prev["in_use"] and signal > prev["signal"]):
                by_ssid[ssid] = {
                    "ssid": ssid,
                    "signal": signal,
                    "security": security,
                    "in_use": in_use,
                }
    networks = sorted(
        by_ssid.values(), key=lambda x: (not x["in_use"], -x["signal"], x["ssid"].lower())
    )

    saved = []
    con_res = run_cmd(["nmcli", "-t", "-f", "NAME,TYPE,DEVICE", "con", "show"], timeout=5)
    if con_res.returncode == 0:
        for line in con_res.stdout.splitlines():
            cols = _split_nmcli_terse(line)
            if len(cols) >= 3 and "wireless" in cols[1]:
                saved.append({"name": cols[0], "active": bool(cols[2])})

    return {"networks": networks, "saved": saved}


def list_bt_devices() -> dict:
    devices: list[dict] = []
    try:
        import dbus

        bus = dbus.SystemBus()
        om = dbus.Interface(bus.get_object("org.bluez", "/"), "org.freedesktop.DBus.ObjectManager")
        objects = om.GetManagedObjects()
        batteries: dict[str, int] = {}
        for path, ifaces in objects.items():
            if "org.bluez.Battery1" in ifaces:
                batteries[str(path)] = int(ifaces["org.bluez.Battery1"].get("Percentage", 0))

        for path, ifaces in objects.items():
            dev = ifaces.get("org.bluez.Device1")
            if not dev:
                continue
            mac = str(dev.get("Address", "")).upper()
            name = str(dev.get("Name", dev.get("Alias", mac)))
            paired = bool(dev.get("Paired", False))
            trusted = bool(dev.get("Trusted", False))
            connected = bool(dev.get("Connected", False))
            icon = str(dev.get("Icon", ""))
            uuids = [str(u) for u in dev.get("UUIDs", [])]
            rssi = int(dev["RSSI"]) if "RSSI" in dev else None
            # Only surface named devices or already paired/connected devices
            if not paired and not connected and name == mac:
                continue
            devices.append(
                {
                    "mac": mac,
                    "name": name,
                    "category": config_util.classify_bt_icon(icon, uuids),
                    "paired": paired,
                    "trusted": trusted,
                    "connected": connected,
                    "rssi": rssi,
                    "battery": batteries.get(str(path)),
                }
            )
    except Exception:
        pass

    devices.sort(key=lambda d: (not d["connected"], not d["paired"], d["name"].lower()))
    with SCAN_LOCK:
        scanning = SCAN_ACTIVE
    prompt_snap = PAIRING_STATE.snapshot()
    return {
        "devices": devices,
        "scanning": scanning,
        "prompt": prompt_snap["prompt"],
        "pairing": prompt_snap["pairing"],
    }


def start_bt_scan_async() -> bool:
    global SCAN_ACTIVE
    with SCAN_LOCK:
        if SCAN_ACTIVE:
            return False
        SCAN_ACTIVE = True

    def _scan() -> None:
        global SCAN_ACTIVE
        try:
            run_cmd(["bluetoothctl", "power", "on"], timeout=5)
            run_cmd(["bluetoothctl", "--timeout", "8", "scan", "on"], timeout=12)
        finally:
            with SCAN_LOCK:
                SCAN_ACTIVE = False

    threading.Thread(target=_scan, name="bt-scan", daemon=True).start()
    return True


def get_audio_output_pref() -> str:
    if AUDIO_OUTPUT_FILE.is_file():
        val = AUDIO_OUTPUT_FILE.read_text(encoding="utf-8", errors="replace").strip().lower()
        try:
            return config_util.validate_audio_output(val)
        except ValueError:
            pass
    return "auto"


def set_audio_output_pref(mode: str) -> str:
    norm = config_util.validate_audio_output(mode)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_OUTPUT_FILE.write_text(norm + "\n", encoding="utf-8")
    return norm


def _paired_bt_audio_devices() -> list[dict]:
    try:
        devs = list_bt_devices().get("devices", [])
    except Exception:
        return []
    return [d for d in devs if d.get("category") == "audio" and d.get("paired")]


def _route_new_bt_audio_if_needed(mac: str) -> None:
    pref = get_audio_output_pref()
    if pref not in ("auto", "bluetooth"):
        return
    devs = list_bt_devices().get("devices", [])
    match = next((d for d in devs if d.get("mac", "").upper() == mac.upper()), None)
    if not match or match.get("category") != "audio":
        return
    mac_slug = mac.replace(":", "_").lower()
    deadline = time.monotonic() + 3.5
    while time.monotonic() < deadline:
        info = get_audio_sinks()
        sinks = info.get("sinks", [])
        bt_sink = next(
            (s for s in sinks if mac_slug in s.get("node_name", "").lower()),
            None,
        ) or next((s for s in sinks if s.get("category") == "bluetooth"), None)
        if bt_sink:
            run_as_media(["wpctl", "set-default", str(bt_sink["id"])], timeout=5)
            return
        time.sleep(0.5)


def pair_bt_async(mac: str) -> None:
    def _pair() -> None:
        PAIRING_STATE.set_status("pairing", mac, f"Pairing with {mac}...")
        run_cmd(["bluetoothctl", "power", "on"], timeout=5)
        run_cmd(["bluetoothctl", "trust", mac], timeout=5)
        res = run_cmd(["bluetoothctl", "--timeout", "35", "pair", mac], timeout=40)
        out = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0 and "Already Exists" not in out:
            PAIRING_STATE.set_status("error", mac, out or "Pairing failed")
            return
        conn = run_cmd(["bluetoothctl", "--timeout", "15", "connect", mac], timeout=20)
        if conn.returncode == 0:
            _route_new_bt_audio_if_needed(mac)
            PAIRING_STATE.set_status("paired", mac, f"Paired & connected to {mac}")
        else:
            PAIRING_STATE.set_status(
                "paired", mac, f"Paired with {mac} (press a key/button on device to finish connect)"
            )

    threading.Thread(target=_pair, name=f"bt-pair-{mac}", daemon=True).start()


def _scan_wpctl_sink_lines(wpctl_output: str) -> list[tuple[bool, int, str, int, bool]]:
    entries: list[tuple[bool, int, str, int, bool]] = []
    in_audio = False
    in_sinks = False
    for raw in wpctl_output.splitlines():
        stripped = raw.strip()
        if stripped in ("Audio", "Video", "Settings"):
            in_audio = stripped == "Audio"
            in_sinks = False
            continue
        if not in_audio:
            continue
        if "Sinks:" in stripped:
            in_sinks = True
            continue
        if in_sinks:
            if not stripped or any(
                hdr in stripped for hdr in ("Sources:", "Filters:", "Streams:", "Endpoints:")
            ):
                in_sinks = False
                continue
            clean = raw.lstrip(" │├─└─")
            is_default = clean.startswith("*")
            clean = clean.lstrip("* ").strip()
            m = re.match(r"^(\d+)\.\s+(.+?)(?:\s+\[vol:\s*([0-9.]+)(?:\s+(MUTED))?\])?$", clean)
            if m:
                sink_id = int(m.group(1))
                name = m.group(2).strip()
                vol = round(float(m.group(3)) * 100) if m.group(3) else 100
                muted = bool(m.group(4))
                entries.append((is_default, sink_id, name, vol, muted))
    return entries


def parse_wpctl_sinks(wpctl_output: str, wpctl_names_output: str = "") -> list[dict]:
    """Parse Audio -> Sinks section from `wpctl status` and optional `wpctl status -n`."""
    node_names: dict[int, str] = {}
    if wpctl_names_output:
        for _, sink_id, node_name, _, _ in _scan_wpctl_sink_lines(wpctl_names_output):
            node_names[sink_id] = node_name

    sinks: list[dict] = []
    for is_default, sink_id, name, vol, muted in _scan_wpctl_sink_lines(wpctl_output):
        node_name = node_names.get(sink_id, "")
        kind, category = config_util.classify_audio_sink(name, node_name)
        sinks.append(
            {
                "id": sink_id,
                "name": name,
                "node_name": node_name,
                "kind": kind,
                "category": category,
                "default": is_default,
                "volume": vol,
                "muted": muted,
            }
        )
    return sinks


def get_audio_sinks() -> dict:
    res = run_as_media(["wpctl", "status"], timeout=5)
    names_res = run_as_media(["wpctl", "status", "-n"], timeout=5)
    sinks = (
        parse_wpctl_sinks(res.stdout, names_res.stdout if names_res.returncode == 0 else "")
        if res.returncode == 0
        else []
    )
    active_sink = next((s for s in sinks if s.get("default")), None)
    return {
        "sinks": sinks,
        "preferred": get_audio_output_pref(),
        "active_category": active_sink["category"] if active_sink else "none",
        "active_name": active_sink["name"] if active_sink else "",
        "bt_audio_paired": _paired_bt_audio_devices(),
    }


def _find_sink_for_mode(sinks: list[dict], mode: str) -> dict | None:
    if mode == "bluetooth":
        return next((s for s in sinks if s.get("category") == "bluetooth"), None)
    if mode == "hdmi0":
        return next((s for s in sinks if s.get("kind") == "hdmi0"), None) or next(
            (s for s in sinks if s.get("category") == "hdmi"), None
        )
    if mode == "hdmi1":
        return next((s for s in sinks if s.get("kind") == "hdmi1"), None) or next(
            (s for s in sinks if s.get("category") == "hdmi"), None
        )
    if mode == "hdmi":
        return next((s for s in sinks if s.get("kind") == "hdmi0"), None) or next(
            (s for s in sinks if s.get("category") == "hdmi"), None
        )
    if mode == "jack":
        return next((s for s in sinks if s.get("category") == "jack"), None)
    if mode == "auto":
        return (
            next((s for s in sinks if s.get("category") == "bluetooth"), None)
            or next((s for s in sinks if s.get("kind") == "hdmi0"), None)
            or next((s for s in sinks if s.get("category") == "hdmi"), None)
            or (sinks[0] if sinks else None)
        )
    return None


def select_audio_mode(mode: str, persist: bool = True) -> dict:
    norm = config_util.validate_audio_output(mode)
    if persist:
        set_audio_output_pref(norm)

    info = get_audio_sinks()
    sinks = info["sinks"]
    target = _find_sink_for_mode(sinks, norm)

    if target is None and norm == "bluetooth":
        paired = info.get("bt_audio_paired") or []
        if paired:
            run_cmd(["bluetoothctl", "power", "on"], timeout=5)
            dev = next((d for d in paired if not d.get("connected")), paired[0])
            run_cmd(["bluetoothctl", "--timeout", "15", "connect", dev["mac"]], timeout=18)
            deadline = time.monotonic() + 6.0
            while time.monotonic() < deadline:
                info = get_audio_sinks()
                target = _find_sink_for_mode(info["sinks"], "bluetooth")
                if target:
                    break
                time.sleep(0.75)

    if target is None:
        if norm == "bluetooth":
            raise ValueError(
                "No Bluetooth audio device connected. Pair your Bluetooth speaker or headphones in the Bluetooth tab first."
            )
        raise ValueError(f"Audio output '{norm}' is currently unavailable.")

    run_as_media(["wpctl", "set-default", str(target["id"])], timeout=5)
    return get_audio_sinks()


def get_display_modes() -> dict:
    saved = "1920x1080@60"
    if DISPLAY_MODE_FILE.is_file():
        saved = DISPLAY_MODE_FILE.read_text(encoding="utf-8").strip()
    output_name = "HDMI-A-1"
    modes: list[str] = []
    current = ""
    res = run_as_media(["wlr-randr"], timeout=5)
    if res.returncode == 0:
        in_modes = False
        seen = set()
        for line in res.stdout.splitlines():
            if not line.startswith(" "):
                output_name = line.split()[0]
                in_modes = False
                continue
            if line.strip() == "Modes:":
                in_modes = True
                continue
            if in_modes:
                m = re.match(r"^\s+(\d+x\d+)\s+px,\s+([0-9.]+)\s+Hz(.*)$", line)
                if m:
                    res_part = m.group(1)
                    hz = str(round(float(m.group(2))))
                    mode_str = f"{res_part}@{hz}"
                    if "(current)" in m.group(3):
                        current = mode_str
                    if mode_str not in seen:
                        seen.add(mode_str)
                        modes.append(mode_str)
                elif not line.startswith("    "):
                    in_modes = False
    if not modes:
        modes = ["1920x1080@60", "1280x720@60"]
    return {"output": output_name, "saved": saved, "current": current, "modes": modes}


def switch_browser(target: str) -> str:
    browser = config_util.validate_browser(target)
    if browser not in installed_browsers():
        raise ValueError(f"{browser} is not installed on this image")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    BROWSER_FILE.write_text(browser + "\n", encoding="utf-8")

    PAUSE_SENTINEL.touch()
    try:
        run_cmd(["pkill", "-u", MEDIA_USER, "-f", "chromium|google-chrome|chrome"], timeout=5)
        time.sleep(0.6)
    finally:
        PAUSE_SENTINEL.unlink(missing_ok=True)
    return browser


def start_apt_update_async() -> bool:
    with UPDATE_LOCK:
        if UPDATE_STATE["state"] == "running":
            return False
        UPDATE_STATE["state"] = "running"
        UPDATE_STATE["log"] = "Starting apt-get update...\n"
        UPDATE_STATE["updated_at"] = time.time()

    def _update() -> None:
        pkgs = ["libwidevinecdm0"]
        avail = installed_browsers()
        if "chromium" in avail:
            pkgs.append("chromium")
        if "chrome" in avail:
            pkgs.append("google-chrome-stable")

        env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
        logs: list[str] = []
        ok = True
        for cmd in (
            ["apt-get", "update"],
            ["apt-get", "install", "-y", "--only-upgrade"] + pkgs,
        ):
            logs.append("$ " + " ".join(cmd))
            res = subprocess.run(cmd, env=env, text=True, capture_output=True, timeout=300)
            logs.append(res.stdout[-4000:])
            if res.stderr:
                logs.append(res.stderr[-2000:])
            if res.returncode != 0:
                ok = False
                break
        with UPDATE_LOCK:
            UPDATE_STATE["state"] = "done" if ok else "error"
            UPDATE_STATE["log"] = "\n".join(logs)[-8000:]
            UPDATE_STATE["updated_at"] = time.time()

    threading.Thread(target=_update, name="apt-update", daemon=True).start()
    return True


class ControlHandler(BaseHTTPRequestHandler):
    server_version = "PiStreamControl/1.0"

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 65536:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            if path == "/api/health":
                self._send_json(HTTPStatus.OK, {"ok": True})
            elif path == "/api/status":
                self._send_json(HTTPStatus.OK, get_status_payload())
            elif path == "/api/wifi/scan":
                rescan = "rescan=0" not in self.path
                self._send_json(HTTPStatus.OK, list_wifi_networks(rescan=rescan))
            elif path == "/api/vpn/status":
                refresh = "refresh=1" in self.path
                self._send_json(HTTPStatus.OK, vpn_manager.get_vpn_status(refresh_geoip=refresh))
            elif path == "/api/bluetooth/devices":
                self._send_json(HTTPStatus.OK, list_bt_devices())
            elif path == "/api/bluetooth/pairing-prompt":
                self._send_json(HTTPStatus.OK, PAIRING_STATE.snapshot())
            elif path == "/api/audio/sinks":
                self._send_json(HTTPStatus.OK, get_audio_sinks())
            elif path == "/api/display/modes":
                self._send_json(HTTPStatus.OK, get_display_modes())
            else:
                self._serve_static(path)
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            data = self._read_json()
            if path == "/api/browser":
                selected = switch_browser(str(data.get("browser", "")))
                self._send_json(HTTPStatus.OK, {"ok": True, "browser": selected})
            elif path == "/api/wifi/connect":
                ssid = str(data.get("ssid", "")).strip()
                password = str(data.get("password", ""))
                if not ssid or len(ssid) > 64:
                    raise ValueError("Invalid SSID")
                con_name = f"wifi-{ssid[:32]}"
                run_cmd(["nmcli", "connection", "delete", con_name], timeout=5)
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
                ]
                if password:
                    cmd += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password]
                add_res = run_cmd(cmd, timeout=10)
                if add_res.returncode != 0:
                    raise RuntimeError(add_res.stderr or add_res.stdout or "Failed to add Wi-Fi profile")
                up_res = run_cmd(["nmcli", "--wait", "20", "connection", "up", con_name], timeout=25)
                if up_res.returncode != 0:
                    raise RuntimeError(up_res.stderr or up_res.stdout or "Failed to connect to Wi-Fi")
                self._send_json(HTTPStatus.OK, {"ok": True, "ssid": ssid})
            elif path == "/api/wifi/forget":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Missing connection name")
                res = run_cmd(["nmcli", "connection", "delete", name], timeout=10)
                self._send_json(HTTPStatus.OK, {"ok": res.returncode == 0})
            elif path == "/api/vpn/connect":
                profile = str(data.get("profile", "")).strip()
                if not profile:
                    raise ValueError("Missing VPN profile name")
                status = vpn_manager.connect(profile)
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
            elif path == "/api/vpn/disconnect":
                status = vpn_manager.disconnect()
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
            elif path == "/api/vpn/settings":
                if "sync_timezone" not in data:
                    raise ValueError("Missing sync_timezone flag")
                status = vpn_manager.set_sync_timezone(bool(data["sync_timezone"]))
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
            elif path == "/api/vpn/upload":
                filename = str(data.get("filename", "")).strip()
                content = str(data.get("content", ""))
                if not filename or not content:
                    raise ValueError("Missing WireGuard filename or content")
                status = vpn_manager.save_uploaded_profile(filename, content)
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
            elif path == "/api/vpn/delete":
                profile = str(data.get("profile", "")).strip()
                if not profile:
                    raise ValueError("Missing VPN profile name")
                status = vpn_manager.delete_uploaded_profile(profile)
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
            elif path == "/api/vpn/rescan":
                vpn_manager.sync_profiles_from_disk()
                status = vpn_manager.get_vpn_status()
                self._send_json(HTTPStatus.OK, {"ok": True, **status})
            elif path == "/api/bluetooth/scan":
                started = start_bt_scan_async()
                payload = list_bt_devices()
                payload["started"] = started
                self._send_json(HTTPStatus.OK, payload)
            elif path == "/api/bluetooth/pair":
                mac = config_util.validate_mac(str(data.get("mac", "")))
                pair_bt_async(mac)
                self._send_json(HTTPStatus.OK, {"ok": True, "mac": mac})
            elif path == "/api/bluetooth/connect":
                mac = config_util.validate_mac(str(data.get("mac", "")))
                run_cmd(["bluetoothctl", "trust", mac], timeout=5)
                res = run_cmd(["bluetoothctl", "--timeout", "15", "connect", mac], timeout=20)
                if res.returncode != 0:
                    raise RuntimeError(res.stderr or res.stdout or "Bluetooth connect failed")
                _route_new_bt_audio_if_needed(mac)
                self._send_json(HTTPStatus.OK, {"ok": True, "mac": mac})
            elif path == "/api/bluetooth/disconnect":
                mac = config_util.validate_mac(str(data.get("mac", "")))
                res = run_cmd(["bluetoothctl", "disconnect", mac], timeout=10)
                self._send_json(HTTPStatus.OK, {"ok": res.returncode == 0})
            elif path == "/api/bluetooth/remove":
                mac = config_util.validate_mac(str(data.get("mac", "")))
                res = run_cmd(["bluetoothctl", "remove", mac], timeout=10)
                self._send_json(HTTPStatus.OK, {"ok": res.returncode == 0})
            elif path == "/api/bluetooth/ble-prov":
                action = str(data.get("action", "")).strip().lower()
                if action == "start":
                    run_cmd(["systemctl", "kill", "-s", "SIGUSR1", "pi-stream-ble-prov.service"], timeout=5)
                elif action == "stop":
                    run_cmd(["systemctl", "kill", "-s", "SIGUSR2", "pi-stream-ble-prov.service"], timeout=5)
                else:
                    raise ValueError("action must be 'start' or 'stop'")
                self._send_json(HTTPStatus.OK, {"ok": True})
            elif path == "/api/audio/select":
                sink_id = int(data.get("id"))
                res = run_as_media(["wpctl", "set-default", str(sink_id)], timeout=5)
                updated = get_audio_sinks()
                if res.returncode == 0:
                    sel = next((s for s in updated["sinks"] if s["id"] == sink_id), None)
                    if sel and sel.get("kind") in config_util.VALID_AUDIO_OUTPUTS:
                        set_audio_output_pref(sel["kind"])
                        updated = get_audio_sinks()
                self._send_json(HTTPStatus.OK, {"ok": res.returncode == 0, **updated})
            elif path == "/api/audio/mode":
                mode = str(data.get("mode", "")).strip()
                info = select_audio_mode(mode, persist=True)
                self._send_json(HTTPStatus.OK, {"ok": True, **info})
            elif path == "/api/audio/volume":
                if "volume" in data:
                    vol = max(0, min(150, int(data["volume"])))
                    run_as_media(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{vol}%"], timeout=5)
                if "muted" in data:
                    mute_arg = "1" if bool(data["muted"]) else "0"
                    run_as_media(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", mute_arg], timeout=5)
                self._send_json(HTTPStatus.OK, {"ok": True})
            elif path == "/api/display/set":
                mode = config_util.validate_display_mode(str(data.get("mode", "")))
                STATE_DIR.mkdir(parents=True, exist_ok=True)
                DISPLAY_MODE_FILE.write_text(mode + "\n", encoding="utf-8")
                if mode != "auto":
                    modes_info = get_display_modes()
                    out = modes_info.get("output", "HDMI-A-1")
                    run_as_media(["wlr-randr", "--output", out, "--mode", mode], timeout=5)
                self._send_json(HTTPStatus.OK, {"ok": True, "mode": mode})
            elif path == "/api/system/update":
                started = start_apt_update_async()
                self._send_json(HTTPStatus.OK, {"ok": True, "started": started})
            elif path == "/api/system/action":
                action = str(data.get("action", "")).strip()
                if action == "restart_browser":
                    switch_browser(active_browser())
                    self._send_json(HTTPStatus.OK, {"ok": True})
                elif action in ("reboot", "poweroff"):
                    self._send_json(HTTPStatus.OK, {"ok": True, "action": action})
                    threading.Timer(0.5, lambda: run_cmd(["systemctl", action], timeout=5)).start()
                else:
                    raise ValueError(f"Unsupported action: {action}")
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

    def _serve_static(self, req_path: str) -> None:
        rel = "index.html" if req_path in ("", "/") else req_path.lstrip("/")
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR)) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        ctype, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def _apply_boot_audio_preference() -> None:
    pref = get_audio_output_pref()
    if pref == "auto":
        return
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        try:
            info = get_audio_sinks()
            if info.get("sinks"):
                select_audio_mode(pref, persist=False)
                return
        except Exception:
            pass
        time.sleep(1.5)


class DualStackThreadingHTTPServer(ThreadingHTTPServer):
    address_family = socket.AF_INET6

    def server_bind(self) -> None:
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def create_control_server(port: int = PORT) -> ThreadingHTTPServer:
    try:
        return DualStackThreadingHTTPServer(("::", port), ControlHandler)
    except OSError:
        return ThreadingHTTPServer(("0.0.0.0", port), ControlHandler)


def main() -> int:
    bt_agent.start_agent_thread(PAIRING_STATE)
    threading.Thread(target=_apply_boot_audio_preference, name="boot-audio-pref", daemon=True).start()
    server = create_control_server(PORT)
    bind_host = "::" if isinstance(server, DualStackThreadingHTTPServer) else "0.0.0.0"
    print(f"pi-stream-control listening on [{bind_host}]:{server.server_port}", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
