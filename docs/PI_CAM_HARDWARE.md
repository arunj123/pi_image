# Pi Zero 2 W Camera & Pan-Tilt Hardware Setup

Complete hardware reference, bill of materials, verified wiring/pinout, and power architecture for the `pi_cam` Raspberry Pi Zero 2 W streaming camera and 2-axis pan-tilt rig.

---

## Overview & Setup Photos

| Top View | Underside View |
| :---: | :---: |
| ![Pi Zero 2 W Camera & Pan-Tilt Setup — Top View](images/pi_cam_setup_top.jpg) | ![Pi Zero 2 W Camera & Pan-Tilt Setup — Underside View](images/pi_cam_setup_bottom.jpg) |

---

## Bill of Materials (BOM)

| Component | Specification / Notes |
| :--- | :--- |
| **SBC** | Raspberry Pi Zero 2 W (2021, unpopulated 40-pin GPIO header with direct-soldered leads) |
| **Storage** | SanDisk Ultra 32 GB microSDHC card |
| **Camera Sensor** | Raspberry Pi Camera Module Rev 1.3 (`OV5647`, 5 MP, 2592×1944 10-bit GBRG) |
| **Camera Ribbon** | 150 mm 22-pin-to-15-pin orange/amber Kapton FPC cable (`HBV-Raspberry-150FPC`) |
| **Pan-Tilt Mechanism** | 2-axis black plastic pan/tilt bracket with 2× SG90 micro servos (brown = GND, red = +5 V, yellow/orange = PWM signal) |
| **Thermal Management** | Green anodized aluminum gridded heatsink on RP3A0-AU SiP + 30×30×7 mm 5 V DC brushless cooling fan (`LD3007MS`, DC 5 V 0.20 A) |
| **Power Harness** | Custom USB Type-A male plug (with hot-glue strain relief) feeding a 2-way red insulated parallel splice bus (+5 V red / GND black) |

---

## Verified Wiring & Pinout

Pins verified visually against the build photos and aligned with [`pi_cam/board/pi0/config.txt`](../pi_cam/board/pi0/config.txt):

| Signal / Rail | Wire Color | Destination on Pi Zero 2 W / Bus | Notes |
| :--- | :--- | :--- | :--- |
| **Cooling Fan (`LD3007MS`) +5 V** | Red | GPIO Header **Physical Pin 4 (`5V`)** | Always-on active cooling |
| **Cooling Fan (`LD3007MS`) GND** | Black | GPIO Header **Physical Pin 6 (`GND`)** | Common ground return |
| **Pan Servo Signal** | Yellow/Orange | GPIO Header **Physical Pin 32 (`GPIO 12` / `PWM0`)** | `dtoverlay=pwm-2chan,pin=12,func=4` |
| **Tilt Servo Signal** | Yellow/Orange | GPIO Header **Physical Pin 33 (`GPIO 13` / `PWM1`)** | `dtoverlay=pwm-2chan,pin2=13,func2=4` |
| **Pi Zero 2 W +5 V Input** | Red | Underside **+5 V power test pad** behind `PWR IN` micro-USB port | Fed from USB-A parallel splice bus |
| **Pi Zero 2 W GND Input** | Black | Underside **GND test pad** behind `PWR IN` micro-USB port | Shared common ground with servos & USB-A plug |
| **Pan & Tilt Servo Power** | Red (+5 V) / Brown (GND) | **USB-A 5 V / GND parallel splice bus** | Upstream of the Pi's GPIO header |
| **CSI-2 Camera** | FPC Ribbon | Pi Zero 2 W 22-pin mini-CSI connector → Camera Rev 1.3 15-pin CSI connector | Via `HBV-Raspberry-150FPC` cable |

---

## Power Architecture & Solder Close-Ups

| Top-Side GPIO & CSI Connections | Underside Power Pads & Splice Bus |
| :---: | :---: |
| ![Top-side GPIO solder joints, cooling fan, heatsink, PWM leads, and CSI ribbon](images/pi_cam_wiring_top.jpg) | ![Underside +5 V and GND power test-pad solder joints and red insulated splice bus](images/pi_cam_wiring_bottom.jpg) |

### Key Design Benefits

