#!/usr/bin/env python3
"""WireGuard VPN manager, DNS/IPv6 leak guard, and region/timezone sync for pi_stream."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import http.client
import json
import os
import pathlib
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, "/usr/share/pi-stream")
import config_util  # noqa: E402

BOOT_DIR = pathlib.Path("/boot/firmware")
BOOT_WG_DIR = BOOT_DIR / "wireguard"
STATE_DIR = pathlib.Path("/var/lib/pi-stream")
LOCAL_WG_DIR = STATE_DIR / "wireguard"
RUN_DIR = pathlib.Path("/run/pi-stream")
VPN_PROFILE_FILE = STATE_DIR / "vpn_profile"
VPN_SYNC_TZ_FILE = STATE_DIR / "vpn_sync_timezone"
VPN_MTU_FILE = STATE_DIR / "vpn_mtu"
BASE_TZ_FILE = STATE_DIR / "base_timezone"
META_FILE = STATE_DIR / "vpn_profiles.json"
GEOIP_CACHE_FILE = RUN_DIR / "vpn_geoip.json"
GEOIP_ERROR_FILE = RUN_DIR / "vpn_geoip_error"
LOCK_FILE = RUN_DIR / "vpn.lock"
ZONEINFO_DIR = pathlib.Path("/usr/share/zoneinfo")
PROFILE_SCHEMA_VERSION = "v2"
POLICY_PATHS = [
    pathlib.Path("/etc/chromium/policies/managed/pi_stream_vpn.json"),
    pathlib.Path("/etc/opt/chrome/policies/managed/pi_stream_vpn.json"),
]
SKIP_BOOT_CONFS = {"stream.conf", "wifi.conf"}
DEFAULT_BASE_TZ = "Europe/Berlin"


def _run(cmd: list[str], timeout: int = 15) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=timeout)


def get_default_mtu() -> int:
    if VPN_MTU_FILE.is_file():
        val = VPN_MTU_FILE.read_text(encoding="utf-8", errors="replace").strip()
        try:
            return int(config_util.validate_vpn_mtu(val))
        except ValueError:
            pass
    return config_util.DEFAULT_WG_MTU


def has_ipv6_unreachable_route(output: str, prefix: str = "2000::/3") -> bool:
    for line in (output or "").splitlines():
        tokens = line.strip().split()
        if not tokens:
            continue
        if prefix in tokens[:2]:
            return True
    return False


def parse_resolv_conf_nameservers(text: str) -> list[str]:
    servers: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[0].lower() == "nameserver":
            ip_val = parts[1].strip()
            if ip_val and ip_val not in servers:
                servers.append(ip_val)
    return servers


def _read_resolv_nameservers(path: pathlib.Path | None = None) -> list[str]:
    target = pathlib.Path("/etc/resolv.conf") if path is None else path
    try:
        return parse_resolv_conf_nameservers(target.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []


def _get_interface_mtu(iface: str) -> int | None:
    try:
        val = pathlib.Path(f"/sys/class/net/{iface}/mtu").read_text(encoding="utf-8").strip()
        return int(val)
    except (OSError, ValueError):
        return None


def _apply_interface_mtu(iface: str, mtu: int) -> None:
    if not iface or mtu <= 0:
        return
    _run(["ip", "link", "set", "dev", iface, "mtu", str(mtu)], timeout=5)


def _ensure_wg_sysctls() -> None:
    desired = {
        "net.ipv4.conf.all.src_valid_mark": "1",
        "net.ipv4.conf.all.rp_filter": "2",
        "net.ipv4.conf.default.rp_filter": "2",
    }
    for key, val in desired.items():
        proc_path = pathlib.Path("/proc/sys") / key.replace(".", "/")
        wrote = False
        try:
            proc_path.write_text(val + "\n", encoding="utf-8")
            wrote = True
        except OSError:
            pass
        if not wrote:
            try:
                _run(["sysctl", "-w", f"{key}={val}"], timeout=5)
            except Exception:
                pass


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
            parts.append("".join(cur).replace("\\:", ":").replace("\\\\", "\\"))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur).replace("\\:", ":").replace("\\\\", "\\"))
    return parts


@contextlib.contextmanager
def _vpn_lock():
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOCK_FILE, "w", encoding="utf-8") as lockf:
        fcntl.flock(lockf.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lockf.fileno(), fcntl.LOCK_UN)


def discover_conf_files(
    boot_wg_dir: pathlib.Path | None = None,
    boot_dir: pathlib.Path | None = None,
    local_wg_dir: pathlib.Path | None = None,
    default_mtu: int | None = None,
) -> dict[str, dict]:
    """Scan local uploaded, PI_BOOT root, and PI_BOOT/wireguard for valid WireGuard .conf files."""
    if boot_wg_dir is None:
        boot_wg_dir = BOOT_WG_DIR
    if boot_dir is None:
        boot_dir = BOOT_DIR
    if local_wg_dir is None:
        local_wg_dir = LOCAL_WG_DIR

    eff_mtu = get_default_mtu() if default_mtu is None else default_mtu

    discovered: dict[str, dict] = {}
    scan_dirs = [
        (local_wg_dir, "uploaded", False),
        (boot_dir, "boot", True),
        (boot_wg_dir, "boot", False),
    ]
    for directory, source, skip_known in scan_dirs:
        if not directory.is_dir():
            continue
        for entry in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file():
                continue
            name_lower = entry.name.lower()
            if not name_lower.endswith(".conf"):
                continue
            if skip_known and name_lower in SKIP_BOOT_CONFS:
                continue
            try:
                raw_text = entry.read_text(encoding="utf-8", errors="replace")
                profile_name = config_util.sanitize_wg_profile_name(entry.name)
                parsed = config_util.parse_wireguard_conf(raw_text, default_mtu=eff_mtu)
            except (OSError, ValueError):
                continue

            digest = hashlib.sha256(
                f"{PROFILE_SCHEMA_VERSION}\n{parsed['sanitized_conf']}".encode("utf-8")
            ).hexdigest()
            region = config_util.infer_vpn_region(profile_name, parsed["endpoint_host"])
            discovered[profile_name] = {
                "path": entry,
                "source": source,
                "parsed": parsed,
                "sha256": digest,
                "region": region,
            }
    return discovered


def build_browser_vpn_policy(languages: list[str] | None = None) -> dict:
    """Build Chromium/Chrome managed policy dict for VPN leak protection and optional locale."""
    policy: dict[str, object] = {
        "DefaultGeolocationSetting": 2,
        "WebRtcIPHandling": "default_public_interface_only",
        "DnsOverHttpsMode": "off",
    }
    if languages:
        policy["ForcedLanguages"] = list(languages)
    return policy


def parse_wg_dump(output: str) -> dict:
    """Parse `wg show <iface> dump` output for latest handshake and byte counters."""
    result = {
        "latest_handshake": 0,
        "rx_bytes": 0,
        "tx_bytes": 0,
        "endpoint": "",
    }
    lines = [ln for ln in output.splitlines() if ln.strip()]
    if len(lines) < 2:
        return result
    cols = lines[1].split("\t")
    if len(cols) >= 7:
        ep = cols[2].strip()
        result["endpoint"] = "" if ep == "(none)" else ep
        if cols[4].strip().isdigit():
            result["latest_handshake"] = int(cols[4].strip())
        if cols[5].strip().isdigit():
            result["rx_bytes"] = int(cols[5].strip())
        if cols[6].strip().isdigit():
            result["tx_bytes"] = int(cols[6].strip())
    return result


def is_valid_timezone(tz: str) -> bool:
    clean = (tz or "").strip()
    if not clean or clean.startswith("/") or "\0" in clean:
        return False
    if ".." in clean.split("/"):
        return False
    return (ZONEINFO_DIR / clean).is_file()


def current_timezone() -> str:
    localtime = pathlib.Path("/etc/localtime")
    try:
        if localtime.is_symlink():
            resolved = localtime.resolve()
            zi_resolved = ZONEINFO_DIR.resolve()
            rel = resolved.relative_to(zi_resolved)
            return str(rel)
    except (OSError, ValueError):
        pass
    tz_file = pathlib.Path("/etc/timezone")
    if tz_file.is_file():
        val = tz_file.read_text(encoding="utf-8", errors="replace").strip()
        if val:
            return val
    return "UTC"


def get_base_timezone() -> str:
    if BASE_TZ_FILE.is_file():
        val = BASE_TZ_FILE.read_text(encoding="utf-8", errors="replace").strip()
        if is_valid_timezone(val):
            return val
    return DEFAULT_BASE_TZ


def set_base_timezone(tz: str) -> None:
    if not is_valid_timezone(tz):
        raise ValueError(f"Invalid timezone: {tz}")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    BASE_TZ_FILE.write_text(tz.strip() + "\n", encoding="utf-8")


def get_sync_timezone_enabled() -> bool:
    if VPN_SYNC_TZ_FILE.is_file():
        return VPN_SYNC_TZ_FILE.read_text(encoding="utf-8", errors="replace").strip() != "0"
    return True


def apply_timezone(tz: str) -> bool:
    if not is_valid_timezone(tz):
        return False
    clean = tz.strip()
    res = _run(["timedatectl", "set-timezone", clean], timeout=5)
    try:
        if res.returncode != 0:
            etc_lt = pathlib.Path("/etc/localtime")
            if etc_lt.exists() or etc_lt.is_symlink():
                etc_lt.unlink()
            etc_lt.symlink_to(ZONEINFO_DIR / clean)
        pathlib.Path("/etc/timezone").write_text(clean + "\n", encoding="utf-8")
    except OSError:
        return res.returncode == 0
    return True


def apply_browser_vpn_policy(enabled: bool, languages: list[str] | None = None) -> None:
    if enabled:
        payload = json.dumps(build_browser_vpn_policy(languages), indent=2) + "\n"
        for p in POLICY_PATHS:
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(payload, encoding="utf-8")
                os.chmod(p, 0o644)
            except OSError:
                pass
    else:
        for p in POLICY_PATHS:
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass


def apply_ipv6_leak_block(enable: bool) -> None:
    if enable:
        candidates = [
            ["ip", "-6", "route", "replace", "unreachable", "2000::/3", "dev", "lo", "proto", "static", "metric", "1"],
            ["ip", "-6", "route", "replace", "unreachable", "2000::/3", "proto", "static", "metric", "1"],
            ["ip", "-6", "route", "replace", "unreachable", "2000::/3"],
        ]
        for cmd in candidates:
            res = _run(cmd, timeout=5)
            if res.returncode == 0:
                break
    else:
        del_candidates = [
            ["ip", "-6", "route", "del", "unreachable", "2000::/3", "dev", "lo", "proto", "static", "metric", "1"],
            ["ip", "-6", "route", "del", "unreachable", "2000::/3", "dev", "lo", "proto", "static"],
            ["ip", "-6", "route", "del", "unreachable", "2000::/3", "proto", "static"],
            ["ip", "-6", "route", "del", "unreachable", "2000::/3"],
        ]
        for cmd in del_candidates:
            _run(cmd, timeout=5)
            if not is_ipv6_blocked():
                break


def is_ipv6_blocked() -> bool:
    res = _run(["ip", "-6", "route", "show", "type", "unreachable"], timeout=5)
    return res.returncode == 0 and has_ipv6_unreachable_route(res.stdout, "2000::/3")


def _load_meta() -> dict[str, dict]:
    if not META_FILE.is_file():
        return {}
    try:
        data = json.loads(META_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_meta(meta: dict[str, dict]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    META_FILE.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    try:
        os.chmod(META_FILE, 0o644)
    except OSError:
        pass


def _load_geoip_cache() -> dict:
    if not GEOIP_CACHE_FILE.is_file():
        return {}
    try:
        data = json.loads(GEOIP_CACHE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _set_geoip_error(msg: str) -> None:
    try:
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        clean = " ".join((msg or "").split())[:240]
        if clean:
            GEOIP_ERROR_FILE.write_text(clean + "\n", encoding="utf-8")
        else:
            GEOIP_ERROR_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _get_geoip_error() -> str:
    try:
        if GEOIP_ERROR_FILE.is_file():
            return GEOIP_ERROR_FILE.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        pass
    return ""


def _clear_geoip_cache() -> None:
    try:
        GEOIP_CACHE_FILE.unlink(missing_ok=True)
        GEOIP_ERROR_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _existing_nm_wireguard_names() -> set[str]:
    names: set[str] = set()
    res = _run(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"], timeout=8)
    if res.returncode != 0:
        return names
    for line in res.stdout.splitlines():
        cols = _split_nmcli_terse(line)
        if len(cols) >= 2 and cols[1] == "wireguard":
            names.add(cols[0])
    return names


def active_wireguard_profiles() -> list[str]:
    active: list[str] = []
    res = _run(["nmcli", "-t", "-f", "NAME,TYPE,DEVICE", "con", "show", "--active"], timeout=8)
    if res.returncode != 0:
        return active
    for line in res.stdout.splitlines():
        cols = _split_nmcli_terse(line)
        if len(cols) >= 3 and cols[1] == "wireguard":
            active.append(cols[0])
    return active


def get_desired_profile() -> str:
    if VPN_PROFILE_FILE.is_file():
        val = VPN_PROFILE_FILE.read_text(encoding="utf-8", errors="replace").strip()
        try:
            return config_util.validate_vpn_profile(val)
        except ValueError:
            return "off"
    return "off"


def resolve_profile_name(requested: str, meta: dict[str, dict]) -> str | None:
    norm = config_util.validate_vpn_profile(requested)
    if norm == "off":
        return None
    if norm == "auto":
        return sorted(meta.keys())[0] if meta else None
    if norm not in meta:
        raise ValueError(f"WireGuard profile '{norm}' not found")
    return norm


def _sync_profiles_unlocked() -> dict[str, dict]:
    discovered = discover_conf_files()
    old_meta = _load_meta()
    existing_nm = _existing_nm_wireguard_names()

    # Delete obsolete managed profiles no longer present on disk
    for stale_name in sorted(set(old_meta.keys()) - set(discovered.keys())):
        if stale_name in existing_nm:
            _run(["nmcli", "connection", "delete", stale_name], timeout=10)
            existing_nm.discard(stale_name)

    new_meta: dict[str, dict] = {}
    for name, item in sorted(discovered.items()):
        parsed = item["parsed"]
        digest = item["sha256"]
        region = item["region"]
        prev_digest = old_meta.get(name, {}).get("sha256")
        needs_import = (name not in existing_nm) or (prev_digest != digest)

        if needs_import:
            if name in existing_nm:
                _run(["nmcli", "connection", "delete", name], timeout=10)
            tmp_dir = tempfile.mkdtemp(prefix="pistream-wg-")
            os.chmod(tmp_dir, 0o700)
            try:
                conf_path = pathlib.Path(tmp_dir) / f"{name}.conf"
                conf_path.write_text(parsed["sanitized_conf"], encoding="utf-8")
                os.chmod(conf_path, 0o600)
                imp = _run(["nmcli", "connection", "import", "type", "wireguard", "file", str(conf_path)], timeout=12)
                if imp.returncode == 0:
                    mod = [
                        "nmcli",
                        "connection",
                        "modify",
                        name,
                        "connection.autoconnect",
                        "no",
                        "wireguard.mtu",
                        str(parsed["mtu"]),
                    ]
                    if parsed["dns"]:
                        mod += ["ipv4.dns-priority", "-50", "ipv4.dns-search", "~."]
                    if not parsed["has_ipv6"]:
                        mod += ["ipv6.method", "disabled"]
                    _run(mod, timeout=10)
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)

        # Safe non-secret metadata only (never store private keys)
        new_meta[name] = {
            "name": name,
            "source": item["source"],
            "endpoint": parsed["endpoint"],
            "endpoint_host": parsed["endpoint_host"],
            "endpoint_port": parsed["endpoint_port"],
            "mtu": int(parsed["mtu"]),
            "has_ipv6": bool(parsed["has_ipv6"]),
            "country": region.get("country", ""),
            "city": region.get("city", ""),
            "label": region.get("label", ""),
            "timezone": region.get("timezone", ""),
            "languages": region.get("languages", []),
            "sha256": digest,
        }

    _save_meta(new_meta)
    return new_meta


def sync_profiles_from_disk() -> dict[str, dict]:
    with _vpn_lock():
        return _sync_profiles_unlocked()


def _sync_region_unlocked(profile: str | None, meta_entry: dict | None = None, geoip: dict | None = None) -> None:
    sync_enabled = get_sync_timezone_enabled()
    if not profile:
        apply_browser_vpn_policy(False)
        if sync_enabled:
            apply_timezone(get_base_timezone())
        return

    entry = meta_entry or {}
    geo_tz = str((geoip or {}).get("timezone", "")).strip()
    inferred_tz = str(entry.get("timezone", "")).strip()
    tz = geo_tz if is_valid_timezone(geo_tz) else (inferred_tz if is_valid_timezone(inferred_tz) else "")

    cc = str((geoip or {}).get("country_code", "")).strip().upper() or str(entry.get("country", "")).strip().upper()
    langs = config_util.country_languages(cc) if cc else list(entry.get("languages", []))

    if sync_enabled:
        if tz:
            apply_timezone(tz)
        apply_browser_vpn_policy(True, langs or None)
    else:
        apply_timezone(get_base_timezone())
        apply_browser_vpn_policy(True, None)


def preapply_region_before_browser(requested_profile: str) -> None:
    """Pre-apply timezone and browser VPN policies before greetd starts the browser."""
    with _vpn_lock():
        meta = _load_meta() or _sync_profiles_unlocked()
        try:
            target = resolve_profile_name(requested_profile, meta)
        except ValueError:
            target = None
        if target and target in meta:
            _sync_region_unlocked(target, meta[target])
        else:
            _sync_region_unlocked(None)


class _IPv4HTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection forced over IPv4 while preserving TLS SNI hostname."""

    def connect(self) -> None:
        last_err: OSError | None = None
        sock = None
        for af, socktype, proto, _, sa in socket.getaddrinfo(self.host, self.port, socket.AF_INET, socket.SOCK_STREAM):
            try:
                sock = socket.socket(af, socktype, proto)
                if self.timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                    sock.settimeout(self.timeout)
                sock.connect(sa)
                break
            except OSError as exc:
                last_err = exc
                if sock is not None:
                    sock.close()
                    sock = None
        if sock is None:
            raise last_err or OSError(f"Cannot resolve IPv4 address for {self.host}")
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _IPv4HTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):  # type: ignore[override]
        return self.do_open(_IPv4HTTPSConnection, req, context=ssl.create_default_context())


