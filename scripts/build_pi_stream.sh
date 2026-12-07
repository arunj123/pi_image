#!/bin/bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STREAM_DIR="${REPO_ROOT}/pi_stream"
OUTPUT_DIR="${REPO_ROOT}/output/pi4-stream"
BROWSER_CHOICE="both"
COMPRESS=1

usage() {
    cat <<EOF
Usage: $0 [OPTIONS]

Build a bootable Raspberry Pi 4 Streaming Browser image (Debian 13 Trixie + RPi OS arm64).

Options:
  --browser <both|chromium|chrome>   Browser(s) to install (default: both)
  --output <dir>                     Output directory (default: output/pi4-stream)
  --no-compress                      Skip .img.xz compression
  -h, --help                         Show this help message
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --browser)
            BROWSER_CHOICE="${2:-}"
            shift
            ;;
        --output)
            OUTPUT_DIR="${2:-}"
            shift
            ;;
        --no-compress)
            COMPRESS=0
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
    shift
done

case "$BROWSER_CHOICE" in
    both|chromium|chrome) ;;
    *)
        echo "Error: --browser must be 'both', 'chromium', or 'chrome'." >&2
        exit 1
        ;;
esac

if [ "$(id -u)" -ne 0 ]; then
    echo "Error: $0 must run as root (e.g., sudo $0 ...)." >&2
    exit 1
fi

HOST_ARCH="$(uname -m)"
REQUIRED_TOOLS=(mmdebstrap genimage mkfs.vfat mcopy mke2fs gpg curl dpkg-deb du sed awk)
if [ "$HOST_ARCH" != "aarch64" ] && [ "$HOST_ARCH" != "arm64" ]; then
    REQUIRED_TOOLS+=(qemu-aarch64-static)
fi

for tool in "${REQUIRED_TOOLS[@]}"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "Error: required tool '$tool' not found." >&2
        exit 1
    fi
done

WORK_DIR="${OUTPUT_DIR}/work"
ROOTFS_DIR="${WORK_DIR}/rootfs"
BOOT_DIR="${WORK_DIR}/boot"
KEYS_DIR="${WORK_DIR}/keys"
IMAGES_DIR="${OUTPUT_DIR}/images"
GENIMAGE_TMP="${WORK_DIR}/genimage.tmp"

rm -rf "$WORK_DIR"
mkdir -p "$WORK_DIR" "$ROOTFS_DIR" "$BOOT_DIR" "$KEYS_DIR" "$IMAGES_DIR"

echo "========================================"
echo " Target   : Raspberry Pi 4 (arm64)"
echo " Browsers : ${BROWSER_CHOICE}"
echo " Output   : ${IMAGES_DIR}"
echo "========================================"

# 1. Fetch 2025+ SHA-256 valid Raspberry Pi Archive Keyring (avoids Trixie sqv SHA-1 rejection)
echo "[1/6] Fetching Raspberry Pi & Google Chrome APT keyrings..."
RPI_POOL_URL="https://archive.raspberrypi.com/debian/pool/main/r/raspberrypi-archive-keyring"
RPI_KEYRING_DEB="$(curl -fsSL "${RPI_POOL_URL}/" | grep -oE 'raspberrypi-archive-keyring_[0-9][^"]*all\.deb' | sort -V | tail -n 1 || true)"
if [ -z "$RPI_KEYRING_DEB" ]; then
    RPI_KEYRING_DEB="raspberrypi-archive-keyring_2025.1+rpt1_all.deb"
fi
curl -fsSL "${RPI_POOL_URL}/${RPI_KEYRING_DEB}" -o "${KEYS_DIR}/rpi-keyring.deb"
mkdir -p "${KEYS_DIR}/rpi-extract"
dpkg-deb -x "${KEYS_DIR}/rpi-keyring.deb" "${KEYS_DIR}/rpi-extract"
RPI_KEY_SRC="$(find "${KEYS_DIR}/rpi-extract" -type f -name 'raspberrypi-archive-keyring.*' | head -n 1)"
if [ -z "$RPI_KEY_SRC" ]; then
    echo "Error: failed to extract raspberrypi-archive-keyring key" >&2
    exit 1
fi
RPI_KEY_EXT="${RPI_KEY_SRC##*.}"
RPI_KEY_FILE="${KEYS_DIR}/raspberrypi-archive-keyring.${RPI_KEY_EXT}"
cp "$RPI_KEY_SRC" "$RPI_KEY_FILE"

