# Pi Zero 2 W Camera Enclosure & Pan-Tilt Gimbal CAD (PLA + TPU)

Parametric **OpenSCAD 2021.01+** 3D-printable enclosure and two interchangeable pan-tilt gimbal options for the **Raspberry Pi Zero 2 W + OV5647 Rev 1.3** camera rig, tuned for the **Anycubic Kobra 3 V2** (`0.4 mm` nozzle, `0.20 mm` layer height).

Both versions share the **same `100.0 × 60.0 × 31.2 mm` base housing, cooling fan integration, exposed ports (including Mini-HDMI), TPU accessories, and protective camera front bezel** — swap just the lid and gimbal parts to switch between them.

---

## Rendered Previews & Cross-Sections

| Version A — Existing Nylon PTZ Bracket | Version B — Fully 3D-Printed Pan-Tilt |
| :---: | :---: |
| ![Version A Assembly Preview](renders/assembly_v1_preview.png) | ![Version B Assembly Preview](renders/assembly_v2_preview.png) |
| **Version A Cross-Section (`y = 21 mm`)** | **Version B Cross-Section (`y = 21 mm`)** |
| ![Version A Internal Section](stl/assembly_v1_section_front.png) | ![Version B Internal Section](stl/assembly_v2_section_front.png) |

**Verified internal clearances:**
- **Below Pi Zero 2 W PCB:** `5.0 mm` standoff clearance for underside `+5 V` / `GND` power solder pads.
- **Heatsink → `LD3007MS` 30×30×7 mm fan:** `3.1 mm` air gap above the `10.9 mm` heatsink (`1.9 mm` with optional `1.2 mm` TPU gasket).
- **Exposed ports:** Mini-HDMI, dual Micro-USB (`USB OTG` + `PWR IN` combined chamfered bay for wide plug collars), and microSD slot with thumb-pull relief.
- **Mounting:** 4× recessed TPU damping feet, 2× flush keyhole wall-mount slots, and a centered ¼"-20 hex-nut tripod pocket.

---

## Parts Matrix — Which STLs to Print

### Shared Parts (Print for Both Versions)
| STL File | Material | Qty | Orientation | Supports | Notes |
| :--- | :---: | :---: | :--- | :---: | :--- |
| [`stl/shared_base_enclosure.stl`](stl/shared_base_enclosure.stl) | **PLA** | 1 | Flat on bottom (`z = 0`) | **None** | Pi standoffs, ports, vents, keyhole & ¼"-20 nut boss |
| [`stl/shared_tpu_accessories.stl`](stl/shared_tpu_accessories.stl) | **TPU 95A** | 1 | Flat on build plate | **None** | 4× feet + 1× split power grommet + 1× 30 mm fan gasket |
| [`stl/v1_cam_bezel.stl`](stl/v1_cam_bezel.stl) | **PLA** | 1 | Front face down (`z = 0`) | **None** | Shared front shroud for `OV5647` Rev 1.3 |

### Version A — Reuse Existing Nylon Pan-Tilt Bracket (`37.2 × 33.1 mm` base, `38.6 × 35.7 mm` tilt plate)
| STL File | Material | Qty | Orientation | Supports | Notes |
| :--- | :---: | :---: | :--- | :---: | :--- |
| [`stl/v1_lid_existing_gimbal.stl`](stl/v1_lid_existing_gimbal.stl) | **PLA** | 1 | Underside down (`z = 0`) | Minimal (under lip only) | `37.6 × 33.5 mm` pocket + elongated M3 slots + center horn bore |
| [`stl/v1_cam_backplate.stl`](stl/v1_cam_backplate.stl) | **PLA** | 1 | Back face down (`z = 0`) | **None** | Bridges `21 × 12.5 mm` M2 camera to `22 mm` tilt-plate pattern |

### Version B — Fully 3D-Printed Dual-Supported Pan-Tilt (Reuses SG90 Servos & White Horns)
| STL File | Material | Qty | Orientation | Supports | Notes |
| :--- | :---: | :---: | :--- | :---: | :--- |
| [`stl/v2_lid_printed_pan_base.stl`](stl/v2_lid_printed_pan_base.stl) | **PLA** | 1 | Underside down (`z = 0`) | Minimal (under lip only) | Drop-in SG90 pan turret + open-top crescent thrust arches |
| [`stl/v2_pan_yoke.stl`](stl/v2_pan_yoke.stl) | **PLA** | 1 | Flat on yoke base (`z = 0`) | **None** | Underside white horn pocket + right Tilt SG90 + left M3 pivot |
| [`stl/v2_tilt_camera_cradle.stl`](stl/v2_tilt_camera_cradle.stl) | **PLA** | 1 | Back face down (`z = 0`) | **None** | Solid 4.5 mm back wall, right horn recess, left M3 self-tap |

*(Reference assembly & section renders/STLs are also saved under `stl/assembly_*.stl` and `renders/` — do **not** print `assembly_*` files.)*

---

## Anycubic Kobra 3 V2 Slicing Settings

