#!/bin/sh

set -eu

TARGET_DIR="$1"

# 1. Disable Buildroot's default dnsmasq and iptables init scripts;
#    S90network manages hostapd, dnsmasq, and NAT firewall rules directly.
rm -f "${TARGET_DIR}/etc/init.d/S80dnsmasq" \
      "${TARGET_DIR}/etc/dnsmasq.conf" \
      "${TARGET_DIR}/etc/init.d/S35iptables"

# 2. Ensure offline Broadcom firmware compatibility symlinks for Pi Zero 2 W
FIRMWARE_DIR="${TARGET_DIR}/lib/firmware/brcm"
if [ -d "$FIRMWARE_DIR" ]; then
    if [ -e "${FIRMWARE_DIR}/brcmfmac43436-sdio.bin" ] && [ ! -e "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.bin" ]; then
        ln -sf brcmfmac43436-sdio.bin "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.bin"
    fi
    if [ -e "${FIRMWARE_DIR}/brcmfmac43436-sdio.txt" ] && [ ! -e "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.txt" ]; then
        ln -sf brcmfmac43436-sdio.txt "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.txt"
    fi
    if [ -e "${FIRMWARE_DIR}/brcmfmac43436-sdio.clm_blob" ] && [ ! -e "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.clm_blob" ]; then
        ln -sf brcmfmac43436-sdio.clm_blob "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.clm_blob"
    fi
    if [ -e "${FIRMWARE_DIR}/brcmfmac43436-sdio.bin" ] && [ ! -e "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.raspberrypi,model-zero-2-w.bin" ]; then
        ln -sf brcmfmac43436-sdio.bin "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.raspberrypi,model-zero-2-w.bin"
    fi
    if [ -e "${FIRMWARE_DIR}/brcmfmac43436-sdio.txt" ] && [ ! -e "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.raspberrypi,model-zero-2-w.txt" ]; then
        ln -sf brcmfmac43436-sdio.txt "${FIRMWARE_DIR}/brcmfmac43430b0-sdio.raspberrypi,model-zero-2-w.txt"
    fi
    if [ -e "${FIRMWARE_DIR}/BCM43430B0.hcd" ] && [ ! -e "${FIRMWARE_DIR}/BCM43430B0.raspberrypi,model-zero-2-w.hcd" ]; then
        ln -sf BCM43430B0.hcd "${FIRMWARE_DIR}/BCM43430B0.raspberrypi,model-zero-2-w.hcd"
    fi
fi

# 3. Ensure /etc/resolv.conf and /var/lib/seedrng point to /tmp on read-only SquashFS rootfs
rm -f "${TARGET_DIR}/etc/resolv.conf"
ln -sf /tmp/resolv.conf "${TARGET_DIR}/etc/resolv.conf"
mkdir -p "${TARGET_DIR}/var/lib"
rm -rf "${TARGET_DIR}/var/lib/seedrng"
ln -sf /tmp/seedrng "${TARGET_DIR}/var/lib/seedrng"

# 4. Ensure expected executable permissions on init scripts and utilities
for f in "${TARGET_DIR}"/etc/init.d/S*; do
    [ -e "$f" ] && chmod 0755 "$f"
done
[ -e "${TARGET_DIR}/usr/share/udhcpc/default.script" ] && chmod 0755 "${TARGET_DIR}/usr/share/udhcpc/default.script"
[ -e "${TARGET_DIR}/usr/bin/router-status" ] && chmod 0755 "${TARGET_DIR}/usr/bin/router-status"

echo "Common post-build script finished successfully."
