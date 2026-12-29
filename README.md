# Raspberry Pi Images (`pi_cam`, `pi_gateway` & `pi_stream`)

This repository contains three independent Raspberry Pi image families:
- **Pi Zero 2 W Camera & Pan-Tilt Appliance (`pi_cam/`):** Lightweight read-only SquashFS Buildroot image for **Raspberry Pi Zero 2 W** with zero-copy DMA-BUF hardware H.264/MJPEG camera streaming (all official CSI sensors auto-detected), jitter-free **dual-channel hardware PWM** pan/tilt servo control, and a **540 KB zero-dependency Rust daemon (`pi-cam-ctrl`)** with embedded Web UI.
- **Buildroot Router / Gateway (`pi_gateway/`):** Lightweight read-only SquashFS images for **Raspberry Pi 4**, **Raspberry Pi 3**, and **Raspberry Pi Zero 2 W**, tuned per board for low-latency **Ethernet-to-Wi-Fi routing**.
- **Raspberry Pi 4 Streaming Browser (`pi_stream/`):** A Debian 13 (Trixie) + Raspberry Pi OS ARM64 appliance booting directly into a full-screen Wayland browser (**Chromium + Widevine CDM** and **Google Chrome ARM64**) for smooth YouTube, Netflix, Prime Video, and JioHotstar playback.

---

## Pi Zero 2 W Camera Streaming & Pan-Tilt (`pi_cam/`)

A minimal, power-cut-safe Buildroot (`2025.11.x`, Linux 6.12 `arm64`, RO SquashFS ZSTD) appliance tuned for the Pi Zero 2 W's 512 MB RAM and hardware video pipeline:

- **Zero-Copy Hardware Camera Pipeline:** Uses `libcamera` (`rpicam-vid`) with `vc4-kms-v3d,cma-128`, `bcm2835-unicam` → `bcm2835-isp` → `bcm2835-codec` (hardware H.264 & MJPEG via DMA-BUF CMA heaps) and `camera_auto_detect=1` with all common Raspberry Pi CSI sensors enabled (`OV5647` v1, `IMX219` v2, `IMX708` v3, `IMX477` HQ, `IMX296` GS, `IMX258`, `IMX290`, `IMX519`).
- **Dual Streaming Modes (Switchable Live in Web UI or `DATA/cam.conf`):**
  - **Mode A (Default — `STREAM_MODE=webrtc`):** Hardware H.264 pushed directly by Rust (`RFC 6184` RTP-over-RTSP) to local **MediaMTX** for sub-250 ms **WebRTC (WHEP)** (`http://<ip>:8889/cam/whep`), **RTSP** (`rtsp://<ip>:8554/cam` for VLC / Home Assistant / Frigate), and **LL-HLS** (`http://<ip>:8888/cam`).
  - **Mode B (`STREAM_MODE=mjpeg`):** Pure-Rust zero-copy hardware **MJPEG** fanout over HTTP (`http://<ip>/stream.mjpeg` + `/snapshot.jpg`).
- **Jitter-Free 2-Servo Hardware PWM Pan/Tilt:** Uses Pi Zero 2 W's two hardware PWM channels (`dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4`) — **GPIO 12 (Pin 32) = Pan**, **GPIO 13 (Pin 33) = Tilt** — driven directly via `/sys/class/pwm/pwmchip0/pwm{0,1}` by `pi-cam-ctrl`'s 50 Hz trapezoidal velocity/acceleration motion engine with soft limits, idle auto-detach, jog watchdog, and named presets.
- **Dual Networking (`NET_MODE=auto|client|ap`):** Connects to your Wi-Fi (`WIFI_SSID`/`WIFI_PASS` in `DATA/cam.conf`, `wifi.conf`, or optional BLE provisioning), and automatically falls back to standalone AP mode (`PiZero-Cam` / `picam1234` at `http://192.168.60.1/`) if Wi-Fi is unavailable.
- **Local Build & Test:**
  ```bash
  ./scripts/build_pi_cam.sh --test-rust
  ```
  Or download `pi0-cam-sdcard.img.xz` from the **Buildroot Pi Zero 2W Camera Image Build** GitHub Actions workflow.

### Hardware Setup
Full BOM, verified pinout, solder close-ups, and power architecture notes: [docs/PI_CAM_HARDWARE.md](docs/PI_CAM_HARDWARE.md).

Pi Zero 2 W with `OV5647` Rev 1.3 camera, dual SG90 pan/tilt servos on GPIO 12/13 (Pins 32/33), `LD3007MS` 5 V cooling fan on Pins 4/6, and parallel USB-A 5 V power tap soldered to the underside test pads.