def _fetch_geoip_json(url: str) -> dict:
    opener = urllib.request.build_opener(_IPv4HTTPSHandler())
    req = urllib.request.Request(url, headers={"User-Agent": "pi-stream-vpn/1.0", "Accept": "application/json"})
    with opener.open(req, timeout=4.0) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def probe_geoip_and_sync(expected_profile: str) -> dict | None:
    """Query public IPv4 GeoIP over active tunnel, cache it, and refine timezone/locale."""
    geoip: dict | None = None
    last_err = ""
    try:
        data = _fetch_geoip_json("https://ipwho.is/")
        if isinstance(data, dict) and data.get("success", True) and data.get("ip"):
            tz_obj = data.get("timezone")
            tz_id = tz_obj.get("id", "") if isinstance(tz_obj, dict) else str(tz_obj or "")
            geoip = {
                "profile": expected_profile,
                "ip": str(data.get("ip", "")),
                "country": str(data.get("country", "")),
                "country_code": str(data.get("country_code", "")).upper(),
                "city": str(data.get("city", "")),
                "timezone": str(tz_id).strip(),
                "checked_at": round(time.time()),
            }
        elif isinstance(data, dict) and data.get("message"):
            last_err = f"ipwho.is: {data.get('message')}"
    except Exception as exc:
        last_err = f"ipwho.is: {exc}"
        geoip = None

    if not geoip:
        try:
            data = _fetch_geoip_json("https://ipapi.co/json/")
            if isinstance(data, dict) and not data.get("error") and data.get("ip"):
                geoip = {
                    "profile": expected_profile,
                    "ip": str(data.get("ip", "")),
                    "country": str(data.get("country_name", "")),
                    "country_code": str(data.get("country_code", "")).upper(),
                    "city": str(data.get("city", "")),
                    "timezone": str(data.get("timezone", "")).strip(),
                    "checked_at": round(time.time()),
                }
            elif isinstance(data, dict) and data.get("reason"):
                last_err = f"ipapi.co: {data.get('reason')}"
        except Exception as exc:
            last_err = f"ipapi.co: {exc}"
            geoip = None

    if not geoip:
        try:
            data = _fetch_geoip_json("https://ifconfig.co/json")
            if isinstance(data, dict) and data.get("ip"):
                geoip = {
                    "profile": expected_profile,
                    "ip": str(data.get("ip", "")),
                    "country": str(data.get("country", "")),
                    "country_code": str(data.get("country_iso", "")).upper(),
                    "city": str(data.get("city", "")),
                    "timezone": str(data.get("time_zone", "")).strip(),
                    "checked_at": round(time.time()),
                }
        except Exception as exc:
            last_err = f"ifconfig.co: {exc}"
            geoip = None

    if not geoip:
        _set_geoip_error(last_err or "GeoIP lookup failed")
        return None

    with _vpn_lock():
        if expected_profile not in active_wireguard_profiles():
            return None
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        GEOIP_CACHE_FILE.write_text(json.dumps(geoip, indent=2) + "\n", encoding="utf-8")
        _set_geoip_error("")
        meta = _load_meta()
        _sync_region_unlocked(expected_profile, meta.get(expected_profile), geoip)
    return geoip


