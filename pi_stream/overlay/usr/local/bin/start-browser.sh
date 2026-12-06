#!/bin/sh
set -u

HOME_URL="http://127.0.0.1:8080"
HEALTH_URL="http://127.0.0.1:8080/api/health"
STATE_BROWSER="/var/lib/pi-stream/browser"
PAUSE_SENTINEL="/run/pi-stream/pause-browser"

# Wait briefly for local pi-stream-control server so the start page loads cleanly
i=0
while [ "$i" -lt 24 ]; do
    if curl -sf --max-time 1 "$HEALTH_URL" >/dev/null 2>&1; then
        break
    fi
    i=$((i + 1))
    sleep 0.25
done

pick_browser() {
    req="chromium"
    if [ -r "$STATE_BROWSER" ]; then
        val="$(tr -d '[:space:]' < "$STATE_BROWSER")"
        [ -n "$val" ] && req="$val"
    fi

    if [ "$req" = "chrome" ]; then
        if command -v google-chrome-stable >/dev/null 2>&1; then
            echo "chrome"
            return
        elif command -v google-chrome >/dev/null 2>&1; then
            echo "chrome"
            return
        fi
    fi

    if command -v chromium >/dev/null 2>&1; then
        echo "chromium"
        return
    fi
    if command -v google-chrome-stable >/dev/null 2>&1 || command -v google-chrome >/dev/null 2>&1; then
        echo "chrome"
        return
    fi
    echo "none"
}

clear_crash_flags() {
    pref_file="$1"
    if [ -f "$pref_file" ]; then
        sed -i \
            -e 's/"exit_type":"Crashed"/"exit_type":"Normal"/g' \
            -e 's/"exited_cleanly":false/"exited_cleanly":true/g' \
            "$pref_file" 2>/dev/null || true
    fi
}

while true; do
    while [ -f "$PAUSE_SENTINEL" ]; do
        sleep 0.5
    done

    CHOICE="$(pick_browser)"
    if [ "$CHOICE" = "none" ]; then
        sleep 5
        continue
    fi

    RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
    CACHE_DIR="${RUNTIME_DIR}/browser-cache/${CHOICE}"
    mkdir -p "$CACHE_DIR"

    if [ "$CHOICE" = "chrome" ]; then
        BIN="google-chrome-stable"
        command -v "$BIN" >/dev/null 2>&1 || BIN="google-chrome"
        PREF="${HOME}/.config/google-chrome/Default/Preferences"
        clear_crash_flags "$PREF"
        "$BIN" \
            --ozone-platform=wayland \
            --enable-features=UseOzonePlatform \
            --ignore-gpu-blocklist \
            --enable-gpu-rasterization \
            --start-maximized \
            --no-first-run \
            --no-default-browser-check \
            --disable-session-crashed-bubble \
            --password-store=basic \
            --disk-cache-dir="$CACHE_DIR" \
            --disk-cache-size=134217728 \
            "$HOME_URL" || true
    else
        BIN="chromium"
        PREF="${HOME}/.config/chromium/Default/Preferences"
        clear_crash_flags "$PREF"
        "$BIN" \
            --ozone-platform=wayland \
            --enable-features=UseOzonePlatform \
            --ignore-gpu-blocklist \
            --enable-gpu-rasterization \
            --enable-zero-copy \
            --start-maximized \
            --no-first-run \
            --no-default-browser-check \
            --disable-session-crashed-bubble \
            --password-store=basic \
            --disk-cache-dir="$CACHE_DIR" \
            --disk-cache-size=134217728 \
            "$HOME_URL" || true
    fi

    sleep 1
done
