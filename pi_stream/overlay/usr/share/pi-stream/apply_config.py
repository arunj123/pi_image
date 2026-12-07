#!/usr/bin/env python3
"""Apply /boot/firmware/stream.conf (and optional wifi.conf) settings on boot."""

import hashlib
import pathlib
import subprocess
import sys

sys.path.insert(0, "/usr/share/pi-stream")
import config_util  # noqa: E402
import vpn_manager  # noqa: E402

BOOT_DIR = pathlib.Path("/boot/firmware")
STATE_DIR = pathlib.Path("/var/lib/pi-stream")
STREAM_CONF = BOOT_DIR / "stream.conf"
WIFI_CONF = BOOT_DIR / "wifi.conf"


def run(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, text=True, capture_output=True)


def track_boot_override(name: str, boot_value: str, validator=None) -> str | None:
    """Update persistent setting only if it hasn't been set yet or boot config changed."""
    if not boot_value:
        return None
    try:
        normalized = validator(boot_value) if validator else boot_value.strip()
    except ValueError:
        return None

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    target = STATE_DIR / name
    stamp = STATE_DIR / f".boot_{name}"
    prev_boot = stamp.read_text(encoding="utf-8").strip() if stamp.exists() else None

    if not target.exists() or prev_boot != normalized:
        target.write_text(normalized + "\n", encoding="utf-8")
        stamp.write_text(normalized + "\n", encoding="utf-8")
        return normalized
    return None


def apply_timezone(tz: str) -> None:
    if tz:
        vpn_manager.apply_timezone(tz)


def apply_hostname(raw_host: str) -> None:
    if not raw_host:
        return
    hostname = config_util.sanitize_hostname(raw_host)
    cur_file = pathlib.Path("/etc/hostname")
    current = cur_file.read_text(encoding="utf-8").strip() if cur_file.exists() else ""
    if current == hostname:
        return
    run(["hostnamectl", "set-hostname", hostname])
    cur_file.write_text(hostname + "\n", encoding="utf-8")
    hosts_file = pathlib.Path("/etc/hosts")
    if hosts_file.exists():
        lines = hosts_file.read_text(encoding="utf-8").splitlines()
        new_lines = [ln for ln in lines if not ln.startswith("127.0.1.1")]
        new_lines.append(f"127.0.1.1\t{hostname}")
        hosts_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    run(["systemctl", "try-reload-or-restart", "avahi-daemon"])


def apply_ssh(enable_ssh: str) -> None:
    if enable_ssh == "0":
        run(["systemctl", "disable", "--now", "ssh"])
    elif enable_ssh == "1":
        run(["systemctl", "enable", "--now", "ssh"])


def apply_wifi(ssid: str, password: str, country: str) -> None:
    run(["rfkill", "unblock", "wifi"])
    run(["nmcli", "radio", "wifi", "on"])

    if country and len(country) == 2 and country.isalpha():
        run(["iw", "reg", "set", country.upper()])

    if not ssid:
        return

    digest = hashlib.sha256(f"{country}|{ssid}|{password}".encode("utf-8")).hexdigest()
    hash_file = STATE_DIR / ".wifi_boot_hash"
    if hash_file.exists() and hash_file.read_text(encoding="utf-8").strip() == digest:
        return

    for _ in range(15):
        res = run(["nmcli", "-t", "-f", "DEVICE", "device"])
        if any(line.strip() == "wlan0" for line in res.stdout.splitlines()):
            break
        subprocess.run(["sleep", "1"], check=False)

    con_name = "pi-stream-boot"
    run(["nmcli", "connection", "delete", con_name])

    add_cmd = [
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
        "10",
    ]
    if password:
        add_cmd += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password]

    res = run(add_cmd)
    if res.returncode == 0:
        run(["nmcli", "--wait", "15", "connection", "up", con_name])
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        hash_file.write_text(digest + "\n", encoding="utf-8")


def main() -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    cfg: dict[str, str] = {}
    if STREAM_CONF.is_file():
        cfg = config_util.parse_stream_conf(STREAM_CONF.read_text(encoding="utf-8", errors="replace"))

    ssid = cfg.get("WIFI_SSID", "")
    password = cfg.get("WIFI_PASS", "")
    country = cfg.get("WIFI_COUNTRY", "DE")

    if not ssid and WIFI_CONF.is_file():
        w_ssid, w_psk, w_country = config_util.parse_wifi_conf(
            WIFI_CONF.read_text(encoding="utf-8", errors="replace")
        )
        if w_ssid:
            ssid = w_ssid
            password = w_psk
        if w_country and not cfg.get("WIFI_COUNTRY"):
            country = w_country

    track_boot_override("browser", cfg.get("BROWSER", "chromium"), config_util.validate_browser)
    track_boot_override("display_mode", cfg.get("DISPLAY_MODE", "1920x1080@60"), config_util.validate_display_mode)
    track_boot_override("audio_output", cfg.get("AUDIO_OUTPUT", "auto"), config_util.validate_audio_output)
    track_boot_override("ble_prov", cfg.get("BLE_PROV", "auto"), config_util.validate_ble_mode)

    base_tz = cfg.get("TIMEZONE", "").strip()
    if base_tz and vpn_manager.is_valid_timezone(base_tz):
        track_boot_override("base_timezone", base_tz)
    elif not vpn_manager.BASE_TZ_FILE.exists():
        vpn_manager.set_base_timezone(vpn_manager.DEFAULT_BASE_TZ)

    track_boot_override("vpn_profile", cfg.get("VPN_PROFILE", "off"), config_util.validate_vpn_profile)
    track_boot_override("vpn_sync_timezone", cfg.get("VPN_SYNC_TIMEZONE", "1"), config_util.validate_bool_flag)
    track_boot_override("vpn_mtu", cfg.get("VPN_MTU", str(config_util.DEFAULT_WG_MTU)), config_util.validate_vpn_mtu)

    try:
        vpn_manager.sync_profiles_from_disk()
    except Exception:
        pass

    desired_vpn = vpn_manager.get_desired_profile()
    if desired_vpn and desired_vpn != "off":
        try:
            vpn_manager.preapply_region_before_browser(desired_vpn)
        except Exception:
            pass
    else:
        apply_timezone(vpn_manager.get_base_timezone())
        vpn_manager.apply_browser_vpn_policy(False)

    apply_hostname(cfg.get("HOSTNAME", ""))
    apply_ssh(cfg.get("ENABLE_SSH", ""))
    apply_wifi(ssid, password, country)

    if desired_vpn and desired_vpn != "off":
        try:
            vpn_manager.ensure_up(wait_uplink_sec=8.0, background_geoip=True)
        except Exception:
            pass

    return 0


if __name__ == "__main__":
    sys.exit(main())
