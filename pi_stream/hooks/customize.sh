#!/bin/bash
set -euo pipefail

DEFAULT_BROWSER="${DEFAULT_BROWSER:-chromium}"

echo "[customize] Configuring locale, hostname, and users..."
sed -i 's/^# *en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen
locale-gen
update-locale LANG=en_US.UTF-8

echo "pi4-stream" > /etc/hostname
cat > /etc/hosts <<'EOF'
127.0.0.1	localhost
127.0.1.1	pi4-stream
::1		localhost ip6-localhost ip6-loopback
EOF

ln -sf /usr/share/zoneinfo/Europe/Berlin /etc/localtime
echo "Europe/Berlin" > /etc/timezone

echo "root:root" | chpasswd

if ! id -u media >/dev/null 2>&1; then
    useradd -m -s /bin/bash -G sudo,video,render,audio,input,bluetooth,netdev,plugdev media
fi
echo "media:stream" | chpasswd

mkdir -p /home/media/.config
cp -a /etc/skel/.config/. /home/media/.config/
chown -R media:media /home/media

echo "[customize] Setting permissions on scripts and services..."
chmod 0755 /usr/local/bin/pi-stream-resize.sh \
           /usr/local/bin/stream-apply-config.sh \
           /usr/local/bin/start-browser.sh \
           /usr/local/bin/stream-status
chmod 0755 /usr/share/pi-stream/apply_config.py \
           /usr/share/pi-stream/ble_prov.py \
           /usr/share/pi-stream/bt_agent.py \
           /usr/share/pi-stream/control_server.py \
           /usr/share/pi-stream/vpn_manager.py \
           /etc/NetworkManager/dispatcher.d/90-pi-stream-vpn
chmod 0644 /usr/share/pi-stream/config_util.py

mkdir -p /var/lib/pi-stream
if [ "$DEFAULT_BROWSER" = "chrome" ] && command -v google-chrome-stable >/dev/null 2>&1; then
    echo "chrome" > /var/lib/pi-stream/browser
elif command -v chromium >/dev/null 2>&1; then
    echo "chromium" > /var/lib/pi-stream/browser
elif command -v google-chrome-stable >/dev/null 2>&1; then
    echo "chrome" > /var/lib/pi-stream/browser
fi

echo "[customize] Enabling systemd units and user audio..."
for svc in \
    NetworkManager.service \
    bluetooth.service \
    avahi-daemon.service \
    ssh.service \
    greetd.service \
    earlyoom.service \
    pi-stream-resize.service \
    pi-stream-apply-config.service \
    pi-stream-control.service \
    pi-stream-ble-prov.service
do
    systemctl enable "$svc"
done

if systemctl list-unit-files seatd.service >/dev/null 2>&1; then
    systemctl enable seatd.service
fi

for unit in apt-daily.timer apt-daily-upgrade.timer NetworkManager-wait-online.service; do
    systemctl disable "$unit" 2>/dev/null || true
done

mkdir -p /var/lib/systemd/linger
touch /var/lib/systemd/linger/media
systemctl --global enable pipewire.socket pipewire-pulse.socket wireplumber.service 2>/dev/null || true

# Allow seat access for media if seatd group exists
if getent group seat >/dev/null 2>&1; then
    usermod -a -G seat media
fi

echo "[customize] Normalizing APT sources for live system updates..."
mkdir -p /etc/default
cat > /etc/default/google-chrome <<'EOF'
repo_add_once="false"
repo_reenable_on_distupgrade="false"
EOF

rm -f /etc/apt/sources.list /etc/apt/sources.list.d/google-chrome.list /etc/apt/sources.list.d/google-chrome.sources
mkdir -p /etc/apt/sources.list.d /etc/apt/preferences.d

cat > /etc/apt/sources.list.d/debian.sources <<'EOF'
Types: deb
URIs: http://deb.debian.org/debian
Suites: trixie trixie-updates
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg

