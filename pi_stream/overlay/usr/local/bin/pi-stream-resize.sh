#!/bin/sh
set -eu

STAMP_FILE="/var/lib/pi-stream/.resized"
if [ -f "$STAMP_FILE" ]; then
    exit 0
fi

ROOT_PART="$(findmnt -n -o SOURCE /)"
ROOT_PART="$(readlink -f "$ROOT_PART")"
PART_NAME="$(basename "$ROOT_PART")"

DISK_NAME="$(lsblk -no PKNAME "$ROOT_PART" 2>/dev/null | head -n 1 | tr -d '[:space:]')"
if [ -z "$DISK_NAME" ]; then
    echo "pi-stream-resize: unable to determine parent disk for ${ROOT_PART}" >&2
    exit 1
fi

PART_NUM=""
if [ -r "/sys/class/block/${PART_NAME}/partition" ]; then
    PART_NUM="$(cat "/sys/class/block/${PART_NAME}/partition" | tr -d '[:space:]')"
else
    PART_NUM="$(lsblk -no PARTN "$ROOT_PART" 2>/dev/null | head -n 1 | tr -d '[:space:]')"
fi

if [ -z "$PART_NUM" ]; then
    echo "pi-stream-resize: unable to determine partition number for ${ROOT_PART}" >&2
    exit 1
fi

echo "pi-stream-resize: expanding /dev/${DISK_NAME} partition ${PART_NUM} (${ROOT_PART})..."
rc=0
growpart "/dev/${DISK_NAME}" "$PART_NUM" || rc=$?
if [ "$rc" -ne 0 ] && [ "$rc" -ne 1 ]; then
    echo "pi-stream-resize: growpart failed with exit code ${rc}" >&2
    exit "$rc"
fi

udevadm settle >/dev/null 2>&1 || true
resize2fs "$ROOT_PART"

mkdir -p /var/lib/pi-stream
touch "$STAMP_FILE"
echo "pi-stream-resize: root filesystem expanded successfully."