| Top View | Underside View |
| :---: | :---: |
| ![Pi Zero 2 W Camera Setup — Top View](docs/images/pi_cam_setup_top.jpg) | ![Pi Zero 2 W Camera Setup — Underside View](docs/images/pi_cam_setup_bottom.jpg) |

---

## Raspberry Pi 4 Streaming Browser (`pi_stream/`)

A minimal, performance-tuned Raspberry Pi 4 image built with `mmdebstrap` + `genimage` on `arm64`:
- **Direct Wayland Browser Appliance:** Boots via `greetd` autologin (user `media`) into `labwc` Wayland and a maximized browser landing on the local **Web Control Panel & TV Launcher** (`http://127.0.0.1:8080`).
- **Dual Browser + Widevine DRM Support:** Preinstalls **Raspberry Pi OS patched Chromium** (`libwidevinecdm0`, default — V4L2 H.264 hardware decode and lower thermals) alongside official **Google Chrome ARM64** (built-in Widevine CDM). Switch between them with 1 click in the Web Control Panel or via `stream.conf`.
- **Preinstalled Removable Extensions:** Automatically provisions `enhanced-h264ify`, `uBlock Origin Lite`, `SponsorBlock`, and `Surfshark VPN` for both browsers via external extension JSONs (can be disabled/removed anytime).
- **Anti-Freeze Performance Tuning:** `vc4-kms-v3d,cma-512` DMA buffer allocation, `arm_boost=1`, zram LZ4 swap, `earlyoom`, volatile `journald`, and disabled Wi-Fi power saving.
- **Minimal Flash Image with Auto-Expand:** Builds the smallest possible ext4 partition dynamically; on first boot `pi-stream-resize.service` expands Partition 2 and resizes ext4 online (`growpart` + `resize2fs`) to fill any SD card or USB drive (>= 4 GB).

### 1. Download or Build `pi_stream`
- **GitHub Actions (Recommended):** Download `pi4-stream-sdcard.img.xz` and `.sha256` from the latest **Pi 4 Streaming Browser Image Build** workflow artifact (`pi4-stream-sdcard-image`), then flash using Raspberry Pi Imager, Etcher, or `dd`.
- **Local Build (`arm64` host or `x86_64` with `qemu-user-static`):**
  ```bash
  sudo ./scripts/build_pi_stream.sh --browser both   # Options: both | chromium | chrome
  ```
  Outputs are written to `output/pi4-stream/images/pi4-stream-sdcard.img` (plus `.img.xz` and `.sha256`).

### 2. Three Ways to Connect Wi-Fi
1. **Boot Partition Config (`PI_BOOT` FAT32):** Before booting, edit `stream.conf` (`WIFI_SSID=...`, `WIFI_PASS=...`, `WIFI_COUNTRY=DE`) or drop a `wifi.conf` (`wpa_supplicant` style `ssid`/`psk`) on Partition 1 (`PI_BOOT`).
2. **Bluetooth BLE Provisioning:** Pair from a browser using the repo's [Web Bluetooth configurator](web/index.html) (device name `PiStream-<id>`). BLE provisioning automatically yields when Wi-Fi is online or manually toggled.
3. **Web Control Panel:** Open `http://127.0.0.1:8080` directly on the Pi (or `http://pi4-stream.local:8080` over IPv4 or IPv6 from another device on the LAN) to scan and join Wi-Fi networks via `nmcli`.

### 3. Bluetooth Peripherals, Audio & Browser Controls
- **Bluetooth Keyboards, Mice & Speakers:** Scan, pair, trust, and connect HID input devices or A2DP audio sinks from the Web Control Panel. A built-in BlueZ pairing agent displays live 6-digit PIN/Passkey confirmation prompts directly in the Web UI when pairing keyboards.
- **Audio Output (HDMI vs Bluetooth):** Switch cleanly between HDMI (`hdmi` / `hdmi0` / `hdmi1`), paired Bluetooth speakers/headphones (`bluetooth`), or analog jack (`jack`) with 1 click on the **Streaming Home** bar or **Audio & Display** tab, or preselect via `AUDIO_OUTPUT=` in `stream.conf` (persisted across reboots).
- **Browser Switching & Diagnostics:** Toggle `Chromium` vs `Google Chrome` in the Web Control Panel (or set `BROWSER=chromium|chrome` in `stream.conf`). Over SSH (`ssh media@pi4-stream.local`, default password `stream`; root `root`), run `stream-status` to inspect temperature, throttling, memory, disk growth, VPN status, active browser, and service health.