GOOGLE_KEY_FILE="${KEYS_DIR}/google-chrome.gpg"
curl -fsSL "https://dl.google.com/linux/linux_signing_key.pub" | gpg --dearmor -o "$GOOGLE_KEY_FILE"

DEBIAN_KEY_FILE="/usr/share/keyrings/debian-archive-keyring.gpg"
if [ ! -f "$DEBIAN_KEY_FILE" ]; then
    echo "Error: ${DEBIAN_KEY_FILE} not found. Install debian-archive-keyring." >&2
    exit 1
fi

# 2. Build package inclusion list
PKGS=()
while IFS= read -r line; do
    line="${line%%#*}"
    line="$(echo "$line" | xargs)"
    [ -n "$line" ] && PKGS+=("$line")
done < "${STREAM_DIR}/config/packages.list"

if [ "$BROWSER_CHOICE" = "both" ] || [ "$BROWSER_CHOICE" = "chromium" ]; then
    PKGS+=(chromium libwidevinecdm0)
fi

INCLUDE_STR="$(IFS=,; echo "${PKGS[*]}")"

# 3. Bootstrap arm64 Debian 13 (Trixie) + Raspberry Pi OS rootfs via mmdebstrap
echo "[2/6] Bootstrapping Debian 13 (Trixie) + Raspberry Pi OS arm64 rootfs..."
cat > "${WORK_DIR}/mmdebstrap.list" <<EOF
deb [signed-by=${DEBIAN_KEY_FILE}] http://deb.debian.org/debian trixie main contrib non-free non-free-firmware
deb [signed-by=${DEBIAN_KEY_FILE}] http://deb.debian.org/debian trixie-updates main contrib non-free non-free-firmware
deb [signed-by=${DEBIAN_KEY_FILE}] http://deb.debian.org/debian-security trixie-security main contrib non-free non-free-firmware
deb [signed-by=${RPI_KEY_FILE}] http://archive.raspberrypi.com/debian trixie main
EOF

mmdebstrap \
    --arch=arm64 \
    --variant=minbase \
    --format=directory \
    --include="$INCLUDE_STR" \
    --aptopt='Acquire::Retries "3";' \
    --setup-hook='mkdir -p "$1/etc/apt/preferences.d" "$1/etc/default" "$1/usr/share/keyrings"' \
    --setup-hook='printf "Package: *\nPin: origin \"archive.raspberrypi.com\"\nPin-Priority: 600\n" > "$1/etc/apt/preferences.d/99-raspi.pref"' \
    --setup-hook='printf "repo_add_once=\"false\"\nrepo_reenable_on_distupgrade=\"false\"\n" > "$1/etc/default/google-chrome"' \
    trixie \
    "$ROOTFS_DIR" \
    "${WORK_DIR}/mmdebstrap.list"

# Copy keys into target rootfs keyrings and point chroot apt sources to in-chroot paths
mkdir -p "${ROOTFS_DIR}/usr/share/keyrings"
cp "$RPI_KEY_FILE" "${ROOTFS_DIR}/usr/share/keyrings/$(basename "$RPI_KEY_FILE")"
cp "$GOOGLE_KEY_FILE" "${ROOTFS_DIR}/usr/share/keyrings/google-chrome.gpg"
for src_file in "${ROOTFS_DIR}/etc/apt/sources.list" "${ROOTFS_DIR}/etc/apt/sources.list.d/"*.list; do
    if [ -f "$src_file" ]; then
        sed -i "s|${KEYS_DIR}/|/usr/share/keyrings/|g" "$src_file"
    fi
done

# Provide working DNS inside chroot during Step [3/6] without leaking runner DNS into final image
RESOLV_CREATED=0
if [ ! -s "${ROOTFS_DIR}/etc/resolv.conf" ] && [ ! -L "${ROOTFS_DIR}/etc/resolv.conf" ]; then
    HOST_RESOLV="/etc/resolv.conf"
    if grep -q '127\.0\.0\.53' /etc/resolv.conf 2>/dev/null && [ -s /run/systemd/resolve/resolv.conf ]; then
        HOST_RESOLV="/run/systemd/resolve/resolv.conf"
    fi
    cp -L "$HOST_RESOLV" "${ROOTFS_DIR}/etc/resolv.conf"
    RESOLV_CREATED=1
fi

