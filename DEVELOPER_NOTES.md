# Developer Notes & Architecture

Architecture and maintenance reference for the multi-board Raspberry Pi Buildroot router/gateway project (`pi_gateway/`).

---

## 1. Directory Structure

```text
pi_gateway/                        # BR2_EXTERNAL root (name: IOT_GATEWAY)
├── Config.in                      # Custom Buildroot package menu entries
├── external.desc / external.mk
├── configs/
│   ├── raspberrypi4_64_defconfig      # Cortex-A72, BCM2711 DTBs, start4.elf
│   ├── raspberrypi3_64_defconfig      # Cortex-A53, BCM2710 Pi3 DTBs, start.elf
│   └── raspberrypizero2w_64_defconfig # Cortex-A53, BCM2710 Zero2W DTB, start.elf
├── board/
│   ├── common/
│   │   ├── busybox.config             # Shared BusyBox config (ip, sysctl, udhcpc, ntpd, ...)
│   │   ├── linux_kconfig              # Base Raspberry Pi 6.12 arm64 kernel config
│   │   ├── linux-router.fragment      # Router built-ins (nftables/NAT/BBR/fq_codel/AES) & subsystem strip
│   │   ├── genimage.cfg.in            # 64M FAT32 boot + RO SquashFS + 64M FAT32 data
│   │   ├── post-build.sh              # Offline firmware symlinks, resolv.conf symlink, disables default S80dnsmasq/S35iptables
│   │   ├── post-image.sh              # Renders board default router.conf + dynamic genimage.cfg
│   │   └── overlay/                   # Shared rootfs overlay (/etc/init.d/S90network, S98ble_daemon, router-status, ...)
│   ├── pi4/                           # Pi 4 config.txt, cmdline.txt, linux.fragment, overlay/etc/{board.conf,inittab,sysctl.d}
│   ├── pi3/                           # Pi 3 config.txt, cmdline.txt, linux.fragment, overlay/etc/{board.conf,inittab,sysctl.d}
│   ├── pi0/                           # Pi Zero 2 W config.txt, cmdline.txt, linux.fragment, overlay/ (includes S91usbgadget)
│   └── patches/                       # Kernel & kernel-headers SHA-256 hashes
└── package/ble_daemon/                # Optional C++23 direct-HCI BLE provisioning daemon
```

---

## 2. Per-Board Hardware Optimizations

1. **Compiler & CPU Architecture:**
   - Pi 4 targets `BR2_cortex_a72=y` (`-O2`).
   - Pi 3 and Pi Zero 2 W both target `BR2_cortex_a53=y` (`-O2`), allowing `pi3` and `pi0` to share `cortex-a53` `ccache` objects in CI.
2. **Kernel Kconfig Layering (`linux_kconfig` + `common/linux-router.fragment` + `<board>/linux.fragment`):**
   - `common/linux-router.fragment` builds core router primitives into the kernel (`=y`): `NF_CONNTRACK`, `NF_TABLES`, `NFT_NAT`, `NFT_MASQ`, `NFT_FLOW_OFFLOAD`, `IP_NF_*`, `NET_SCH_FQ_CODEL` (default qdisc), `TCP_CONG_BBR` (default TCP CC), and `CRYPTO_AES_ARM64` / `CRYPTO_AES_ARM64_BS` for accelerated WPA2/WPA3 and SSH crypto.
   - Multimedia/desktop/heavy storage subsystems (`DRM`, `SOUND`, `MEDIA_SUPPORT`, `STAGING`, `IIO`, `CAN`, `NFC`, `FTRACE`, network/cluster filesystems) are disabled to slash kernel build time and SquashFS size while preserving `CONFIG_FB_BCM2708=y` + `CONFIG_FB_SIMPLE=y` for HDMI text console (`tty1`).
   - Board fragments prune non-applicable buses and build board-critical network drivers in (`=y`):
     - `pi4`: keeps `PCI`, `PCIE_BRCMSTB`, `BCMGENET`, `USB_XHCI_HCD`; disables `USB_DWCOTG` and `USB_GADGET`.
     - `pi3`: disables `PCI`, `BCMGENET`, `USB_XHCI_HCD`, `USB_GADGET`; keeps `USB_DWCOTG=y`, `USB_NET_SMSC95XX=y`, `USB_LAN78XX=y`. Never enable `dtoverlay=dwc2` on Pi 3.
     - `pi0`: disables `PCI`, `BCMGENET`, `USB_XHCI_HCD`; keeps `USB_DWC2=y`, `USB_GADGET=y`, `USB_CONFIGFS=y`, and builds in common USB-to-Ethernet drivers (`r8152`, `ax8817x`, `ax88179_178a`, `cdc_ether`, `rndis_host`, `smsc95xx`, `lan78xx`).