| Setting | PLA Parts | TPU 95A Kit (`shared_tpu_accessories.stl`) |
| :--- | :--- | :--- |
| **Nozzle / Layer Height** | `0.4 mm` / `0.20 mm` | `0.4 mm` / `0.20 mm` |
| **Wall Loops** | `3–4` (use `4` on `v2_pan_yoke` & `v2_tilt_camera_cradle`) | `3` |
| **Infill** | `20%` Gyroid | `15%` Gyroid (or `25%` for firmer feet) |
| **Nozzle / Bed Temp** | `205–210 °C` / `60 °C` | `225 °C` / `50 °C` |
| **Print Speed** | `150–250 mm/s` (outer wall `100 mm/s`) | `25–35 mm/s` |
| **Retraction** | Default Kobra 3 V2 PLA profile | `0.6–1.0 mm` @ `25 mm/s` (direct-drive friendly) |
| **Supports** | Only tree/snug supports under lid alignment lip if needed | None |

---

## Fastener BOM

### Common (Both Versions)
- **4× M2.5 × 5–6 mm** pan-head screws — mount Pi Zero 2 W to internal standoffs
- **4× M3 × 10–12 mm** countersunk screws — attach lid to base screw towers
- **4× M3 × 12 mm** countersunk screws + nuts — mount `LD3007MS` 30×30×7 mm fan (and optional TPU gasket) to lid underside
- **4× M2 × 10–12 mm** pan/countersunk screws — sandwich `OV5647` Rev 1.3 + `v1_cam_bezel` onto backplate / cradle standoffs
- *(Optional)* **1× ¼"-20 UNC hex nut** (`7/16"` / `11.1 mm` AF) — drops into centered internal tripod boss

### Version A Only
- **4× M3 × 8–10 mm** screws + nuts (or existing bracket screws) — mount existing nylon pan-tilt base flange into lid plinth slots
- **4× M2 × 6 mm** countersunk/pan screws + nuts — mount `v1_cam_backplate` to the existing `38.6 × 35.7 mm` tilt plate (`22 mm` hole-to-hole) **before** attaching the camera PCB

### Version B Only
- **4× M2 × 6 mm** self-tapping / SG90 mounting screws — secure Pan SG90 (2×) and Tilt SG90 (2×)
- **1× M3 × 8–10 mm** pan-head screw — left passive pivot axle through `v2_pan_yoke` into `v2_tilt_camera_cradle`
- **2× SG90 white horns + horn screws** — 1× trimmed cross/2-arm horn (pan yoke underside) + 1× trimmed single-arm horn (tilt cradle right outer pocket); **no 3D-printed splines required**

---

## Assembly Notes

1. **Base & Power Harness:** Slide the split **TPU grommet** sideways over the USB-A power cable (no desoldering needed) and press it into the rear teardrop port. Mount the Pi Zero 2 W onto the 4× `5 mm` standoffs (`M2.5`), tuck the red parallel power splice into the right bay, and press the 4× **TPU feet** into the underside recesses.
2. **Cooling Fan & Lid:** Fasten the `LD3007MS` fan (with optional **TPU fan gasket**) to the lid underside with intake drawing cool air down through the slotted grille onto the green heatsink.
3. **CSI Ribbon & Servo Leads:** Feed the `150 mm` amber FPC ribbon out through the rounded right-side lid slot (`x = 90..94 mm`) and the servo leads through the rear slot (`y = 49..53.5 mm`). Fasten the lid with 4× M3 countersunk screws.
4. **Version A Camera Mount:** Bolt `v1_cam_backplate` to your existing nylon tilt plate (`22 mm` pattern) FIRST so screw heads sit flush inside the `3.2 mm` counterbores, then attach the `OV5647` PCB + `v1_cam_bezel` to the 4× M2 standoffs.
5. **Version B Servo Zeroing:** Before locking the horns onto the SG90 splines, power up `pi-cam-ctrl` and center both servos (`90°` / `1500 µs`). Seat the Pan yoke horn flat in the underside pocket, fasten the center horn screw from above, then insert the Tilt SG90 into the right upright, press the trimmed single-arm horn into the right face of `v2_tilt_camera_cradle`, secure the center horn screw, and install the left M3 passive pivot screw snug (still freely pivoting).

---

## Customizing Dimensions (`params.scad`)

All key dimensions live at the top of [`params.scad`](params.scad):
- `pi_heatsink_h` (`10.9`), `pi_so_h` (`5.0`)
- `v1_base_w` (`37.2`), `v1_base_d` (`33.1`), `v1_tilt_w` (`38.6`), `v1_tilt_h` (`35.7`), `v1_tilt_pitch` (`22.0`)
- `tol` (`0.25`), `m2_tap` (`1.85`), `m25_tap` (`2.35`), `m3_tap` (`2.80`) — adjust slightly if your filament prints tighter or looser
- `v2_yoke_inner_w` (`36.0`), `v2_tilt_axis_z` (`26.0`)

After editing, re-compile any `.scad` file in OpenSCAD (`F6` → Export STL) or regenerate via the `openscad_build_and_render` workflow.