QEMU_BIN=""
if [ "$HOST_ARCH" != "aarch64" ] && [ "$HOST_ARCH" != "arm64" ]; then
    QEMU_BIN="$(command -v qemu-aarch64-static)"
    mkdir -p "${ROOTFS_DIR}/usr/bin"
    cp "$QEMU_BIN" "${ROOTFS_DIR}/usr/bin/qemu-aarch64-static"
fi

ROOTPATH_EMPTY=""

mount_chroot_fs() {
    mkdir -p "${ROOTFS_DIR}/proc" "${ROOTFS_DIR}/sys" "${ROOTFS_DIR}/dev/pts"
    mountpoint -q "${ROOTFS_DIR}/proc" || mount -t proc proc "${ROOTFS_DIR}/proc"
    mountpoint -q "${ROOTFS_DIR}/sys" || mount -t sysfs sysfs "${ROOTFS_DIR}/sys"
    mountpoint -q "${ROOTFS_DIR}/dev" || mount --bind /dev "${ROOTFS_DIR}/dev"
    mountpoint -q "${ROOTFS_DIR}/dev/pts" || mount --bind /dev/pts "${ROOTFS_DIR}/dev/pts"
}

unmount_chroot_fs() {
    local mnt
    for mnt in dev/pts dev sys proc; do
        if mountpoint -q "${ROOTFS_DIR}/${mnt}"; then
            umount "${ROOTFS_DIR}/${mnt}" || umount -lf "${ROOTFS_DIR}/${mnt}" || true
        fi
    done
}

cleanup() {
    unmount_chroot_fs || true
    rm -rf "${ROOTPATH_EMPTY:-}"
}
trap cleanup EXIT

mount_chroot_fs

# Install Google Chrome ARM64 if requested (APT repo first, direct .deb fallback)
if [ "$BROWSER_CHOICE" = "both" ] || [ "$BROWSER_CHOICE" = "chrome" ]; then
    echo "[3/6] Installing Official Google Chrome ARM64..."
    mkdir -p "${ROOTFS_DIR}/etc/apt/sources.list.d" "${ROOTFS_DIR}/usr/share/icons/hicolor"
    cat > "${ROOTFS_DIR}/etc/apt/sources.list.d/google-chrome.sources" <<'EOF'
Types: deb
URIs: https://dl.google.com/linux/chrome/deb/
Suites: stable
Components: main
Architectures: arm64
Signed-By: /usr/share/keyrings/google-chrome.gpg
EOF
    if ! chroot "$ROOTFS_DIR" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive \
        bash -c "apt-get update && apt-get install -y --no-install-recommends google-chrome-stable"; then
        echo "Warning: Google APT repo install failed; falling back to direct arm64 .deb..." >&2
        curl -fsSL "https://dl.google.com/linux/direct/google-chrome-stable_current_arm64.deb" \
            -o "${ROOTFS_DIR}/tmp/google-chrome.deb"
        chroot "$ROOTFS_DIR" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive \
            bash -c "apt-get update && apt-get install -y --no-install-recommends /tmp/google-chrome.deb"
        rm -f "${ROOTFS_DIR}/tmp/google-chrome.deb"
    fi
else
    echo "[3/6] Skipping Google Chrome (--browser chromium)..."
fi

# 4. Apply pi_stream overlay and run chroot customization hook
echo "[4/6] Applying overlay and running chroot customization..."
cp -a "${STREAM_DIR}/overlay/." "${ROOTFS_DIR}/"
mkdir -p "${ROOTFS_DIR}/boot/firmware"
cp "${STREAM_DIR}/hooks/customize.sh" "${ROOTFS_DIR}/tmp/customize.sh"
chmod 0755 "${ROOTFS_DIR}/tmp/customize.sh"

DEFAULT_BROWSER="chromium"
[ "$BROWSER_CHOICE" = "chrome" ] && DEFAULT_BROWSER="chrome"

chroot "$ROOTFS_DIR" /usr/bin/env -i \
    PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    DEBIAN_FRONTEND=noninteractive \
    DEFAULT_BROWSER="$DEFAULT_BROWSER" \
    /bin/bash /tmp/customize.sh

unmount_chroot_fs

if [ "$RESOLV_CREATED" -eq 1 ]; then
    rm -f "${ROOTFS_DIR}/etc/resolv.conf"
fi

if [ -n "$QEMU_BIN" ]; then
    rm -f "${ROOTFS_DIR}/usr/bin/qemu-aarch64-static"
fi