def _has_ipv4_uplink(wg_names: set[str]) -> bool:
    res = _run(["ip", "-4", "route", "show", "default"], timeout=5)
    if res.returncode != 0:
        return False
    ignore = wg_names | {"lo"}
    for line in res.stdout.splitlines():
        tokens = line.split()
        if "dev" in tokens:
            idx = tokens.index("dev")
            if idx + 1 < len(tokens) and tokens[idx + 1] not in ignore:
                return True
    return False


def _wait_uplink_and_dns(host: str, port: int, wg_names: set[str], timeout_sec: float) -> bool:
    deadline = time.monotonic() + max(0.0, timeout_sec)
    while True:
        if _has_ipv4_uplink(wg_names):
            try:
                socket.getaddrinfo(host, port or 51820, socket.AF_INET)
                return True
            except OSError:
                pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.5)


def _disconnect_unlocked(persist: bool = True) -> None:
    for name in active_wireguard_profiles():
        _run(["nmcli", "connection", "down", name], timeout=10)
    apply_ipv6_leak_block(False)
    _clear_geoip_cache()
    if persist:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        VPN_PROFILE_FILE.write_text("off\n", encoding="utf-8")
    _sync_region_unlocked(None)


def _connect_unlocked(
    profile: str,
    persist: bool = True,
    background_geoip: bool = True,
    wait_uplink_sec: float = 6.0,
) -> tuple[bool, str | None]:
    meta = _load_meta()
    norm_req = config_util.validate_vpn_profile(profile)
    if norm_req == "off":
        _disconnect_unlocked(persist=persist)
        return False, None

    if not meta or (norm_req != "auto" and norm_req not in meta):
        meta = _sync_profiles_unlocked()

    target = resolve_profile_name(norm_req, meta)
    if target is None:
        _disconnect_unlocked(persist=persist)
        return False, None

    if persist:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        VPN_PROFILE_FILE.write_text(target + "\n", encoding="utf-8")

    # Tear down active tunnels and clear IPv6 block so endpoint DNS resolves cleanly on uplink
    for active in active_wireguard_profiles():
        _run(["nmcli", "connection", "down", active], timeout=10)
    apply_ipv6_leak_block(False)
    _clear_geoip_cache()

    entry = meta[target]
    if not _wait_uplink_and_dns(entry["endpoint_host"], int(entry["endpoint_port"]), set(meta.keys()), wait_uplink_sec):
        _sync_region_unlocked(target, entry)
        return True, target

    _ensure_wg_sysctls()
    up = _run(["nmcli", "--wait", "15", "connection", "up", target], timeout=20)
    if up.returncode != 0:
        _sync_region_unlocked(None)
        err = (up.stderr or up.stdout or f"Failed to start WireGuard profile '{target}'").strip()
        raise RuntimeError(err)

    _apply_interface_mtu(target, int(entry.get("mtu") or get_default_mtu()))

    if not entry.get("has_ipv6"):
        apply_ipv6_leak_block(True)

    _sync_region_unlocked(target, entry)

    if background_geoip:
        threading.Thread(
            target=probe_geoip_and_sync,
            args=(target,),
            name=f"vpn-geoip-{target}",
            daemon=True,
        ).start()

    return False, target


