Pi Zero 2 W — Camera Streaming & Pan-Tilt Control Image
=======================================================

1. Hardware Wiring (2 Servos — Hardware PWM)
   - Pan Servo  (PWM0): Signal -> GPIO 12 (Physical Pin 32)
   - Tilt Servo (PWM1): Signal -> GPIO 13 (Physical Pin 33)
   - Power: Connect servo 5V & GND to a solid 5V 2.5A+ supply (or dedicated 5V
     rail) sharing a common GND with the Pi Zero 2 W.

2. Quick Configuration (edit cam.conf on this DATA drive)
   - Wi-Fi Client: Set WIFI_SSID and WIFI_PASS (or drop a wpa_supplicant wifi.conf).
   - Standalone AP: Set NET_MODE=ap (or leave NET_MODE=auto to connect to Wi-Fi
     and automatically fall back to AP "PiZero-Cam" / "picam1234" at 192.168.60.1).
   - Stream Mode:
       STREAM_MODE=webrtc  -> Mode A (default): HW H.264 WebRTC + RTSP + LL-HLS
       STREAM_MODE=mjpeg   -> Mode B: Pure-Rust HW MJPEG (/stream.mjpeg)

3. Access
   - Web UI & Pan/Tilt Control : http://<pi-ip>/
   - RTSP Stream (VLC / NVR)   : rtsp://<pi-ip>:8554/cam
   - WebRTC WHEP Endpoint      : http://<pi-ip>:8889/cam/whep
   - Pure-Rust MJPEG (Mode B)  : http://<pi-ip>/stream.mjpeg
   - SSH (root / root)         : ssh root@<pi-ip>  (run `cam-status` for health)