# Apply final boot configs AFTER customize.sh / raspi-firmware hooks
cp "${STREAM_DIR}/boot/config.txt" "${ROOTFS_DIR}/boot/firmware/config.txt"
cp "${STREAM_DIR}/boot/cmdline.txt" "${ROOTFS_DIR}/boot/firmware/cmdline.txt"
cp "${STREAM_DIR}/boot/stream.conf" "${ROOTFS_DIR}/boot/firmware/stream.conf"
mkdir -p "${ROOTFS_DIR}/boot/firmware/wireguard"
cp -a "${STREAM_DIR}/boot/wireguard/." "${ROOTFS_DIR}/boot/firmware/wireguard/"

if [ "$BROWSER_CHOICE" = "chrome" ]; then
    sed -i 's|^BROWSER=.*|BROWSER=chrome            # chrome (Official Google Chrome ARM64)|' \
        "${ROOTFS_DIR}/boot/firmware/stream.conf"
fi

# 5. Extract BOOT partition files and verify mandatory Pi 4 boot files
echo "[5/6] Staging BOOT partition and building minimal ext4 rootfs..."
shopt -s dotglob nullglob
mv "${ROOTFS_DIR}/boot/firmware/"* "${BOOT_DIR}/"
shopt -u dotglob nullglob

for req_file in start4.elf fixup4.dat kernel8.img bcm2711-rpi-4-b.dtb config.txt cmdline.txt stream.conf; do
    if [ ! -e "${BOOT_DIR}/${req_file}" ]; then
        echo "Error: mandatory Pi 4 boot file missing in BOOT partition: ${req_file}" >&2
        ls -la "${BOOT_DIR}" >&2
        exit 1
    fi
done

# Build 256 MB FAT32 BOOT image reliably with mcopy (2 KiB clusters matching pi-gen)
rm -f "${WORK_DIR}/boot.vfat"
truncate -s 256M "${WORK_DIR}/boot.vfat"
mkfs.vfat -F 32 -s 4 -n PI_BOOT "${WORK_DIR}/boot.vfat" >/dev/null
mcopy -i "${WORK_DIR}/boot.vfat" -s "${BOOT_DIR}"/* ::/

# Compute minimal ext4 rootfs size dynamically (~15% + 256 MB headroom, rounded up to 32 MB)
USED_MB="$(du -sm "$ROOTFS_DIR" | awk '{print $1}')"
RAW_MB=$(( USED_MB + (USED_MB * 15 / 100) + 256 ))
EXT4_MB=$(( ((RAW_MB + 31) / 32) * 32 ))
echo "Rootfs content: ${USED_MB} MB -> minimal ext4 partition size: ${EXT4_MB} MB"

rm -f "${WORK_DIR}/rootfs.ext4"
mke2fs -t ext4 -L PI_ROOT -d "$ROOTFS_DIR" "${WORK_DIR}/rootfs.ext4" "${EXT4_MB}M"

# 6. Assemble SD/USB image via genimage
echo "[6/6] Assembling pi4-stream-sdcard.img with genimage..."
IMAGE_NAME="pi4-stream-sdcard.img"
sed "s|#IMAGE_NAME#|${IMAGE_NAME}|g" "${STREAM_DIR}/config/genimage.cfg.in" > "${WORK_DIR}/genimage.cfg"

ROOTPATH_EMPTY="$(mktemp -d)"
rm -rf "$GENIMAGE_TMP"

genimage \
    --rootpath "$ROOTPATH_EMPTY" \
    --tmppath "$GENIMAGE_TMP" \
    --inputpath "$WORK_DIR" \
    --outputpath "$IMAGES_DIR" \
    --config "${WORK_DIR}/genimage.cfg"

# Copy partition images to images/ so CI inspection can inspect boot.vfat and rootfs.ext4 easily
cp "${WORK_DIR}/boot.vfat" "${IMAGES_DIR}/boot.vfat"
cp "${WORK_DIR}/rootfs.ext4" "${IMAGES_DIR}/rootfs.ext4"

if [ "$COMPRESS" -eq 1 ]; then
    echo "Compressing ${IMAGE_NAME}..."
    (
        cd "$IMAGES_DIR"
        xz -T0 -6 -f -k "$IMAGE_NAME"
        sha256sum "${IMAGE_NAME}.xz" > "${IMAGE_NAME}.xz.sha256"
    )
    ls -lh "${IMAGES_DIR}/${IMAGE_NAME}.xz"
fi

echo "Done! Image ready at: ${IMAGES_DIR}/${IMAGE_NAME}"