def connect(
    profile: str,
    persist: bool = True,
    background_geoip: bool = True,
    wait_uplink_sec: float = 6.0,
) -> dict:
    pending = False
    target: str | None = None
    with _vpn_lock():
        pending, target = _connect_unlocked(
            profile,
            persist=persist,
            background_geoip=background_geoip,
            wait_uplink_sec=wait_uplink_sec,
        )
    if target and not pending and not background_geoip:
        probe_geoip_and_sync(target)
    status = get_vpn_status()
    status["pending"] = pending
    return status


def disconnect(persist: bool = True) -> dict:
    with _vpn_lock():
        _disconnect_unlocked(persist=persist)
    return get_vpn_status()


def ensure_up(wait_uplink_sec: float = 8.0, background_geoip: bool = True) -> dict:
    desired = get_desired_profile()
    if desired in ("", "off"):
        return get_vpn_status()

    pending = False
    target: str | None = None
    with _vpn_lock():
        meta = _load_meta() or _sync_profiles_unlocked()
        try:
            target = resolve_profile_name(desired, meta)
        except ValueError:
            return get_vpn_status()
        if target is None:
            return get_vpn_status()
        if target in active_wireguard_profiles():
            entry = meta[target]
            _ensure_wg_sysctls()
            _apply_interface_mtu(target, int(entry.get("mtu") or get_default_mtu()))
            if not entry.get("has_ipv6"):
                apply_ipv6_leak_block(True)
            _sync_region_unlocked(target, entry, _load_geoip_cache() or None)
        else:
            pending, target = _connect_unlocked(
                target,
                persist=False,
                background_geoip=background_geoip,
                wait_uplink_sec=wait_uplink_sec,
            )
    if target and not pending and not background_geoip:
        probe_geoip_and_sync(target)
    status = get_vpn_status()
    status["pending"] = pending
    return status


