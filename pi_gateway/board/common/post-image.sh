#!/bin/bash

set -euo pipefail
shopt -s nullglob

BOARD_COMMON_DIR="$(cd "$(dirname "$0")" && pwd)"
GENIMAGE_CFG_IN="${BOARD_COMMON_DIR}/genimage.cfg.in"
GENIMAGE_CFG="${BINARIES_DIR}/genimage.cfg"
GENIMAGE_TMP="${BUILD_DIR}/genimage.tmp"

# 1. Populate DATA partition seed files
mkdir -p "${BINARIES_DIR}/seedrng"
touch "${BINARIES_DIR}/seedrng/seed.no-credit"

# Render board-appropriate default router.conf onto the FAT32 DATA partition
DEFAULT_AP_SSID="Pi-Router"
DEFAULT_AP_BAND="2.4g"
DEFAULT_AP_CHANNEL="6"
DEFAULT_WAN_IFACE="eth0"
if [ -f "${TARGET_DIR}/etc/board.conf" ]; then
    # shellcheck disable=SC1091
    . "${TARGET_DIR}/etc/board.conf"
fi

ROUTER_DEFAULTS="${BOARD_COMMON_DIR}/overlay/etc/router_defaults.conf"
if [ -f "${ROUTER_DEFAULTS}" ]; then
    sed \
        -e "s|^WAN_IFACE=.*|WAN_IFACE=${DEFAULT_WAN_IFACE}|" \
        -e "s|^AP_SSID=.*|AP_SSID=${DEFAULT_AP_SSID}|" \
        -e "s|^AP_BAND=.*|AP_BAND=${DEFAULT_AP_BAND}|" \
        -e "s|^AP_CHANNEL=.*|AP_CHANNEL=${DEFAULT_AP_CHANNEL}|" \
        "${ROUTER_DEFAULTS}" > "${BINARIES_DIR}/router.conf"
fi

if [ -f "${TARGET_DIR}/mnt/data/README.txt" ]; then
    cp "${TARGET_DIR}/mnt/data/README.txt" "${BINARIES_DIR}/README.txt"
fi

# 2. Collect boot partition files dynamically (works for Pi 4, Pi 3, and Pi Zero 2 W)
FILES=()
for i in "${BINARIES_DIR}"/*.dtb "${BINARIES_DIR}"/rpi-firmware/*; do
    FILES+=( "${i#${BINARIES_DIR}/}" )
done

KERNEL="$(sed -n 's/^kernel=//p' "${BINARIES_DIR}/rpi-firmware/config.txt" | head -n 1)"
if [ -n "${KERNEL}" ]; then
    FILES+=( "${KERNEL}" )
fi

# 3. Generate genimage.cfg from genimage.cfg.in without fragile sed multiline escaping
{
    while IFS= read -r line; do
        if [ "${line}" = "#BOOT_FILES#" ]; then
            for idx in "${!FILES[@]}"; do
                if [ "${idx}" -lt $((${#FILES[@]} - 1)) ]; then
                    printf '\t\t\t"%s",\n' "${FILES[$idx]}"
                else
                    printf '\t\t\t"%s"\n' "${FILES[$idx]}"
                fi
            done
        else
            printf '%s\n' "${line}"
        fi
    done < "${GENIMAGE_CFG_IN}"
} > "${GENIMAGE_CFG}"

# 4. Build SD card image using an empty rootpath (all images are pre-built in BINARIES_DIR)
trap 'rm -rf "${ROOTPATH_TMP:-}"' EXIT
ROOTPATH_TMP="$(mktemp -d)"
rm -rf "${GENIMAGE_TMP}"

genimage \
    --rootpath "${ROOTPATH_TMP}" \
    --tmppath "${GENIMAGE_TMP}" \
    --inputpath "${BINARIES_DIR}" \
    --outputpath "${BINARIES_DIR}" \
    --config "${GENIMAGE_CFG}"