### 4. WireGuard VPN & Auto Timezone/Region Sync
- **Drop-In WireGuard `.conf` Profiles:** Place one or more standard WireGuard client files (e.g., Surfshark `in-mum.conf`, `in-del.conf`) in `wireguard/` on `PI_BOOT` (or upload them via the **VPN (WireGuard)** tab in the Web Control Panel).
- **Boot Selection & 1-Click Switching:** Set `VPN_PROFILE=in-mum` (or `in-del`, `auto`, `off`) in `stream.conf` to auto-connect after Wi-Fi comes up, or switch locations anytime in the Web UI. Profiles without an explicit `MTU` default to `1280` (`VPN_MTU=1280` in `stream.conf`) to prevent fragmentation/PMTU blackholes behind DS-Lite, PPPoE, and CGNAT uplinks.
- **Automatic Timezone, Language & Leak Protection (`VPN_SYNC_TIMEZONE=1`):** When active, switches system/browser timezone and regional `Accept-Language` to match the VPN server (e.g., `Asia/Kolkata` for Mumbai/Delhi, restoring `TIMEZONE` when disconnected) and enforces exclusive VPN DNS, IPv6 leak blocking, WebRTC IP restriction, and disabled browser geolocation.

---

# Raspberry Pi Buildroot Router & Gateway Image (`pi_gateway/`)

Lightweight, read-only SquashFS Buildroot images for **Raspberry Pi 4**, **Raspberry Pi 3**, and **Raspberry Pi Zero 2 W**, tuned per board for low-latency **Ethernet-to-Wi-Fi routing**.

Plug an Ethernet cable into the WAN side, power on the Pi, and connect your devices to its Wi-Fi Access Point (`192.168.50.0/24` with NAT, DHCP, and DNS out of the box).

---

## Supported Boards & Hardware Optimizations

| Board | Defconfig | CPU Tuning | Default WAN | Default AP | Hardware Optimizations |
|:------|:----------|:-----------|:------------|:-----------|:-----------------------|
| **Raspberry Pi 4 / 400 / CM4** | `raspberrypi4_64_defconfig` | `cortex-a72` | `eth0` (BCMGENET GbE) | `Pi4-Router` (5 GHz, ch 36) | `arm_boost=1`, `gpu_mem=64`, 8 MB socket buffers, 65k conntrack, SMP RPS, BBR + `fq_codel`, ARM64 NEON AES |
| **Raspberry Pi 3 / 3B+ / CM3** | `raspberrypi3_64_defconfig` | `cortex-a53` | `eth0` (SMSC95xx / LAN78xx) | `Pi3-Router` (2.4 GHz, ch 6) | `dwcotg` USB host mode (no `dwc2`), `gpu_mem=64`, 4 MB socket buffers, 32k conntrack, SMP RPS, BBR + `fq_codel` |
| **Raspberry Pi Zero 2 W** | `raspberrypizero2w_64_defconfig` | `cortex-a53` | `auto` (USB OTG Ethernet) | `PiZero-Router` (2.4 GHz, ch 6) | `dwc2` OTG + built-in USB-Ethernet drivers (`r8152`, `ax88179`, `asix`, `cdc_ether`, `rndis`), `gpu_mem=64`, 512 MB RAM tuning |

> **Note for Pi 3B+:** Pi 3B+ supports 5 GHz Wi-Fi. Set `AP_BAND=5g` and `AP_CHANNEL=36` in `router.conf` on the `DATA` partition (automatic fallback to 2.4 GHz occurs if 5 GHz fails on a 2.4 GHz-only board).

---

## Quick Start

### 1. Get an Image
- **GitHub Actions:** Download `<board>-sdcard-image` from the latest **Buildroot RPi Router Image Build** workflow artifacts (`pi4-sdcard-image`, `pi3-sdcard-image`, or `pi0-sdcard-image`). The downloaded `<board>-sdcard-image.zip` contains a single `<board>-sdcard.img` file (with SHA-256 printed in the workflow Summary).
- **Local Build:**
  ```bash
  # Build a single board (pi4, pi3, or pi0) or all boards
  ./scripts/build_pi_image.sh pi4
  ./scripts/build_pi_image.sh all
  ```
  Outputs are written to `output/<board>/images/sdcard.img` (and `<board>-sdcard.img.xz`).

