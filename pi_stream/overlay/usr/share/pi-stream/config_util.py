#!/usr/bin/env python3
"""Shared configuration parsers and validators for pi_stream boot/control tools."""

import hashlib
import re
import shlex

VALID_BROWSERS = ("chromium", "chrome")
VALID_BLE_MODES = ("auto", "always", "off")
VALID_AUDIO_OUTPUTS = ("auto", "hdmi", "hdmi0", "hdmi1", "bluetooth", "jack")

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


def validate_audio_output(value: str) -> str:
    v = value.strip().lower()
    if v == "bt":
        v = "bluetooth"
    elif v == "tv":
        v = "hdmi"
    if v in VALID_AUDIO_OUTPUTS:
        return v
    raise ValueError(f"Unsupported audio output: {value}")


def classify_audio_sink(name: str, node_name: str = "") -> tuple[str, str]:
    """Classify a PipeWire audio sink into (kind, category)."""
    name_l = (name or "").lower()
    node_l = (node_name or "").lower()
    if node_l.startswith("bluez_output") or "bluez" in node_l or "bluetooth" in name_l:
        return ("bluetooth", "bluetooth")
    if "fef00700" in node_l or "hdmi-0" in node_l or "hdmi 0" in name_l or "hdmi0" in name_l:
        return ("hdmi0", "hdmi")
    if "fef05700" in node_l or "hdmi-1" in node_l or "hdmi 1" in name_l or "hdmi1" in name_l:
        return ("hdmi1", "hdmi")
    if "hdmi" in node_l or "hdmi" in name_l or "vc4" in node_l or "iec958" in node_l:
        return ("hdmi", "hdmi")
    if "bcm2835" in node_l or "headphone" in node_l or "analog" in node_l or "jack" in name_l or "headphones" in name_l:
        return ("jack", "jack")
    return ("other", "other")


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


_RESERVED_WG_NAMES = frozenset({"lo", "eth0", "wlan0", "stream", "wifi", "off", "auto", "none"})

_WG_CITY_MAP: dict[tuple[str, str], tuple[str, str]] = {
    # India
    ("IN", "mum"): ("Mumbai", "Asia/Kolkata"),
    ("IN", "del"): ("Delhi", "Asia/Kolkata"),
    ("IN", "chn"): ("Chennai", "Asia/Kolkata"),
    ("IN", "maa"): ("Chennai", "Asia/Kolkata"),
    ("IN", "blr"): ("Bengaluru", "Asia/Kolkata"),
    ("IN", "hyd"): ("Hyderabad", "Asia/Kolkata"),
    # US
    ("US", "nyc"): ("New York", "America/New_York"),
    ("US", "mia"): ("Miami", "America/New_York"),
    ("US", "atl"): ("Atlanta", "America/New_York"),
    ("US", "bos"): ("Boston", "America/New_York"),
    ("US", "buf"): ("Buffalo", "America/New_York"),
    ("US", "clt"): ("Charlotte", "America/New_York"),
    ("US", "det"): ("Detroit", "America/New_York"),
    ("US", "ltm"): ("Latham", "America/New_York"),
    ("US", "orl"): ("Orlando", "America/New_York"),
    ("US", "tam"): ("Tampa", "America/New_York"),
    ("US", "ash"): ("Ashburn", "America/New_York"),
    ("US", "chi"): ("Chicago", "America/Chicago"),
    ("US", "dal"): ("Dallas", "America/Chicago"),
    ("US", "hou"): ("Houston", "America/Chicago"),
    ("US", "kan"): ("Kansas City", "America/Chicago"),
    ("US", "stl"): ("St. Louis", "America/Chicago"),
    ("US", "den"): ("Denver", "America/Denver"),
    ("US", "slc"): ("Salt Lake City", "America/Denver"),
    ("US", "phx"): ("Phoenix", "America/Phoenix"),
    ("US", "lax"): ("Los Angeles", "America/Los_Angeles"),
    ("US", "sfo"): ("San Francisco", "America/Los_Angeles"),
    ("US", "sea"): ("Seattle", "America/Los_Angeles"),
    ("US", "las"): ("Las Vegas", "America/Los_Angeles"),
    ("US", "bdn"): ("Bend", "America/Los_Angeles"),
    # Canada
    ("CA", "tor"): ("Toronto", "America/Toronto"),
    ("CA", "mtl"): ("Montreal", "America/Toronto"),
    ("CA", "van"): ("Vancouver", "America/Vancouver"),
    # Australia
    ("AU", "syd"): ("Sydney", "Australia/Sydney"),
    ("AU", "mel"): ("Melbourne", "Australia/Sydney"),
    ("AU", "bne"): ("Brisbane", "Australia/Brisbane"),
    ("AU", "adl"): ("Adelaide", "Australia/Adelaide"),
    ("AU", "per"): ("Perth", "Australia/Perth"),
    # UK & Europe & APAC & MENA
    ("GB", "lon"): ("London", "Europe/London"),
    ("GB", "man"): ("Manchester", "Europe/London"),
    ("GB", "gla"): ("Glasgow", "Europe/London"),
    ("GB", "edi"): ("Edinburgh", "Europe/London"),
    ("DE", "fra"): ("Frankfurt", "Europe/Berlin"),
    ("DE", "ber"): ("Berlin", "Europe/Berlin"),
    ("DE", "muc"): ("Munich", "Europe/Berlin"),
    ("SG", "sin"): ("Singapore", "Asia/Singapore"),
    ("JP", "tok"): ("Tokyo", "Asia/Tokyo"),
    ("NL", "ams"): ("Amsterdam", "Europe/Amsterdam"),
    ("FR", "par"): ("Paris", "Europe/Paris"),
    ("CH", "zur"): ("Zurich", "Europe/Zurich"),
    ("AE", "dxb"): ("Dubai", "Asia/Dubai"),
}

