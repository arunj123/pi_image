#!/bin/bash
set -euo pipefail

# --- FIX FOR WSL2: Remove Windows paths with spaces ---
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# ------------------------------------------------------

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILDROOT_DIR="${REPO_ROOT}/buildroot"
EXTERNAL_TREE="${REPO_ROOT}/pi_cam"
BR_DL_DIR="${REPO_ROOT}/dl"
BR_BRANCH="2026.11.x"

usage() {
    cat <<EOF
Usage: $0 [pi0|pi3|all] [OPTIONS]

Builds the Raspberry Pi Embedded Camera & Pan-Tilt Buildroot image(s).

Boards:
  pi0              Build Raspberry Pi Zero 2 W camera image (default when specified)
  pi3              Build Raspberry Pi 3 Model B+ (2017) IR camera image
  all              Build all camera boards sequentially (default)

Options:
  --clean          Remove output/<board>-cam before configuring and building
  --menuconfig     Run Buildroot menuconfig for the selected single board
  --savedefconfig  Save defconfig back to pi_cam/configs/ for the selected single board
  --test-rust      Run cargo test on pi_cam_ctrl before building
  -h, --help       Show this help message
EOF
}

TARGET_BOARD="all"
DO_CLEAN=0
DO_MENUCONFIG=0
DO_SAVEDEFCONFIG=0
DO_TEST_RUST=0

while [ $# -gt 0 ]; do
    case "$1" in
        pi0|pi3|all)
            TARGET_BOARD="$1"
            ;;
        --clean) DO_CLEAN=1 ;;
        --menuconfig) DO_MENUCONFIG=1 ;;
        --savedefconfig) DO_SAVEDEFCONFIG=1 ;;
        --test-rust) DO_TEST_RUST=1 ;;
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
        pi0) echo "raspberrypizero2w_cam_64_defconfig" ;;
        pi3) echo "raspberrypi3_cam_64_defconfig" ;;
        *) echo "Invalid board: $1" >&2; return 1 ;;
    esac
}

if [ "$TARGET_BOARD" = "all" ] && { [ "$DO_MENUCONFIG" -eq 1 ] || [ "$DO_SAVEDEFCONFIG" -eq 1 ]; }; then
    echo "Error: --menuconfig and --savedefconfig require a single board (pi0 or pi3)." >&2
    exit 1
fi

if [ "$DO_TEST_RUST" -eq 1 ]; then
    echo "Running Rust unit tests for pi_cam_ctrl..."
    cargo test --manifest-path "${EXTERNAL_TREE}/package/pi_cam_ctrl/src/Cargo.toml"
fi

if [ ! -f "${BUILDROOT_DIR}/Makefile" ]; then
    echo "Cloning Buildroot (${BR_BRANCH})..."
    git clone --depth 1 -b "$BR_BRANCH" https://github.com/buildroot/buildroot.git "$BUILDROOT_DIR" || \
        git clone --depth 1 -b "$BR_BRANCH" https://git.buildroot.net/buildroot "$BUILDROOT_DIR"
fi

mkdir -p "$BR_DL_DIR"

if [ "$TARGET_BOARD" = "all" ]; then
    BOARDS="pi0 pi3"
else
    BOARDS="$TARGET_BOARD"
fi

for board in $BOARDS; do
    DEFCONFIG=$(defconfig_for_board "$board")
    OUTPUT_DIR="${REPO_ROOT}/output/${board}-cam"

    echo "========================================"
    echo " Board     : ${board}-cam"
    echo " Defconfig : ${DEFCONFIG}"
    echo " Output    : ${OUTPUT_DIR}"
    echo "========================================"

    if [ "$DO_CLEAN" -eq 1 ]; then
        rm -rf "$OUTPUT_DIR"
    fi

    if [ ! -f "${OUTPUT_DIR}/.config" ]; then
        echo "Configuring ${board}-cam (${DEFCONFIG})..."
        make -C "$BUILDROOT_DIR" \
            BR2_EXTERNAL="$EXTERNAL_TREE" \
            O="$OUTPUT_DIR" \
            BR2_DL_DIR="$BR_DL_DIR" \
            "$DEFCONFIG"
    fi

    if [ "$DO_MENUCONFIG" -eq 1 ]; then
        make -C "$BUILDROOT_DIR" BR2_EXTERNAL="$EXTERNAL_TREE" O="$OUTPUT_DIR" BR2_DL_DIR="$BR_DL_DIR" menuconfig
        exit 0
    fi

    if [ "$DO_SAVEDEFCONFIG" -eq 1 ]; then
        make -C "$BUILDROOT_DIR" BR2_EXTERNAL="$EXTERNAL_TREE" O="$OUTPUT_DIR" BR2_DL_DIR="$BR_DL_DIR" \
            savedefconfig BR2_DEFCONFIG="${EXTERNAL_TREE}/configs/${DEFCONFIG}"
        exit 0
    fi

    echo "Building ${board}-cam image..."
    make -C "$BUILDROOT_DIR" \
        BR2_EXTERNAL="$EXTERNAL_TREE" \
        O="$OUTPUT_DIR" \
        BR2_DL_DIR="$BR_DL_DIR"

    IMG="${OUTPUT_DIR}/images/sdcard.img"
    if [ -f "$IMG" ]; then
        OUT_IMG="${OUTPUT_DIR}/images/${board}-cam-sdcard.img"
        cp "$IMG" "$OUT_IMG"
        xz -T0 -6 -kf "$OUT_IMG"
        sha256sum "${OUT_IMG}" "${OUT_IMG}.xz" > "${OUT_IMG}.sha256"
        echo "========================================"
        echo " Build Complete (${board}-cam)!"
        echo " Image : ${OUT_IMG}"
        echo " XZ    : ${OUT_IMG}.xz"
        echo "========================================"
    fi
done
