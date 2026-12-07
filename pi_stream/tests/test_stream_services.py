#!/usr/bin/env python3
"""Offline unit tests for pi_stream config parsing, BLE protocol, VPN, and control helpers."""

import pathlib
import sys
import tempfile
import unittest

PI_STREAM_PY = pathlib.Path(__file__).resolve().parents[1] / "overlay" / "usr" / "share" / "pi-stream"
sys.path.insert(0, str(PI_STREAM_PY))

import ble_prov  # noqa: E402
import config_util  # noqa: E402
import control_server  # noqa: E402
import vpn_manager  # noqa: E402


class TestConfigUtil(unittest.TestCase):
    def test_parse_stream_conf_crlf_and_comments(self) -> None:
        raw = (
            "# Header comment\r\n"
            "BROWSER=chrome          # chrome or chromium\r\n"
            "WIFI_SSID=My Home WiFi\r\n"
            'WIFI_PASS="sec#ret$123"\r\n'
            "VPN_PROFILE=in-mum\r\n"
            "VPN_SYNC_TIMEZONE=1\r\n"
            "AUDIO_OUTPUT=bluetooth\r\n"
            "DISPLAY_MODE=1920x1080@60 # 1080p60\r\n"
            "ENABLE_SSH=1\r\n"
        )
        parsed = config_util.parse_stream_conf(raw)
        self.assertEqual(parsed["BROWSER"], "chrome")
        self.assertEqual(parsed["WIFI_SSID"], "My Home WiFi")
        self.assertEqual(parsed["WIFI_PASS"], "sec#ret$123")
        self.assertEqual(parsed["VPN_PROFILE"], "in-mum")
        self.assertEqual(parsed["VPN_SYNC_TIMEZONE"], "1")
        self.assertEqual(parsed["AUDIO_OUTPUT"], "bluetooth")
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

        self.assertEqual(config_util.validate_audio_output("BT"), "bluetooth")
        self.assertEqual(config_util.validate_audio_output("HDMI"), "hdmi")
        self.assertEqual(config_util.validate_audio_output("hdmi1"), "hdmi1")
        with self.assertRaises(ValueError):
            config_util.validate_audio_output("spdif")

        self.assertEqual(config_util.validate_bool_flag("yes"), "1")
        self.assertEqual(config_util.validate_bool_flag("0"), "0")
        with self.assertRaises(ValueError):
            config_util.validate_bool_flag("maybe")

    def test_wg_profile_name_and_vpn_validator(self) -> None:
        self.assertEqual(config_util.sanitize_wg_profile_name("in-mum.conf"), "in-mum")
        self.assertEqual(config_util.sanitize_wg_profile_name(r"C:\Temp\IN-DEL.CONF"), "in-del")
        long_slug = config_util.sanitize_wg_profile_name("my_super_long_wireguard_profile_name.conf")
        self.assertLessEqual(len(long_slug), 15)
        self.assertEqual(config_util.validate_vpn_profile(""), "off")
        self.assertEqual(config_util.validate_vpn_profile("OFF"), "off")
        self.assertEqual(config_util.validate_vpn_profile("auto"), "auto")
        self.assertEqual(config_util.validate_vpn_profile("in-del.conf"), "in-del")
        with self.assertRaises(ValueError):
            config_util.sanitize_wg_profile_name("wlan0.conf")

    def test_validate_vpn_mtu(self) -> None:
        self.assertEqual(config_util.validate_vpn_mtu(""), "1280")
        self.assertEqual(config_util.validate_vpn_mtu("auto"), "1280")
        self.assertEqual(config_util.validate_vpn_mtu("1280"), "1280")
        self.assertEqual(config_util.validate_vpn_mtu("1380"), "1380")
        for bad in ("500", "1500", "abc"):
            with self.assertRaises(ValueError):
                config_util.validate_vpn_mtu(bad)

    def test_parse_wireguard_conf(self) -> None:
        dummy_wg = (
            "\ufeff[Interface]\r\n"
            "PrivateKey = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\r\n"
            "Address = 10.14.0.2/16\r\n"
            "DNS = 162.252.172.57, 149.154.159.92\r\n"
            "PostUp = echo should_strip\r\n"
            "Table = off\r\n"
            "\r\n"
            "[Peer]\r\n"
            "PublicKey = BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB=\r\n"
            "AllowedIPs = 0.0.0.0/0\r\n"
            "Endpoint = in-mum.prod.surfshark.com:51820\r\n"
        )
        parsed = config_util.parse_wireguard_conf(dummy_wg)
        self.assertEqual(parsed["endpoint_host"], "in-mum.prod.surfshark.com")
        self.assertEqual(parsed["endpoint_port"], 51820)
        self.assertEqual(parsed["dns"], ["162.252.172.57", "149.154.159.92"])
        self.assertEqual(parsed["mtu"], "1280")
        self.assertEqual(parsed["persistent_keepalive"], "25")
        self.assertFalse(parsed["has_ipv6"])
        self.assertNotIn("PostUp", parsed["sanitized_conf"])
        self.assertNotIn("Table", parsed["sanitized_conf"])
        self.assertIn("MTU = 1280", parsed["sanitized_conf"])
        self.assertIn("PersistentKeepalive = 25", parsed["sanitized_conf"])

        explicit_mtu = config_util.parse_wireguard_conf(
            dummy_wg.replace("Address = 10.14.0.2/16", "Address = 10.14.0.2/16\r\nMTU = 1360")
        )
        self.assertEqual(explicit_mtu["mtu"], "1360")
        self.assertIn("MTU = 1360", explicit_mtu["sanitized_conf"])

        clamped_hi = config_util.parse_wireguard_conf(
            dummy_wg.replace("Address = 10.14.0.2/16", "Address = 10.14.0.2/16\r\nMTU = 1500")
        )
        self.assertEqual(clamped_hi["mtu"], "1420")

        with self.assertRaises(ValueError):
            config_util.parse_wireguard_conf("WIFI_SSID=Test\nWIFI_PASS=12345678\n")

    def test_infer_vpn_region(self) -> None:
        mum = config_util.infer_vpn_region("in-mum", "in-mum.prod.surfshark.com")
        self.assertEqual(mum["country"], "IN")
        self.assertEqual(mum["city"], "Mumbai")
        self.assertEqual(mum["timezone"], "Asia/Kolkata")
        self.assertEqual(mum["languages"], ["en-IN", "en-US", "en"])

        del_r = config_util.infer_vpn_region("in-del")
        self.assertEqual(del_r["city"], "Delhi")
        self.assertEqual(del_r["timezone"], "Asia/Kolkata")

        custom = config_util.infer_vpn_region("home_tv", "uk-lon.prod.surfshark.com")
        self.assertEqual(custom["country"], "GB")
        self.assertEqual(custom["city"], "London")
        self.assertEqual(custom["timezone"], "Europe/London")

        us_w = config_util.infer_vpn_region("us-lax")
        self.assertEqual(us_w["timezone"], "America/Los_Angeles")

    def test_classify_audio_sink(self) -> None:
        self.assertEqual(
            config_util.classify_audio_sink("WH-1000XM5 Headphones", "bluez_output.AA_BB_CC.1"),
            ("bluetooth", "bluetooth"),
        )
        self.assertEqual(
            config_util.classify_audio_sink(
                "Built-in Audio Digital Stereo (IEC958)",
                "alsa_output.platform-fef00700.hdmi.iec958-stereo",
            ),
            ("hdmi0", "hdmi"),
        )
        self.assertEqual(
            config_util.classify_audio_sink(
                "Built-in Audio Digital Stereo",
                "alsa_output.platform-fef05700.hdmi.iec958-stereo",
            ),
            ("hdmi1", "hdmi"),
        )
        self.assertEqual(
            config_util.classify_audio_sink(
                "Built-in Audio Stereo",
                "alsa_output.platform-bcm2835_audio.stereo-fallback",
            ),
            ("jack", "jack"),
        )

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
 │      48. WH-1000XM5 Headphones              [vol: 0.60 MUTED]
 ├─ Sources:
