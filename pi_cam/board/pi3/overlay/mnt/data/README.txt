Raspberry Pi 3 Model B+ (2017) — IR Camera Streaming & Pan-Tilt Image
======================================================================

1. IR Camera Setup (IR LEDs & Photoresistors / LDRs)
   - Plug the CSI ribbon cable into the Pi 3B+ CAMERA port (between HDMI and 3.5mm jack).
   - Dual IR LED boards with onboard photoresistors (LDRs) switch on/off automatically
     in hardware based on ambient light (adjust the tiny potentiometer on each LED board
     to set the dark threshold).
   - Power Supply: IR LEDs draw extra current from the 3.3V rail; use a solid 5V 2.5A+
     power supply for the Pi 3B+.
   - NoIR Tuning: `CAM_TUNING=auto_noir` is enabled by default in cam.conf so libcamera
     loads the sensor's NoIR tuning profile (e.g. ov5647_noir.json / imx219_noir.json).
   - Night Vision B&W: Toggle "IR Night B&W" live in the Web UI (or set CAM_NIGHT_MODE=1
     in cam.conf) for crisp monochrome night vision under 850nm IR LEDs.
   - Clone Sensors: If your third-party IR camera does not auto-detect, edit config.txt
     on Partition 1 (BOOT), set `camera_auto_detect=0`, and uncomment `dtoverlay=ov5647`
     or `dtoverlay=imx219`.

2. Hardware Wiring (Optional 2-Servo Hardware PWM Pan/Tilt)
   - Pan Servo  (PWM0): Signal -> GPIO 12 (Physical Pin 32)
   - Tilt Servo (PWM1): Signal -> GPIO 13 (Physical Pin 33)
   - Power: Connect servo 5V & GND to a dedicated 5V rail sharing common GND with Pi 3B+.

3. Quick Configuration (edit cam.conf on this DATA drive)
   - Ethernet: Plug an Ethernet cable into the Pi 3B+ for automatic DHCP on eth0.
   - Wi-Fi Client: Set WIFI_SSID and WIFI_PASS (or drop a wpa_supplicant wifi.conf).
   - Standalone AP: Set NET_MODE=ap (or leave NET_MODE=auto without Ethernet/Wi-Fi to
     fall back to AP "Pi3-Cam" / "picam1234" at 192.168.60.1).
   - Stream Mode:
       STREAM_MODE=webrtc  -> Mode A (default): HW H.264 WebRTC + RTSP + LL-HLS
       STREAM_MODE=mjpeg   -> Mode B: Pure-Rust HW MJPEG (/stream.mjpeg)

4. Access
   - Web UI & IR/Pan-Tilt Control : http://<pi-ip>/
   - RTSP Stream (VLC / NVR)      : rtsp://<pi-ip>:8554/cam
   - WebRTC WHEP Endpoint         : http://<pi-ip>:8889/cam/whep
   - Pure-Rust MJPEG (Mode B)     : http://<pi-ip>/stream.mjpeg
   - SSH (root / root)            : ssh root@<pi-ip>  (run `cam-status` for health)
