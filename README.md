# Raspberry Pi Buildroot Router & Gateway Image

Lightweight, read-only SquashFS Buildroot images for **Raspberry Pi 4**, **Raspberry Pi 3**, and **Raspberry Pi Zero 2 W**, tuned per board for low-latency **Ethernet-to-Wi-Fi routing**.

Plug an Ethernet cable into the WAN side, power on the Pi, and connect your devices to its Wi-Fi Access Point (`192.168.50.0/24` with NAT, DHCP, and DNS out of the box).

---

## Supported Boards & Hardware Optimizations

| Board | Defconfig | CPU Tuning | Default WAN | Default AP | Hardware Optimizations |
|:------|:----------|:-----------|:------------|:-----------|:-----------------------|
| **Raspberry Pi 4 / 400 / CM4** | `raspberrypi4_64_defconfig` | `cortex-a72` | `eth0` (BCMGENET GbE) | `Pi4-Router` (5 GHz, ch 36) | `arm_boost=1`, `gpu_mem=64`, 8 MB socket buffers, 65k conntrack, SMP RPS, BBR + `fq_codel`, ARM64 NEON AES |
| **Raspberry Pi 3 / 3B+ / 3A+ / CM3** | `raspberrypi3_64_defconfig` | `cortex-a53` | `eth0` (SMSC95xx / LAN78xx) | `Pi3-Router` (2.4 GHz, ch 6) | `dwcotg` USB host mode (no `dwc2`), `gpu_mem=64`, 4 MB socket buffers, 32k conntrack, SMP RPS, BBR + `fq_codel` |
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