Types: deb
URIs: http://deb.debian.org/debian-security
Suites: trixie-security
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
EOF

RPI_KEY="/usr/share/keyrings/raspberrypi-archive-keyring.pgp"
[ -f "$RPI_KEY" ] || RPI_KEY="/usr/share/keyrings/raspberrypi-archive-keyring.gpg"
cat > /etc/apt/sources.list.d/raspi.sources <<EOF
Types: deb
URIs: http://archive.raspberrypi.com/debian
Suites: trixie
Components: main
Signed-By: ${RPI_KEY}
EOF

cat > /etc/apt/preferences.d/99-raspi.pref <<'EOF'
Package: *
Pin: origin "archive.raspberrypi.com"
Pin-Priority: 600
EOF

if [ -f /usr/share/keyrings/google-chrome.gpg ]; then
    cat > /etc/apt/sources.list.d/google-chrome.sources <<'EOF'
Types: deb
URIs: https://dl.google.com/linux/chrome/deb/
Suites: stable
Components: main
Architectures: arm64
Signed-By: /usr/share/keyrings/google-chrome.gpg
EOF
fi

echo "[customize] Ensuring Pi 4 firmware, kernel, initramfs, and DTBs in /boot/firmware..."
mkdir -p /boot/firmware/overlays

if [ ! -e /boot/firmware/start4.elf ] && [ -d /usr/lib/raspi-firmware ]; then
    cp -a /usr/lib/raspi-firmware/* /boot/firmware/ 2>/dev/null || true
fi

if [ ! -e /boot/firmware/kernel8.img ]; then
    KVER_IMG="$(ls -1 /boot/vmlinuz-*-rpi-v8 2>/dev/null | sort -V | tail -n 1 || true)"
    [ -z "$KVER_IMG" ] && KVER_IMG="$(ls -1 /boot/vmlinuz-* 2>/dev/null | sort -V | tail -n 1 || true)"
    if [ -n "$KVER_IMG" ]; then
        cp "$KVER_IMG" /boot/firmware/kernel8.img
    fi
fi

if [ -z "$(ls -1 /boot/initrd.img-* 2>/dev/null || true)" ]; then
    update-initramfs -c -k all || true
fi

if [ ! -e /boot/firmware/initramfs8 ]; then
    INITRD_IMG="$(ls -1 /boot/initrd.img-*-rpi-v8 2>/dev/null | sort -V | tail -n 1 || true)"
    [ -z "$INITRD_IMG" ] && INITRD_IMG="$(ls -1 /boot/initrd.img-* 2>/dev/null | sort -V | tail -n 1 || true)"
    if [ -n "$INITRD_IMG" ]; then
        cp "$INITRD_IMG" /boot/firmware/initramfs8
    fi
fi

if [ ! -e /boot/firmware/bcm2711-rpi-4-b.dtb ]; then
    DTB_FILE="$(find /usr/lib /lib -name 'bcm2711-rpi-4-b.dtb' 2>/dev/null | head -n 1 || true)"
    if [ -n "$DTB_FILE" ]; then
        DTB_DIR="$(dirname "$DTB_FILE")"
        cp -a "${DTB_DIR}"/*.dtb /boot/firmware/ 2>/dev/null || true
        if [ -d "${DTB_DIR}/overlays" ]; then
            cp -a "${DTB_DIR}/overlays/." /boot/firmware/overlays/
        elif [ -d "${DTB_DIR}/../overlays" ]; then
            cp -a "${DTB_DIR}/../overlays/." /boot/firmware/overlays/
        fi
    fi
fi

# Configure /etc/default/raspi-firmware for Raspberry Pi OS z50-raspi-firmware hooks
cat > /etc/default/raspi-firmware <<'EOF'
KERNEL=auto
INITRAMFS=auto
EOF

echo "[customize] Cleaning image caches..."
apt-get clean
rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb /tmp/* /var/tmp/*
: > /etc/machine-id
rm -f /var/lib/dbus/machine-id
