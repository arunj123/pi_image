#!/bin/bash

set -euo pipefail
shopt -s nullglob

BOARD_DIR="$(cd "$(dirname "$0")" && pwd)"
GENIMAGE_CFG_IN="${BOARD_DIR}/genimage.cfg.in"
GENIMAGE_CFG="${BINARIES_DIR}/genimage.cfg"
GENIMAGE_TMP="${BUILD_DIR}/genimage.tmp"

# 1. Populate DATA partition seed files
mkdir -p "${BINARIES_DIR}/seedrng"
touch "${BINARIES_DIR}/seedrng/seed.no-credit"

if [ -f "${BOARD_DIR}/overlay/etc/cam_defaults.conf" ]; then
    cp "${BOARD_DIR}/overlay/etc/cam_defaults.conf" "${BINARIES_DIR}/cam.conf"
fi

if [ -f "${TARGET_DIR}/mnt/data/README.txt" ]; then
    cp "${TARGET_DIR}/mnt/data/README.txt" "${BINARIES_DIR}/README.txt"
fi

# 2. Collect boot partition files dynamically (DTBs, firmware, overlays/, kernel Image)
FILES=()
for i in "${BINARIES_DIR}"/*.dtb "${BINARIES_DIR}"/rpi-firmware/*; do
    FILES+=( "${i#${BINARIES_DIR}/}" )
done

KERNEL="$(sed -n 's/^kernel=//p' "${BINARIES_DIR}/rpi-firmware/config.txt" | head -n 1)"
if [ -n "${KERNEL}" ]; then
    FILES+=( "${KERNEL}" )
fi

# 3. Generate genimage.cfg from genimage.cfg.in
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

# 4. Build SD card image using an empty rootpath
trap 'rm -rf "${ROOTPATH_TMP:-}"' EXIT
ROOTPATH_TMP="$(mktemp -d)"
rm -rf "${GENIMAGE_TMP}"

genimage \
    --rootpath "${ROOTPATH_TMP}" \
    --tmppath "${GENIMAGE_TMP}" \
    --inputpath "${BINARIES_DIR}" \
    --outputpath "${BINARIES_DIR}" \
    --config "${GENIMAGE_CFG}"
