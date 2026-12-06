#!/usr/bin/env python3
"""Offline unit tests for pi_stream config parsing, BLE protocol, and control helpers."""

import pathlib
import sys
import unittest

PI_STREAM_PY = pathlib.Path(__file__).resolve().parents[1] / "overlay" / "usr" / "share" / "pi-stream"
sys.path.insert(0, str(PI_STREAM_PY))

import ble_prov  # noqa: E402
import config_util  # noqa: E402
import control_server  # noqa: E402


class TestConfigUtil(unittest.TestCase):
    def test_parse_stream_conf_crlf_and_comments(self) -> None:
        raw = (
            "# Header comment\r\n"
            "BROWSER=chrome          # chrome or chromium\r\n"
            "WIFI_SSID=My Home WiFi\r\n"
            'WIFI_PASS="sec#ret$123"\r\n'
            "DISPLAY_MODE=1920x1080@60 # 1080p60\r\n"
            "ENABLE_SSH=1\r\n"
        )
        parsed = config_util.parse_stream_conf(raw)
        self.assertEqual(parsed["BROWSER"], "chrome")
        self.assertEqual(parsed["WIFI_SSID"], "My Home WiFi")
        self.assertEqual(parsed["WIFI_PASS"], "sec#ret$123")
        self.assertEqual(parsed["DISPLAY_MODE"], "1920x1080@60")
        self.assertEqual(parsed["ENABLE_SSH"], "1")

    def test_parse_wifi_conf(self) -> None:
        raw = (
            "country=IN\r\n"
            "network={\r\n"
            '\tssid="LivingRoom5G"\r\n'
            '\tpsk="stream#pass"\r\n'
            "}\r\n"
        )
        ssid, psk, country = config_util.parse_wifi_conf(raw)
        self.assertEqual((ssid, psk, country), ("LivingRoom5G", "stream#pass", "IN"))

    def test_validators(self) -> None:
        self.assertEqual(config_util.validate_browser("CHROME"), "chrome")
        self.assertEqual(config_util.validate_browser("chromium"), "chromium")
        with self.assertRaises(ValueError):
            config_util.validate_browser("firefox")

        self.assertEqual(config_util.validate_display_mode("1920x1080@60"), "1920x1080@60")
        self.assertEqual(config_util.validate_display_mode("auto"), "auto")
        with self.assertRaises(ValueError):
            config_util.validate_display_mode("badmode;rm -rf /")

        self.assertEqual(config_util.validate_mac("aa:bb:cc:11:22:33"), "AA:BB:CC:11:22:33")
        with self.assertRaises(ValueError):
            config_util.validate_mac("not-a-mac")

    def test_decode_throttled(self) -> None:
        ok = config_util.decode_throttled("throttled=0x0")
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["active"], [])
        self.assertEqual(ok["history"], [])

        warn = config_util.decode_throttled("throttled=0x50005")
        self.assertFalse(warn["ok"])
        active_codes = {item["code"] for item in warn["active"]}
        history_codes = {item["code"] for item in warn["history"]}
        self.assertEqual(active_codes, {"undervoltage_now", "throttled_now"})
        self.assertEqual(history_codes, {"undervoltage_past", "throttled_past"})

    def test_classify_bt_icon(self) -> None:
        self.assertEqual(config_util.classify_bt_icon("input-keyboard"), "keyboard")
        self.assertEqual(config_util.classify_bt_icon("input-mouse"), "mouse")
        self.assertEqual(config_util.classify_bt_icon("audio-headphones"), "audio")
        self.assertEqual(
            config_util.classify_bt_icon("", ["0000110b-0000-1000-8000-00805f9b34fb"]),
            "audio",
        )
        self.assertEqual(
            config_util.classify_bt_icon("", ["00001812-0000-1000-8000-00805f9b34fb"]),
            "keyboard",
        )


class TestBleProvParser(unittest.TestCase):
    def test_single_chunk_credentials(self) -> None:
        p = ble_prov.BleProvParser()
        self.assertIsNone(p.feed_wifi_chunk(b"S:HomeNet"))
        self.assertIsNone(p.feed_wifi_chunk(b"P:Pass1234"))
        self.assertEqual(p.feed_wifi_chunk(b"SAVE"), "SAVE")
        self.assertEqual(p.ssid, "HomeNet")
        self.assertEqual(p.password, "Pass1234")

    def test_multi_chunk_long_credentials(self) -> None:
        p = ble_prov.BleProvParser()
        long_ssid = "VeryLongStreamingRouterSSID_5GHz"
        long_pass = "SuperSecretLongWiFiPassword!2026"
        for msg in (f"S:{long_ssid}", f"P:{long_pass}"):
            raw = msg.encode("utf-8")
            for i in range(0, len(raw), 20):
                self.assertIsNone(p.feed_wifi_chunk(raw[i : i + 20]))
        self.assertEqual(p.feed_wifi_chunk(b"SAVE"), "SAVE")
        self.assertEqual(p.ssid, long_ssid)
        self.assertEqual(p.password, long_pass)

    def test_open_wifi_clears_previous_password(self) -> None:
        p = ble_prov.BleProvParser()
        p.feed_wifi_chunk(b"S:OldNet")
        p.feed_wifi_chunk(b"P:OldPass")
        p.feed_wifi_chunk(b"SAVE")
        p.feed_wifi_chunk(b"S:OpenCafe")
        self.assertEqual(p.feed_wifi_chunk(b"SAVE"), "SAVE")
        self.assertEqual(p.ssid, "OpenCafe")
        self.assertEqual(p.password, "")

    def test_loc_json_reassembly(self) -> None:
        p = ble_prov.BleProvParser()
        self.assertFalse(p.feed_loc_chunk(b'{"name":"LivingRoom"'))
        self.assertTrue(p.feed_loc_chunk(b',"lat":48.13,"lon":11.58}'))
        self.assertIn("LivingRoom", p.loc_json)


class TestControlServerParsers(unittest.TestCase):
    def test_parse_wpctl_sinks(self) -> None:
        sample = """
PipeWire 'pipewire-0' [1.2.4, media@pi4-stream, cookie:1234]
 └─ Clients:
Audio
 ├─ Devices:
 │      39. Built-in Audio Stereo
 ├─ Sinks:
 │  *   45. Built-in Audio Stereo (HDMI 0)     [vol: 0.85]
 │      48. WH-1000XM5                         [vol: 0.60 MUTED]
 ├─ Sources:
"""
        sinks = control_server.parse_wpctl_sinks(sample)
        self.assertEqual(len(sinks), 2)
        self.assertEqual(sinks[0]["id"], 45)
        self.assertTrue(sinks[0]["default"])
        self.assertEqual(sinks[0]["volume"], 85)
        self.assertFalse(sinks[0]["muted"])
        self.assertEqual(sinks[1]["id"], 48)
        self.assertFalse(sinks[1]["default"])
        self.assertEqual(sinks[1]["volume"], 60)
        self.assertTrue(sinks[1]["muted"])

    def test_split_nmcli_terse(self) -> None:
        line = r"*:My\:Home\\WiFi:82:WPA2"
        cols = control_server._split_nmcli_terse(line)
        self.assertEqual(cols, ["*", r"My:Home\WiFi", "82", "WPA2"])


if __name__ == "__main__":
    unittest.main()
