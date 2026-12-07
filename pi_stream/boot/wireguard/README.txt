Pi 4 Stream Hub — WireGuard VPN Profiles
==========================================

1. Copy one or more WireGuard .conf files (for example: in-mum.conf, in-del.conf
   from Surfshark Manual setup -> Router -> WireGuard) into this "wireguard" folder
   on PI_BOOT.
2. Open stream.conf on PI_BOOT and set:
     VPN_PROFILE=in-mum
   (or in-del, auto to pick the first profile alphabetically, or off).
3. By default VPN_SYNC_TIMEZONE=1 automatically switches the system/browser
   timezone and regional Accept-Language to match the active VPN server (e.g.
   Asia/Kolkata for Mumbai/Delhi) and restores TIMEZONE when VPN is turned off.
4. You can also switch profiles, toggle region sync, or upload additional .conf
   files anytime in the Web Control Panel:
     http://127.0.0.1:8080  (on the Pi)
     http://pi4-stream.local:8080  (from phone/PC on your Wi-Fi)

Security note: WireGuard .conf files contain your private key — never commit or
share them publicly.