1. **Isolated High-Current Servo Rail:** Parallel servo power distribution keeps peak SG90 stall and inrush currents off the Pi's GPIO header traces while maintaining a shared common GND reference for the 3.3 V hardware PWM control signals.
2. **Unobstructed Micro-USB Ports *(Data-Only Cable Required!)*:** Soldering 5 V and GND directly to the underside test pads behind `PWR IN` leaves both micro-USB ports physically clear — allowing the `USB` OTG port to connect to a host PC for USB gadget serial (`ttyGS0`) and `DATA` Mass Storage (`cam.conf` / `wifi.conf`).

> **CRITICAL Electrical Safety Warning — `USB OTG` 5 V Back-Powering Hazard**
> On the Raspberry Pi Zero 2 W, the `USB OTG` port's VBUS pin, `PWR IN`, GPIO `5V` (Pins 2/4), and underside pad `PP1` are **directly tied together with no diode or isolation**.
> - **Never connect a standard USB data+power cable to `USB OTG` while the external USB-A power harness is plugged in** — the two 5 V supplies will fight/back-feed each other.
> - **Do not leave the harness unplugged and expect a PC USB port to run both SG90 servos + fan** — peak inrush/stall currents will trip or brown out the PC port.
> - **Always use a data-only Micro-USB cable (5 V wire cut or USB power blocker inline)** when connecting `USB OTG` to a PC for serial/mass-storage access.

> **Power & Reliability Notes**
> - Use a solid **5 V ≥ 2.5 A** USB power supply to avoid under-voltage throttling or brown-outs when both servos move under load alongside Wi-Fi and H.264 encoding.
> - Optionally add a **470–1000 µF electrolytic decoupling capacitor** across the 5 V / GND servo bus to absorb simultaneous servo startup/stall spikes.
> - **Mandatory before enclosing:** Insulate the exposed copper strands on the direct-soldered servo signal leads at Physical Pins 32 and 33 (particularly Pin 33) with heat-shrink tubing or neutral-cure silicone / hot-glue strain relief, and cover the underside `PP1`/`PP6` solder pads with Kapton tape.

---

## Software Configuration Cross-Reference

- Boot & hardware overlays: [`../pi_cam/board/pi0/config.txt`](../pi_cam/board/pi0/config.txt)
  - `dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4` — enables hardware PWM0 (GPIO 12 / Pan) and PWM1 (GPIO 13 / Tilt)
  - `camera_auto_detect=1` — auto-probes `OV5647` Rev 1.3 via `libcamera` / Unicam
  - `dtoverlay=dwc2,dr_mode=peripheral` — exposes USB gadget serial (`ttyGS0`) + `DATA` Mass Storage on the `USB` OTG port
- User wiring & `DATA/cam.conf` quick guide: [`../pi_cam/board/pi0/overlay/mnt/data/README.txt`](../pi_cam/board/pi0/overlay/mnt/data/README.txt)

---

## 3D-Printed Enclosure & Pan-Tilt Gimbal CAD

Parametric OpenSCAD **PETG / PLA + TPU 95A** enclosure designs (tuned for **Anycubic Kobra 3 V2**, all 8 printable parts **100% support-free**) are located in [`../cad/pi_cam_enclosure/README.md`](../cad/pi_cam_enclosure/README.md):
- **Version A:** Reuses the existing `37.2 × 33.1 mm` / `38.6 × 35.7 mm` nylon pan-tilt bracket with a custom `3.5 mm` counterbored camera adapter backplate and clamping front bezel.
- **Version B:** Fully 3D-printed dual-supported pan-tilt yoke & `7.5 mm`-back-wall camera cradle reusing the SG90 servos and white horns (no printed splines, cleared boss stackup, rearward tilt servo, retained pan horn web).
- Shared `100 × 60 × 31.2 mm` base housing with upward lid alignment rim, rounded-rectangle Mini-HDMI / Dual Micro-USB / deep microSD cutouts, top-open rear power U-notch (no desoldering), `LD3007MS` cooling fan grille (`3.1 mm` air gap above `10.9 mm` heatsink), shrouded keyhole wall slots (`58 mm` spacing), captive side-loading ¼"-20 tripod nut pocket, internal zip-tie anchor, and TPU feet/U-grommet/gasket.
- **Recommended material:** **PETG** (or **ASA** for sunlit window placement) for lids, yoke, cradle, and base; PLA is acceptable only for cool indoor test fits.