3. **Runtime Sysctl & IRQ Balancing:**
   - `S90network` iterates `/etc/sysctl.d/*.conf` with `sysctl -p "$f"` (BusyBox `sysctl` lacks `--system`).
   - Enables SMP Receive Packet Steering (`rps_cpus=f`) on both `$WAN_IFACE` and `$LAN_IFACE` to distribute SoftIRQ network load across all 4 cores.
   - Disables `iw dev wlan0 set power_save off` in AP mode for consistent latency.

---

## 3. Boot & Router Networking Flow

1. `S90network` applies sysctl files, waits for `/dev/mmcblk0p3`, runs `fsck.vfat -a -w`, mounts `/mnt/data`, updates `seedrng`, initializes `/mnt/data/router.conf` from `/etc/router_defaults.conf` + `/etc/board.conf` if missing, strips `\r` (`tr -d '\r'`) into `/tmp/router.conf`, and unmounts `/mnt/data`.
2. In `MODE=router`:
   - Resolves `WAN_IFACE` (`auto` scans `eth*`/`en*`/`usb*`).
   - Starts non-blocking `udhcpc -b` on `$WAN_IFACE` so hot-plugged Ethernet cables receive DHCP leases and trigger background `ntpd -q -n -p pool.ntp.org` cleanly.
   - Configures static IP (`192.168.50.1/24`) on `wlan0`, launches `hostapd` (with automatic fallback from `5g` to `2.4g` if 5 GHz init fails), launches `dnsmasq` (DHCP + DNS forwarding via atomic `/tmp/resolv.conf`), and installs stateful `iptables` NAT + TCP MSS clamping rules.
3. `S91usbgadget` (Pi Zero 2 W only) skips gadget mode if `/sys/bus/usb/devices/1-*` indicates an attached USB host peripheral (like a USB Ethernet adapter), otherwise presents `ttyGS0` + `DATA` USB Mass Storage when connected to a PC.
4. `S98ble_daemon` only starts if `ENABLE_BLE=1` in `/tmp/router.conf` (off by default to avoid 2.4 GHz radio contention).

---

## 4. Local Build & Maintenance Helpers

```bash
# Build individual boards or all boards (outputs under output/<board>/images/)
./scripts/build_pi_image.sh pi4
./scripts/build_pi_image.sh pi3
./scripts/build_pi_image.sh pi0
./scripts/build_pi_image.sh all

# Clean rebuild or SDK generation
./scripts/build_pi_image.sh pi4 --clean --sdk

# Customize Buildroot or BusyBox/Linux for a board and persist defconfig
./scripts/build_pi_image.sh pi4 --menuconfig
./scripts/build_pi_image.sh pi4 --savedefconfig

# Edit kernel config fragment or base linux_kconfig
make -C output/pi4 linux-menuconfig
make -C output/pi4 linux-savedefconfig
```

### Inspecting Generated Images Without Flashing
```bash
# Check DATA partition contents (router.conf, README.txt, seedrng)
./output/pi4/host/bin/mdir -i output/pi4/images/data.vfat ::/

# Check BOOT partition contents
./output/pi4/host/bin/mdir -i output/pi4/images/boot.vfat ::/

# Inspect SquashFS rootfs
unsquashfs -ll output/pi4/images/rootfs.squashfs | head -n 50
```

---

## 5. Free-Tier GitHub Actions CI Design

The workflow in [buildroot_build.yml](file:///home/antigravity/arunj123/pi_image/.github/workflows/buildroot_build.yml) fits inside GitHub Actions free-tier constraints:
- **Disk:** Removes pre-installed `.NET`, Android SDK, GHC, and CodeQL toolchains to reclaim ~20+ GB before cloning/compiling.
- **10 GB Cache Cap:** Uses one shared `dl/` source tarball cache across all 3 boards and `CCACHE_COMPRESS=1` with a 1500 MB limit per board; `pi3` and `pi0` share the `cortex-a53` restore-key family.
- **Runtime:** Path filters avoid rebuilding unaffected boards, shallow Buildroot clones reduce fetch overhead, stripped kernel subsystems minimize compile time, and `xz -T0 -6` compresses `sdcard.img` before artifact upload.
- **On-Demand SDK:** SDK generation (`make sdk`) is disabled on normal pushes/PRs and available via `workflow_dispatch` (`build_sdk=true`).

---

## 6. Using the Optional Cross-Compilation SDK

When built via `workflow_dispatch` (`build_sdk=true`) or `./scripts/build_pi_image.sh <board> --sdk`:
```bash
tar -xvf aarch64-buildroot-linux-gnu_sdk-buildroot.tar.gz -C ~/pi-sdk
cd ~/pi-sdk && ./relocate-sdk.sh
source ~/pi-sdk/environment-setup
cmake -B build -DCMAKE_TOOLCHAIN_FILE=~/pi-sdk/share/buildroot/toolchainfile.cmake
```