_WG_COUNTRY_MAP: dict[str, tuple[str, str]] = {
    "IN": ("India", "Asia/Kolkata"),
    "GB": ("United Kingdom", "Europe/London"),
    "DE": ("Germany", "Europe/Berlin"),
    "FR": ("France", "Europe/Paris"),
    "NL": ("Netherlands", "Europe/Amsterdam"),
    "CH": ("Switzerland", "Europe/Zurich"),
    "AT": ("Austria", "Europe/Vienna"),
    "ES": ("Spain", "Europe/Madrid"),
    "IT": ("Italy", "Europe/Rome"),
    "SE": ("Sweden", "Europe/Stockholm"),
    "NO": ("Norway", "Europe/Oslo"),
    "DK": ("Denmark", "Europe/Copenhagen"),
    "FI": ("Finland", "Europe/Helsinki"),
    "IE": ("Ireland", "Europe/Dublin"),
    "PL": ("Poland", "Europe/Warsaw"),
    "PT": ("Portugal", "Europe/Lisbon"),
    "BE": ("Belgium", "Europe/Brussels"),
    "CZ": ("Czechia", "Europe/Prague"),
    "SG": ("Singapore", "Asia/Singapore"),
    "JP": ("Japan", "Asia/Tokyo"),
    "KR": ("South Korea", "Asia/Seoul"),
    "HK": ("Hong Kong", "Asia/Hong_Kong"),
    "TW": ("Taiwan", "Asia/Taipei"),
    "AE": ("UAE", "Asia/Dubai"),
    "TR": ("Turkey", "Europe/Istanbul"),
    "NZ": ("New Zealand", "Pacific/Auckland"),
    "ZA": ("South Africa", "Africa/Johannesburg"),
    "TH": ("Thailand", "Asia/Bangkok"),
    "MY": ("Malaysia", "Asia/Kuala_Lumpur"),
    "ID": ("Indonesia", "Asia/Jakarta"),
    "PH": ("Philippines", "Asia/Manila"),
    "VN": ("Vietnam", "Asia/Ho_Chi_Minh"),
    "MX": ("Mexico", "America/Mexico_City"),
    "BR": ("Brazil", "America/Sao_Paulo"),
    "AR": ("Argentina", "America/Argentina/Buenos_Aires"),
    "IL": ("Israel", "Asia/Jerusalem"),
    "RO": ("Romania", "Europe/Bucharest"),
    "GR": ("Greece", "Europe/Athens"),
    "US": ("United States", "America/New_York"),
    "CA": ("Canada", "America/Toronto"),
    "AU": ("Australia", "Australia/Sydney"),
}

_COUNTRY_LANG_MAP: dict[str, list[str]] = {
    "IN": ["en-IN", "en-US", "en"],
    "GB": ["en-GB", "en-US", "en"],
    "US": ["en-US", "en"],
    "CA": ["en-CA", "en-US", "en"],
    "AU": ["en-AU", "en-US", "en"],
    "NZ": ["en-NZ", "en-US", "en"],
    "SG": ["en-SG", "en-US", "en"],
    "IE": ["en-IE", "en-US", "en"],
    "DE": ["de-DE", "en-US", "en"],
    "AT": ["de-AT", "en-US", "en"],
    "CH": ["de-CH", "en-US", "en"],
    "FR": ["fr-FR", "en-US", "en"],
    "NL": ["nl-NL", "en-US", "en"],
    "ES": ["es-ES", "en-US", "en"],
    "IT": ["it-IT", "en-US", "en"],
    "JP": ["ja-JP", "en-US", "en"],
    "KR": ["ko-KR", "en-US", "en"],
    "BR": ["pt-BR", "en-US", "en"],
    "AE": ["en-AE", "ar-AE", "en-US", "en"],
}