"""
        names_sample = """
Audio
 ├─ Sinks:
 │  *   45. alsa_output.platform-fef00700.hdmi.iec958-stereo [vol: 0.85]
 │      48. bluez_output.AA_BB_CC.1            [vol: 0.60 MUTED]
 ├─ Sources:
"""
        sinks = control_server.parse_wpctl_sinks(sample, names_sample)
        self.assertEqual(len(sinks), 2)
        self.assertEqual(sinks[0]["id"], 45)
        self.assertTrue(sinks[0]["default"])
        self.assertEqual(sinks[0]["volume"], 85)
        self.assertFalse(sinks[0]["muted"])
        self.assertEqual(sinks[0]["kind"], "hdmi0")
        self.assertEqual(sinks[0]["category"], "hdmi")

        self.assertEqual(sinks[1]["id"], 48)
        self.assertFalse(sinks[1]["default"])
        self.assertEqual(sinks[1]["volume"], 60)
        self.assertTrue(sinks[1]["muted"])
        self.assertEqual(sinks[1]["kind"], "bluetooth")
        self.assertEqual(sinks[1]["category"], "bluetooth")

    def test_split_nmcli_terse(self) -> None:
        line = r"*:My\:Home\\WiFi:82:WPA2"
        cols = control_server._split_nmcli_terse(line)
        self.assertEqual(cols, ["*", r"My:Home\WiFi", "82", "WPA2"])

    def test_dual_stack_server_bind(self) -> None:
        import socket

        srv = control_server.create_control_server(0)
        try:
            self.assertGreater(srv.server_port, 0)
            with socket.create_connection(("127.0.0.1", srv.server_port), timeout=2):
                pass
        finally:
            srv.server_close()


class TestVpnManager(unittest.TestCase):
    def test_parse_wg_dump(self) -> None:
        dump = (
            "privkey\tpubkey\t51820\toff\n"
            "srvpub\t(none)\t203.0.113.10:51820\t0.0.0.0/0\t1700000123\t1048576\t262144\t25\n"
        )
        parsed = vpn_manager.parse_wg_dump(dump)
        self.assertEqual(parsed["endpoint"], "203.0.113.10:51820")
        self.assertEqual(parsed["latest_handshake"], 1700000123)
        self.assertEqual(parsed["rx_bytes"], 1048576)
        self.assertEqual(parsed["tx_bytes"], 262144)

    def test_has_ipv6_unreachable_route(self) -> None:
        self.assertTrue(
            vpn_manager.has_ipv6_unreachable_route(
                "unreachable 2000::/3 dev lo proto static metric 1 pref medium\n"
            )
        )
        self.assertTrue(
            vpn_manager.has_ipv6_unreachable_route(
                "2000::/3 dev lo proto static metric 1 pref medium\n"
            )
        )
        self.assertFalse(vpn_manager.has_ipv6_unreachable_route(""))
        self.assertFalse(
            vpn_manager.has_ipv6_unreachable_route(
                "unreachable fe80::/64 dev lo proto kernel metric 256\n"
            )
        )

    def test_parse_resolv_conf_nameservers(self) -> None:
        sample = (
            "# Generated by NetworkManager\n"
            "nameserver 162.252.172.57\n"
            "nameserver 149.154.159.92\n"
            "nameserver 162.252.172.57\n"
        )
        self.assertEqual(
            vpn_manager.parse_resolv_conf_nameservers(sample),
            ["162.252.172.57", "149.154.159.92"],
        )

    def test_build_browser_vpn_policy(self) -> None:
        pol = vpn_manager.build_browser_vpn_policy(["en-IN", "en-US", "en"])
        self.assertEqual(pol["DefaultGeolocationSetting"], 2)
        self.assertEqual(pol["WebRtcIPHandling"], "default_public_interface_only")
        self.assertEqual(pol["DnsOverHttpsMode"], "off")
        self.assertEqual(pol["ForcedLanguages"], ["en-IN", "en-US", "en"])

        pol_no_lang = vpn_manager.build_browser_vpn_policy(None)
        self.assertNotIn("ForcedLanguages", pol_no_lang)

    def test_discover_conf_files_ignores_stream_conf(self) -> None:
        sample_wg = (
            "[Interface]\n"
            "PrivateKey = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\n"
            "Address = 10.14.0.2/16\n"
            "[Peer]\n"
            "PublicKey = BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB=\n"
            "Endpoint = {host}:51820\n"
            "AllowedIPs = 0.0.0.0/0\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            boot_dir = root / "boot"
            boot_wg = boot_dir / "wireguard"
            local_wg = root / "local_wg"
            boot_wg.mkdir(parents=True)
            local_wg.mkdir(parents=True)

            (boot_dir / "stream.conf").write_text("WIFI_SSID=Test\n", encoding="utf-8")
            (boot_dir / "wifi.conf").write_text('ssid="Test"\n', encoding="utf-8")
            (boot_wg / "in-mum.conf").write_text(
                sample_wg.format(host="in-mum.prod.surfshark.com"), encoding="utf-8"
            )
            (local_wg / "in-del.conf").write_text(
                sample_wg.format(host="in-del.prod.surfshark.com"), encoding="utf-8"
            )

            found = vpn_manager.discover_conf_files(boot_wg, boot_dir, local_wg)
            self.assertEqual(sorted(found.keys()), ["in-del", "in-mum"])
            self.assertEqual(found["in-mum"]["source"], "boot")
            self.assertEqual(found["in-mum"]["region"]["timezone"], "Asia/Kolkata")
            self.assertEqual(found["in-mum"]["parsed"]["mtu"], "1280")
            self.assertEqual(found["in-del"]["source"], "uploaded")


if __name__ == "__main__":
    unittest.main()