def on_down() -> None:
    with _vpn_lock():
        if not active_wireguard_profiles():
            apply_ipv6_leak_block(False)
            _clear_geoip_cache()


def set_sync_timezone(enabled: bool) -> dict:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    VPN_SYNC_TZ_FILE.write_text(("1" if enabled else "0") + "\n", encoding="utf-8")
    with _vpn_lock():
        meta = _load_meta()
        active_list = active_wireguard_profiles()
        active = active_list[0] if active_list else None
        if active:
            geoip = _load_geoip_cache()
            if geoip.get("profile") != active:
                geoip = {}
            _sync_region_unlocked(active, meta.get(active), geoip or None)
        else:
            _sync_region_unlocked(None)
    return get_vpn_status()


def save_uploaded_profile(filename: str, content: str) -> dict:
    name = config_util.sanitize_wg_profile_name(filename)
    parsed = config_util.parse_wireguard_conf(content, default_mtu=get_default_mtu())
    with _vpn_lock():
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        LOCAL_WG_DIR.mkdir(parents=True, exist_ok=True)
        os.chmod(LOCAL_WG_DIR, 0o700)
        dest = LOCAL_WG_DIR / f"{name}.conf"
        dest.write_text(parsed["sanitized_conf"], encoding="utf-8")
        os.chmod(dest, 0o600)
        _sync_profiles_unlocked()
    return get_vpn_status()