def sanitize_wg_profile_name(raw_name: str) -> str:
    """Sanitize WireGuard profile name into a valid Linux ifname (<= 15 chars)."""
    name = raw_name.strip().replace("\\", "/").rsplit("/", 1)[-1]
    if name.lower().endswith(".conf"):
        name = name[:-5]
    orig_lower = name.lower()
    slug = re.sub(r"[^a-z0-9_-]+", "-", orig_lower).strip("-_")
    if not slug or slug in _RESERVED_WG_NAMES:
        raise ValueError(f"Invalid WireGuard profile name: {raw_name}")
    if len(slug) > 15:
        prefix = slug[:10].rstrip("-_") or "wg"
        digest = hashlib.sha256(orig_lower.encode("utf-8")).hexdigest()[:4]
        slug = f"{prefix}-{digest}"[:15].rstrip("-_")
    return slug


DEFAULT_WG_MTU = 1280
MIN_WG_MTU = 1200
MAX_WG_MTU = 1420


def validate_vpn_mtu(value: str) -> str:
    v = (value or "").strip().lower()
    if v in ("", "auto", "default"):
        return str(DEFAULT_WG_MTU)
    if not v.isdigit():
        raise ValueError(f"Invalid WireGuard MTU (expected integer {MIN_WG_MTU}-{MAX_WG_MTU}): {value}")
    num = int(v)
    if not (MIN_WG_MTU <= num <= MAX_WG_MTU):
        raise ValueError(f"WireGuard MTU out of range ({MIN_WG_MTU}-{MAX_WG_MTU}): {num}")
    return str(num)


def validate_vpn_profile(value: str) -> str:
    v = value.strip().lower()
    if v in ("", "off", "none", "0"):
        return "off"
    if v == "auto":
        return "auto"
    return sanitize_wg_profile_name(value)


def validate_bool_flag(value: str) -> str:
    v = value.strip().lower()
    if v in ("1", "true", "yes", "on"):
        return "1"
    if v in ("0", "false", "no", "off"):
        return "0"
    raise ValueError(f"Invalid boolean flag: {value}")


def _strip_wg_comment(val: str) -> str:
    for idx, ch in enumerate(val):
        if ch in ("#", ";") and (idx == 0 or val[idx - 1].isspace()):
            return val[:idx].strip()
    return val.strip()


