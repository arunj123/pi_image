#!/usr/bin/env python3
"""Shared configuration parsers and validators for pi_stream boot/control tools."""

import re
import shlex

VALID_BROWSERS = ("chromium", "chrome")
VALID_BLE_MODES = ("auto", "always", "off")
VALID_AUDIO_OUTPUTS = ("auto", "hdmi0", "hdmi1", "jack")

_THROTTLE_FLAGS = (
    (0, "undervoltage_now", "Under-voltage detected now (check 5V/3A power supply)"),
    (1, "arm_freq_capped_now", "ARM frequency capped now"),
    (2, "throttled_now", "Thermal/power throttling active now"),
    (3, "soft_temp_limit_now", "Soft temperature limit active now"),
    (16, "undervoltage_past", "Under-voltage occurred since boot"),
    (17, "arm_freq_capped_past", "ARM frequency capping occurred since boot"),
    (18, "throttled_past", "Throttling occurred since boot"),
    (19, "soft_temp_limit_past", "Soft temperature limit occurred since boot"),
)


def _strip_inline_comment(val: str) -> str:
    """Strip unquoted `# ...` comment if preceded by whitespace (or starting with `#`)."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(val):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and not in_single:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or val[idx - 1].isspace():
                return val[:idx].rstrip()
    return val.strip()


def _unquote(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        try:
            parts = shlex.split(val)
            if len(parts) == 1:
                return parts[0]
        except ValueError:
            pass
        return val[1:-1]
    return val


def parse_stream_conf(text: str) -> dict[str, str]:
    """Parse KEY=VALUE configuration text safely (tolerates CRLF and inline comments)."""
    result: dict[str, str] = {}
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Z0-9_]+", key):
            continue
        cleaned = _unquote(_strip_inline_comment(raw_val.strip()))
        result[key] = cleaned
    return result


def parse_wifi_conf(text: str) -> tuple[str, str, str]:
    """Extract (ssid, psk, country) from a wpa_supplicant-style wifi.conf file."""
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    country_m = re.search(r"^\s*country\s*=\s*([A-Za-z]{2})\b", norm, re.MULTILINE)
    ssid_m = re.search(r'^\s*ssid\s*=\s*"([^"]*)"', norm, re.MULTILINE)
    psk_m = re.search(r'^\s*psk\s*=\s*"([^"]*)"', norm, re.MULTILINE)
    country = country_m.group(1).upper() if country_m else ""
    ssid = ssid_m.group(1) if ssid_m else ""
    psk = psk_m.group(1) if psk_m else ""
    return ssid, psk, country


def validate_browser(value: str) -> str:
    v = value.strip().lower()
    if v in VALID_BROWSERS:
        return v
    raise ValueError(f"Unsupported browser: {value}")


def validate_ble_mode(value: str) -> str:
    v = value.strip().lower()
    if v in VALID_BLE_MODES:
        return v
    raise ValueError(f"Unsupported BLE provisioning mode: {value}")


def validate_display_mode(value: str) -> str:
    v = value.strip().lower()
    if v == "auto":
        return "auto"
    if re.fullmatch(r"\d{3,4}x\d{3,4}(?:@\d{2,3}(?:\.\d+)?)?", v):
        return v
    raise ValueError(f"Invalid display mode: {value}")


def validate_mac(value: str) -> str:
    v = value.strip().upper()
    if re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", v):
        return v
    raise ValueError(f"Invalid Bluetooth MAC address: {value}")


def sanitize_hostname(value: str) -> str:
    v = value.strip().lower()
    if re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", v):
        return v
    return "pi4-stream"


def decode_throttled(raw_value: str | int) -> dict:
    """Decode Raspberry Pi `vcgencmd get_throttled` bitmask."""
    if isinstance(raw_value, int):
        mask = raw_value
    else:
        s = str(raw_value).strip()
        if "=" in s:
            s = s.split("=", 1)[1].strip()
        mask = int(s, 16) if s.lower().startswith("0x") else int(s, 0)

    active = []
    history = []
    for bit, code, desc in _THROTTLE_FLAGS:
        if mask & (1 << bit):
            entry = {"code": code, "description": desc}
            if bit < 16:
                active.append(entry)
            else:
                history.append(entry)
    return {
        "raw": f"0x{mask:x}",
        "ok": mask == 0,
        "active": active,
        "history": history,
    }


def classify_bt_icon(icon_name: str, uuids: list[str] | None = None) -> str:
    """Classify BlueZ device into keyboard, mouse, audio, or other."""
    icon = (icon_name or "").lower()
    uuid_str = " ".join(u.lower() for u in (uuids or []))
    if "keyboard" in icon:
        return "keyboard"
    if "mouse" in icon:
        return "mouse"
    if any(k in icon for k in ("audio", "headset", "headphone", "speaker")):
        return "audio"
    # A2DP Sink (110B), HFP (111E), HSP (1108)
    if any(u in uuid_str for u in ("0000110b", "0000110a", "0000111e", "00001108")):
        return "audio"
    # HID (1124) / HOGP (1812)
    if any(u in uuid_str for u in ("00001124", "00001812")):
        return "keyboard"
    return "other"