def delete_uploaded_profile(profile: str) -> dict:
    name = config_util.sanitize_wg_profile_name(profile)
    target_file = LOCAL_WG_DIR / f"{name}.conf"
    if not target_file.is_file():
        raise ValueError(f"Profile '{name}' is not an uploaded profile (check PI_BOOT/wireguard/)")
    with _vpn_lock():
        active_list = active_wireguard_profiles()
        desired = get_desired_profile()
        if name in active_list or desired == name:
            _disconnect_unlocked(persist=True)
        target_file.unlink(missing_ok=True)
        _sync_profiles_unlocked()
    return get_vpn_status()


def get_vpn_status(refresh_geoip: bool = False) -> dict:
    meta = _load_meta()
    active_list = active_wireguard_profiles()
    active = active_list[0] if active_list else None
    desired = get_desired_profile()

    if refresh_geoip and active:
        probe_geoip_and_sync(active)

    geoip = _load_geoip_cache() if active else {}
    if geoip and geoip.get("profile") != active:
        geoip = {}

    wg_stats = {"latest_handshake": 0, "rx_bytes": 0, "tx_bytes": 0, "endpoint": ""}
    if active:
        res = _run(["wg", "show", active, "dump"], timeout=5)
        if res.returncode == 0 and res.stdout.strip():
            wg_stats = parse_wg_dump(res.stdout)

    active_entry = meta.get(active, {}) if active else {}
    active_region = {
        "country": geoip.get("country") or active_entry.get("label") or "",
        "country_code": geoip.get("country_code") or active_entry.get("country") or "",
        "city": geoip.get("city") or active_entry.get("city") or "",
        "ip": geoip.get("ip") or "",
        "timezone": geoip.get("timezone") or active_entry.get("timezone") or "",
    }
    def_mtu = get_default_mtu()
    active_mtu = (_get_interface_mtu(active) or active_entry.get("mtu")) if active else None

    profiles = [
        {
            "name": entry["name"],
            "source": entry.get("source", "boot"),
            "endpoint": entry.get("endpoint", ""),
            "country": entry.get("country", ""),
            "city": entry.get("city", ""),
            "label": entry.get("label", ""),
            "timezone": entry.get("timezone", ""),
            "active": entry["name"] == active,
        }
        for entry in sorted(meta.values(), key=lambda x: x["name"])
    ]

    return {
        "connected": bool(active),
        "active_profile": active,
        "desired_profile": desired,
        "sync_timezone": get_sync_timezone_enabled(),
        "timezone": current_timezone(),
        "base_timezone": get_base_timezone(),
        "ipv6_blocked": is_ipv6_blocked(),
        "mtu": active_mtu,
        "default_mtu": def_mtu,
        "dns": _read_resolv_nameservers(),
        "geoip_error": "" if (not active or active_region["ip"]) else _get_geoip_error(),
        "region": active_region,
        "transfer": {
            "latest_handshake": wg_stats["latest_handshake"],
            "rx_bytes": wg_stats["rx_bytes"],
            "tx_bytes": wg_stats["tx_bytes"],
        },
        "profiles": profiles,
    }


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args[0] if args else "status"
    try:
        if cmd == "sync":
            sync_profiles_from_disk()
            return 0
        if cmd == "ensure-up":
            ensure_up()
            return 0
        if cmd == "connect":
            if len(args) < 2:
                print("Usage: vpn_manager.py connect <profile>", file=sys.stderr)
                return 2
            print(json.dumps(connect(args[1], background_geoip=False), indent=2))
            return 0
        if cmd == "disconnect":
            print(json.dumps(disconnect(), indent=2))
            return 0
        if cmd == "on-down":
            on_down()
            return 0
        if cmd == "status":
            print(json.dumps(get_vpn_status(refresh_geoip="--refresh" in args), indent=2))
            return 0
        print(f"Unknown command: {cmd}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"vpn_manager error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