### 2. Flash & Connect
1. Flash `<board>-sdcard-image.zip` directly in **Raspberry Pi Imager** (**Choose OS -> Use custom**), or unzip `<board>-sdcard.img` and write it with Etcher or `dd` (`dd if=<board>-sdcard.img of=/dev/sdX bs=4M status=progress conv=fsync`).
2. Connect Ethernet to the Pi's Ethernet port (on Pi Zero 2 W, attach a USB-to-Ethernet adapter to the USB data/OTG port).
3. Power on the Pi and wait ~15–20 seconds for boot.
4. Connect a client device to the Wi-Fi Access Point:
   - **SSID:** `Pi4-Router` / `Pi3-Router` / `PiZero-Router`
   - **Password:** `pirouter1234` (change this in `router.conf` on the `DATA` partition!)
   - **Router IP / SSH:** `192.168.50.1` (`ssh root@192.168.50.1`, default password `root`)

---

## Configuration (`router.conf` on `DATA` Partition)

Partition 3 (`DATA`, FAT16, 64 MB) holds `router.conf`, which can be edited directly from any PC or macOS/Linux host (or on Pi Zero 2 W via USB Mass Storage when connected directly to a PC):

```ini
MODE=router             # router (Ethernet->WiFi AP) or client (wpa_supplicant using wifi.conf)
WAN_IFACE=eth0          # eth0 (Pi4/Pi3) or auto (scans eth*/en*/usb*)
LAN_IFACE=wlan0
AP_SSID=Pi4-Router
AP_PASS=pirouter1234
AP_COUNTRY=DE
AP_BAND=5g              # 5g (Pi4 / Pi3B+) or 2.4g (Pi3 / Pi Zero 2 W)
AP_CHANNEL=36
LAN_IP=192.168.50.1
LAN_PREFIX=24
LAN_NETMASK=255.255.255.0
DHCP_START=192.168.50.10
DHCP_END=192.168.50.100
DHCP_LEASE=12h
DNS_FALLBACK_1=1.1.1.1
DNS_FALLBACK_2=8.8.8.8
WAN_SSH=0               # 0 = block SSH from WAN (recommended), 1 = allow SSH on WAN port 22
ENABLE_BLE=0            # 0 = off (max Wi-Fi performance), 1 = start ble_daemon
```

> **Security:** Change `AP_PASS` and the `root` SSH password before deploying on untrusted networks. Leave `WAN_SSH=0` unless you intentionally expose SSH on the WAN interface.

---

## Partition Layout & Runtime Behavior

- **Partition 1 (`BOOT`, 256 MB FAT32 at 4 MB offset):** Kernel (`Image`), DTBs, overlays, Raspberry Pi firmware, `config.txt`, `cmdline.txt`.
- **Partition 2 (`rootfs`, RO SquashFS ZSTD):** Immutable root filesystem — safe against sudden power loss.
- **Partition 3 (`DATA`, 64 MB FAT16):** Read-write config & entropy storage (`router.conf`, optional `wifi.conf`, `seedrng/`). Copied into `/tmp` on boot so `/mnt/data` can remain unmounted cleanly.

### Pi Zero 2 W USB OTG Dual-Role Behavior
- **USB-to-Ethernet adapter attached (Host Mode):** `S91usbgadget` automatically detects host devices under `/sys/bus/usb/devices/1-*`, skips USB gadget setup, and keeps `/mnt/data` available locally while `S90network` routes WAN traffic over the USB Ethernet interface (`WAN_IFACE=auto`).
- **Connected directly to a PC (Device/Gadget Mode):** Exposes a USB serial console (`ttyGS0`) plus the `DATA` partition as a USB Mass Storage drive for editing `router.conf`.

### Inspecting Router Health
Run `router-status` on the Pi console or over SSH (`ssh root@192.168.50.1 router-status`) to view CPU temperature/frequency, WAN/LAN link status, connected Wi-Fi stations, active DHCP leases, and NAT packet counters.

---

## Free-Tier GitHub Actions CI/CD

The [Buildroot workflow](file:///home/antigravity/arunj123/pi_image/.github/workflows/buildroot_build.yml) is engineered to stay within GitHub Actions free-tier runner disk, runtime, and 10 GB repository cache limits:
- **Path-filtered matrix:** Editing `pi4/` only builds `pi4`; editing `pi3/` only builds `pi3`; editing `pi0/` only builds `pi0`; shared changes build all three in parallel.
- **Shared downloads & compressed ccache:** A single `dl/` cache (~450 MB) serves all three boards, and `cortex-a53` `ccache` objects are shared between `pi3` and `pi0`.
- **Lean router kernel & package set:** Unused desktop/media subsystems (`DRM`, `SOUND`, `MEDIA`, `STAGING`, network filesystems, `FTRACE`) and Python/graphics stacks are disabled to keep cold builds fast and zipped SD image artifacts small.
- **Manual trigger (`workflow_dispatch`):** Select `all`, `pi4`, `pi3`, or `pi0`, and optionally toggle `build_sdk` to generate a cross-compilation SDK tarball on demand.