def parse_wireguard_conf(text: str, default_mtu: int = DEFAULT_WG_MTU) -> dict:
    """Parse and validate a standard WireGuard client .conf file."""
    eff_default_mtu = (
        int(default_mtu)
        if isinstance(default_mtu, int) and MIN_WG_MTU <= default_mtu <= MAX_WG_MTU
        else DEFAULT_WG_MTU
    )
    cleaned = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    section = ""
    peer_seen = 0
    iface: dict[str, str] = {}
    peer: dict[str, str] = {}

    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            sec_name = line[1:-1].strip().lower()
            if sec_name == "interface":
                section = "interface"
            elif sec_name == "peer":
                peer_seen += 1
                section = "peer" if peer_seen == 1 else "peer_extra"
            else:
                section = ""
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key_l = key.strip().lower()
        val_c = _strip_wg_comment(val.strip())
        if any(c in val_c for c in ("\n", "\r", "\x00")):
            raise ValueError(f"Invalid control character in WireGuard field: {key.strip()}")
        if section == "interface":
            iface[key_l] = val_c
        elif section == "peer":
            peer[key_l] = val_c

    private_key = iface.get("privatekey", "").strip()
    address = iface.get("address", "").strip()
    public_key = peer.get("publickey", "").strip()
    endpoint = peer.get("endpoint", "").strip()

    if not private_key or not address or not public_key or not endpoint:
        raise ValueError("Missing required WireGuard fields (PrivateKey, Address, PublicKey, Endpoint)")

    m_v6 = re.fullmatch(r"\[([^\]]+)\]:(\d+)", endpoint)
    if m_v6:
        endpoint_host, port_str = m_v6.group(1).strip(), m_v6.group(2)
    elif ":" in endpoint:
        endpoint_host, port_str = endpoint.rsplit(":", 1)
        endpoint_host = endpoint_host.strip()
        port_str = port_str.strip()
    else:
        raise ValueError(f"Invalid WireGuard Endpoint (expected host:port): {endpoint}")

    if not endpoint_host or any(ch.isspace() for ch in endpoint_host) or not port_str.isdigit():
        raise ValueError(f"Invalid WireGuard Endpoint: {endpoint}")
    endpoint_port = int(port_str)
    if not (1 <= endpoint_port <= 65535):
        raise ValueError(f"Invalid WireGuard Endpoint port: {port_str}")

    raw_dns = iface.get("dns", "").strip()
    dns_list = [d.strip() for d in raw_dns.split(",") if d.strip()] if raw_dns else []
    raw_mtu = iface.get("mtu", "").strip()
    if raw_mtu.isdigit():
        mtu = str(max(MIN_WG_MTU, min(MAX_WG_MTU, int(raw_mtu))))
    else:
        mtu = str(eff_default_mtu)
    listen_port = iface.get("listenport", "").strip()
    if listen_port and not listen_port.isdigit():
        listen_port = ""

    preshared_key = peer.get("presharedkey", "").strip()
    allowed_ips = peer.get("allowedips", "").strip() or "0.0.0.0/0"
    keepalive = peer.get("persistentkeepalive", "").strip()
    if not keepalive or not keepalive.isdigit():
        keepalive = "25"

    has_ipv6 = (":" in address) or ("::/0" in allowed_ips)

    lines = [
        "[Interface]",
        f"PrivateKey = {private_key}",
        f"Address = {address}",
    ]
    if listen_port:
        lines.append(f"ListenPort = {listen_port}")
    lines.append(f"MTU = {mtu}")
    if dns_list:
        lines.append(f"DNS = {', '.join(dns_list)}")
    lines += [
        "",
        "[Peer]",
        f"PublicKey = {public_key}",
    ]
    if preshared_key:
        lines.append(f"PresharedKey = {preshared_key}")
    lines += [
        f"AllowedIPs = {allowed_ips}",
        f"Endpoint = {endpoint}",
        f"PersistentKeepalive = {keepalive}",
        "",
    ]

    return {
        "private_key": private_key,
        "address": address,
        "dns": dns_list,
        "mtu": mtu,
        "listen_port": listen_port,
        "public_key": public_key,
        "allowed_ips": allowed_ips,
        "endpoint": endpoint,
        "endpoint_host": endpoint_host,
        "endpoint_port": endpoint_port,
        "persistent_keepalive": keepalive,
        "has_ipv6": has_ipv6,
        "sanitized_conf": "\n".join(lines),
    }


def country_languages(country_code: str) -> list[str]:
    cc = country_code.strip().upper()
    if cc == "UK":
        cc = "GB"
    if not cc:
        return []
    return list(_COUNTRY_LANG_MAP.get(cc, ["en-US", "en"]))


def infer_vpn_region(profile_name: str, endpoint_host: str = "") -> dict:
    """Infer country, city, timezone, and languages from endpoint hostname or profile name."""
    candidates: list[str] = []
    if endpoint_host:
        first_label = endpoint_host.strip().lower().split(".", 1)[0]
        if first_label:
            candidates.append(first_label)
    if profile_name:
        candidates.append(profile_name.strip().lower().removesuffix(".conf"))

    cc = ""
    city = ""
    tz = ""

    for token in candidates:
        parts = [p for p in re.split(r"[-_]+", token) if p]
        if not parts:
            continue
        raw_cc = parts[0].upper()
        norm_cc = "GB" if raw_cc == "UK" else raw_cc
        if len(norm_cc) != 2 or not norm_cc.isalpha():
            continue

        if len(parts) >= 2:
            city_code = parts[1].lower()
            hit = _WG_CITY_MAP.get((norm_cc, city_code))
            if hit:
                cc = norm_cc
                city, tz = hit
                break
        if norm_cc in _WG_COUNTRY_MAP:
            cc = norm_cc
            _, tz = _WG_COUNTRY_MAP[norm_cc]
            break

    country_name = _WG_COUNTRY_MAP.get(cc, (cc, ""))[0] if cc else ""
    if country_name and city:
        label = f"{country_name} ({city})"
    elif country_name:
        label = country_name
    elif city:
        label = city
    else:
        label = ""

    return {
        "country": cc,
        "city": city,
        "label": label,
        "timezone": tz,
        "languages": country_languages(cc),
    }

