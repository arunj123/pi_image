#!/bin/bash
set -euo pipefail

# --- FIX FOR WSL2: Remove Windows paths with spaces ---
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# ------------------------------------------------------

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILDROOT_DIR="${REPO_ROOT}/buildroot"
EXTERNAL_TREE="${REPO_ROOT}/pi_gateway"
BR_DL_DIR="${REPO_ROOT}/dl"
BR_BRANCH="2025.11.x"

usage() {
    cat <<EOF
Usage: $0 [pi4|pi3|pi0|all] [OPTIONS]

Boards:
  pi4          Build Raspberry Pi 4 / 400 / CM4 (Cortex-A72)
  pi3          Build Raspberry Pi 3 / 3B+ / CM3 (Cortex-A53)
  pi0          Build Raspberry Pi Zero 2 W (Cortex-A53)
  all          Build all boards sequentially (default)

Options:
  --sdk            Also build the relocatable Buildroot SDK
  --clean          Remove output/<board> before configuring and building
  --menuconfig     Run Buildroot menuconfig for the selected single board
  --savedefconfig  Save defconfig back to pi_gateway/configs/ for the selected single board
  -h, --help       Show this help message
EOF
}

TARGET_BOARD="all"
BUILD_SDK=0
DO_CLEAN=0
DO_MENUCONFIG=0
DO_SAVEDEFCONFIG=0

while [ $# -gt 0 ]; do
    case "$1" in
        pi4|pi3|pi0|all)
            TARGET_BOARD="$1"
            ;;
        --sdk)
            BUILD_SDK=1
            ;;
        --clean)
            DO_CLEAN=1
            ;;
        --menuconfig)
            DO_MENUCONFIG=1
            ;;
        --savedefconfig)
            DO_SAVEDEFCONFIG=1
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
    shift
done

defconfig_for_board() {
    case "$1" in
        pi4) echo "raspberrypi4_64_defconfig" ;;
        pi3) echo "raspberrypi3_64_defconfig" ;;
        pi0) echo "raspberrypizero2w_64_defconfig" ;;
        *) echo "Invalid board: $1" >&2; return 1 ;;
    esac
}

ensure_buildroot() {
    if [ ! -f "${BUILDROOT_DIR}/Makefile" ]; then
        echo "Cloning Buildroot (${BR_BRANCH})..."
        git clone --depth 1 -b "$BR_BRANCH" https://github.com/buildroot/buildroot.git "$BUILDROOT_DIR" || \
            git clone --depth 1 -b "$BR_BRANCH" https://git.buildroot.net/buildroot "$BUILDROOT_DIR"
    fi
}

if [ "$TARGET_BOARD" = "all" ] && { [ "$DO_MENUCONFIG" -eq 1 ] || [ "$DO_SAVEDEFCONFIG" -eq 1 ]; }; then
    echo "Error: --menuconfig and --savedefconfig require a single board (pi4, pi3, or pi0)." >&2
    exit 1
fi

ensure_buildroot
mkdir -p "$BR_DL_DIR"

if [ "$TARGET_BOARD" = "all" ]; then
    BOARDS="pi4 pi3 pi0"
else
    BOARDS="$TARGET_BOARD"
fi

for board in $BOARDS; do
    DEFCONFIG=$(defconfig_for_board "$board")
    OUTPUT_DIR="${REPO_ROOT}/output/${board}"

    echo "========================================"
    echo " Board     : ${board}"
    echo " Defconfig : ${DEFCONFIG}"
    echo " Output    : ${OUTPUT_DIR}"
    echo "========================================"

    if [ "$DO_CLEAN" -eq 1 ]; then
        rm -rf "$OUTPUT_DIR"
    fi

    if [ ! -f "${OUTPUT_DIR}/.config" ]; then
        echo "Configuring ${board}..."
        make -C "$BUILDROOT_DIR" \
            BR2_EXTERNAL="$EXTERNAL_TREE" \
            O="$OUTPUT_DIR" \
            BR2_DL_DIR="$BR_DL_DIR" \
            "$DEFCONFIG"
    fi

    if [ "$DO_MENUCONFIG" -eq 1 ]; then
        make -C "$OUTPUT_DIR" menuconfig
        exit 0
    fi

    if [ "$DO_SAVEDEFCONFIG" -eq 1 ]; then
        make -C "$OUTPUT_DIR" BR2_DEFCONFIG="${EXTERNAL_TREE}/configs/${DEFCONFIG}" savedefconfig
        echo "Saved defconfig to ${EXTERNAL_TREE}/configs/${DEFCONFIG}"
        exit 0
    fi

    echo "Building ${board}..."
    make -j"$(nproc)" -C "$OUTPUT_DIR" BR2_DL_DIR="$BR_DL_DIR"

    if [ "$BUILD_SDK" -eq 1 ]; then
        echo "Building SDK for ${board}..."
        make -j"$(nproc)" -C "$OUTPUT_DIR" sdk
    fi

    if command -v xz >/dev/null 2>&1 && [ -f "${OUTPUT_DIR}/images/sdcard.img" ]; then
        (
            cd "${OUTPUT_DIR}/images"
            xz -T0 -6 -f -k sdcard.img
            mv sdcard.img.xz "${board}-sdcard.img.xz"
            sha256sum "${board}-sdcard.img.xz" > "${board}-sdcard.img.xz.sha256"
        )
        echo "Done (${board})! Image: ${OUTPUT_DIR}/images/${board}-sdcard.img.xz"
    else
        echo "Done (${board})! Image: ${OUTPUT_DIR}/images/sdcard.img"
    fi
done