# Pi Zero 2 W Camera Enclosure & Pan-Tilt Gimbal CAD (PETG / PLA + TPU)

Parametric **OpenSCAD 2021.01+** 3D-printable enclosure and two interchangeable pan-tilt gimbal options for the **Raspberry Pi Zero 2 W + OV5647 Rev 1.3** camera rig, tuned for the **Anycubic Kobra 3 V2** (`0.4 mm` nozzle, `0.20 mm` layer height). **All 9 enclosure/gimbal parts plus the optional calibration coupon (10 printable STLs total) print flat with zero supports.**

Both versions share the **same `100.0 × 60.0 × 31.2 mm` base housing (with upward `1.2 mm` alignment rim), cooling fan integration, rounded-rectangle exposed ports (including Mini-HDMI & deep microSD relief), no-desolder rear power U-notch & open rear lid servo slot, TPU accessories, and PCB-clamping camera front bezel** — swap just the lid and gimbal parts to switch between them.

> **Material Recommendation:** Print structural parts — especially **lids, `v1_cam_backplate`, `v2_pan_yoke`, and `v2_tilt_camera_cradle`** — in **PETG** (or **ASA** for sunlit windows). Standard PLA ($T_g \approx 55\text{–}60\ ^\circ\text{C}$) can creep under servo preload, tripod clamping, and M2 self-tap stress near the `~48 °C` observed streaming temperature.

---

## Rendered Previews & Cross-Sections

| Version A — Existing Nylon PTZ Bracket | Version B — Fully 3D-Printed Pan-Tilt |
| :---: | :---: |
| ![Version A Assembly Preview](renders/assembly_v1_preview.png) | ![Version B Assembly Preview](renders/assembly_v2_preview.png) |
| **Version A Cross-Section (`y = 21 mm`)** | **Version B Cross-Section (`y = 21 mm`)** |
| ![Version A Internal Section](stl/assembly_v1_section_front.png) | ![Version B Internal Section](stl/assembly_v2_section_front.png) |

**Verified internal clearances & key improvements (review-fix revision):**
- **Below Pi Zero 2 W PCB:** `5.0 mm` standoff clearance for underside `+5 V` / `GND` power solder pads.
- **Heatsink → `LD3007MS` 30×30×7 mm fan:** `3.1 mm` air gap above the `10.9 mm` heatsink (`1.9 mm` with optional `1.2 mm` TPU gasket).
- **No-desolder assembly:** Top-open rear power U-notch (`x = 82.0 mm`, `z = 14.0..29.6 mm`) paired with a U-shaped split TPU grommet (`45°` bevel, `Ø3.2 mm` bore) + rear-open lid servo wire slot (`x = 62..73 mm`).
- **Exposed ports:** Rounded-rectangle Mini-HDMI (`16.5 × 9.5 mm`, `1.4 mm` outer recess), combined Dual Micro-USB (`26.5 × 9.0 mm`, `1.4 mm` outer recess), and microSD slot with deep `1.6 mm` thumb-pull relief.
- **Mounting & safety:** 4× recessed TPU damping feet (`Ø12.2 mm` press-fit studs), 2× symmetric shrouded keyhole wall-mount slots (`58 mm` spacing at `x = 21, 79 mm`), captive `+X` side-loading ¼"-20 hex-nut tripod pocket (`x = 50..72 mm` drop-in well, `z = 1.2..7.0 mm` for standard `5.56 mm` nuts and `4.5–5.5 mm` QR screws), and internal zip-tie anchor bridge (`88, 38 mm`).
- **100% support-free flat lids:** Alignment rim moved onto the base top edge; redundant `3.5 mm` corner fan pegs removed; chamfered CSI ribbon exit slot (`0.6 mm` bellmouth top & bottom).

---

## Parts Matrix — Which STLs to Print

### Shared Parts (Print for Both Versions)
| STL File | Material | Qty | Orientation | Supports | Notes |
| :--- | :---: | :---: | :--- | :---: | :--- |
| [`stl/shared_base_enclosure.stl`](stl/shared_base_enclosure.stl) | **PETG** *(or PLA)* | 1 | Flat on bottom (`z = 0`) | **None** | Upward `1.2 mm` rim, rounded ports, U-notch, shrouded keyholes, captive ¼"-20 boss, zip-tie bridge |
| [`stl/shared_tpu_accessories.stl`](stl/shared_tpu_accessories.stl) | **TPU 95A** | 1 | Flat on build plate | **None** | 4× press-fit feet + 1× U-shaped split grommet (`45°` bead) + 1× 30 mm fan gasket |
| [`stl/v1_cam_bezel.stl`](stl/v1_cam_bezel.stl) | **PETG** *(or PLA)* | 1 | Front face down (`z = 0`) | **None** | Shared shroud for `OV5647` Rev 1.3 with 4× internal `Ø4.8 mm` M2 PCB-clamping sleeves (`1.75 mm` walls) |
| [`stl/test_pilot_coupon.stl`](stl/test_pilot_coupon.stl) | **PETG** *(or PLA)* | 1 *(optional)* | Flat (`z = 0`) | **None** | `52 × 24 × 8 mm` calibration strip: M2/M2.5/M3 `6 mm` blind tap pilots (`1.70 / 2.20 / 2.65 mm`, `0.4 mm` chamfer) + clearance through-holes (`2.30 / 2.80 / 3.30 mm`) |

### Version A — Reuse Existing Nylon Pan-Tilt Bracket (`37.2 × 33.1 mm` base, `38.6 × 35.7 mm` tilt plate)
| STL File | Material | Qty | Orientation | Supports | Notes |
| :--- | :---: | :---: | :--- | :---: | :--- |
| [`stl/v1_lid_existing_gimbal.stl`](stl/v1_lid_existing_gimbal.stl) | **PETG** | 1 | Flat underside down (`z = 0`) | **None** | `37.6 × 33.5 mm` pocket + `6.0 × 5.2 mm` M3 slots at `±14.8 × ±14.0` (matches measured `32.5 × 31.5 mm` outer holes) |
| [`stl/v1_cam_backplate.stl`](stl/v1_cam_backplate.stl) | **PETG** | 1 | Back face down (`z = 0`) | **None** | `34 × 35 × 3.5 mm` solid plate, `4.5 mm` M2 standoffs, true `5.7 mm` blind pilot holes (zero counterbore overlap) |

### Version B — Fully 3D-Printed Dual-Supported Pan-Tilt (Reuses SG90 Servos & White Horns)
| STL File | Material | Qty | Orientation | Supports | Notes |
| :--- | :---: | :---: | :--- | :---: | :--- |
| [`stl/v2_lid_printed_pan_base.stl`](stl/v2_lid_printed_pan_base.stl) | **PETG** | 1 | Flat underside down (`z = 0`) | **None** | SG90 pan turret (full-height `-X` open cable slot, `±7.7 mm` clamp pilots) + `35.3 mm` thrust arches clearing measured `23.5 mm` case / `4.3 mm` boss / `H = 9.0 mm` horn |
| [`stl/v2_pan_clamp.stl`](stl/v2_pan_clamp.stl) | **PETG** | 1 | Flat (`z = 0`) | **None** | `4.4 × 21.0 × 2.5 mm` strap straddling the `-X` open cable slot (`2× M2` at `y = ±7.7 mm`, clears `±6.1 mm` flange) |
| [`stl/v2_pan_yoke.stl`](stl/v2_pan_yoke.stl) | **PETG** | 1 | Flat on yoke base (`z = 0`) | **None** | `6.5 mm` base, `3.2 mm` horn pocket (`4.0 mm` hub), open `Ø6.4 mm` stock-screw hole, `4.3 × 2.3 mm` X-slots at `±10.5 mm` (6-hole horn), `inner_r = 23.2 mm` for `H = 9.0 mm` |
| [`stl/v2_tilt_camera_cradle.stl`](stl/v2_tilt_camera_cradle.stl) | **PETG** | 1 | Back face down (`z = 0`) | **None** | Solid `7.5 mm` back wall enclosing left M3 pivot, true `5.7 mm` M2 camera pilots, `1.3 mm` rim under horn hub, M2 horn-arm lock |

*(Reference assembly & section renders/STLs are saved under `stl/assembly_*.stl` and `renders/` — do **not** print `assembly_*` files.)*

---

## Anycubic Kobra 3 V2 Slicing Settings

| Setting | PETG *(Recommended)* | PLA *(Indoor Prototype)* | TPU 95A Kit (`shared_tpu_accessories.stl`) |
| :--- | :--- | :--- | :--- |
| **Nozzle / Layer Height** | `0.4 mm` / `0.20 mm` | `0.4 mm` / `0.20 mm` | `0.4 mm` / `0.20 mm` |
| **Wall Loops** | `3–4` (`4` on yoke & cradle) | `3–4` (`4` on yoke & cradle) | `3` |
| **Infill** | `20–25%` Gyroid | `20%` Gyroid | `15%` Gyroid (`25%` firmer feet) |
| **Nozzle / Bed Temp** | `235–245 °C` / `75–80 °C` | `205–210 °C` / `60 °C` | `225 °C` / `50 °C` |
| **Print Speed** | `100–160 mm/s` (outer `70 mm/s`) | `150–250 mm/s` (outer `100 mm/s`) | `25–35 mm/s` |
| **Retraction** | Default Kobra 3 V2 PETG profile | Default Kobra 3 V2 PLA profile | `0.6–1.0 mm` @ `25 mm/s` |
| **Supports** | **None** | **None** | **None** |

---

## Fastener BOM

### Common (Both Versions)
- **4× M2.5 × 5–6 mm** pan-head screws — mount Pi Zero 2 W to internal standoffs (`m25_tap = 2.20 mm`)
- **4× M3 × 10–12 mm** countersunk screws — attach flat lid to base screw towers (`m3_tap = 2.65 mm`)
- **4× M3 × 14–16 mm** countersunk screws + nuts — mount `LD3007MS` 30×30×7 mm fan + `1.2 mm` TPU gasket to lid underside *(M3×12 leaves insufficient nut engagement with gasket)*
- **4× M2 × 12 mm** countersunk screws — clamp `OV5647` Rev 1.3 + `v1_cam_bezel` internal sleeves onto backplate / cradle standoffs (`5.7 mm` blind pilot depth leaves `1.2 mm` tip margin)
- *(Optional)* **1× ¼"-20 UNC hex nut** (`7/16"` / `11.11 mm` AF) — slides sideways from `+X` into the captive internal tripod pocket (`z = 1.2..7.0 mm`)
- *(Optional)* **1× 2.5 mm nylon zip tie** — anchors the incoming USB-A power cable to the internal bridge at `(88, 38)`

### Version A Only
- **4× M3 × 8–10 mm** screws + flat washers (under **both screw heads AND nuts**) + nuts — mount existing nylon pan-tilt base flange through lid `6.0 × 5.2 mm` slots
- **4× M2 × 8 mm** countersunk/pan screws + nuts — mount `v1_cam_backplate` to the existing `38.6 × 35.7 mm` tilt plate (`22 mm` hole-to-hole) **before** attaching the camera PCB *(M2×6 is too short once stacked with plate + bracket + nut)*

### Version B Only
- **1× M2 × 6 mm** self-tapping / SG90 mounting screw — secure Pan SG90 `+X` shaft-end ear into lid turret
- **2× M2 × 8–10 mm** self-tapping screws — fasten `v2_pan_clamp` across the `-X` open cable slot at `y = ±7.7 mm` (`M2 × 10 mm` recommended for deeper `5 mm` thread bite)
- **2× M2 × 6 mm** pan-head screws — bolt `v2_pan_yoke` rigidly onto the 6-hole 2-arm white pan horn via the `±9.5..11.5 mm` X-slots (`4.3 × 2.3 mm`, no drilling needed)
- **2× M2 × 10 mm** machine screws + nuts — bolt Tilt SG90 flange to right upright *(M2×8 ends almost flush with the nut)*
- **1× M3 × 8–10 mm** pan-head screw — left passive pivot axle through `v2_pan_yoke` into `v2_tilt_camera_cradle`
- **1× M2 × 5–6 mm** self-tapping screw — locks the Tilt SG90 trimmed single-arm horn into the right face of `v2_tilt_camera_cradle`
- **2× SG90 white horns + stock pan center horn screw** — 1× trimmed cross/2-arm horn (pan yoke underside, stock short screw reaches straight through `Ø6.4 mm` center hole) + 1× trimmed single-arm horn (tilt cradle right pocket); **no 3D-printed splines required**

---

## Pre-Print Caliper & Test Checks

1. **Self-tap test coupon:** Pilot diameters are tightened to `m2_tap = 1.70 mm`, `m25_tap = 2.20 mm`, `m3_tap = 2.65 mm`. Print [`stl/test_pilot_coupon.stl`](stl/test_pilot_coupon.stl) (includes both `6 mm` blind tap pilots with `0.4 mm` lead-in chamfers and `2.30 / 2.80 / 3.30 mm` clearance through-holes) in your chosen filament to confirm crisp thread bite before printing the full housing. *(Tip: the camera screws thread into `4.8 mm` posts which split more easily than the solid coupon — if M2 feels tight, bump `m2_tap` to `1.75 mm` and recompile.)*
2. **Version A bracket pitch:** Lid slots are matched to your measured `32.5 × 31.5 mm` outer-to-outer (`~29.5 × 28.5 mm` center-to-center) holes (`26.6..32.6` X × `25.8..30.2` Y for M3; use flat washers under both heads and nuts).
3. **Version B SG90 stackup (finalized):** Updated to your caliper measurements — **`23.5 mm`** blue case height, **`4.3 mm`** blue gear boss, **`H = 9.0 mm`** flat case top to fitted white horn top, and **`T = 32.1 mm`** overall (`v2_turret_base_z = 22.8 mm`, `v2_thrust_top_z = 35.3 mm`, `v2_yoke_inner_r = 23.2 mm`). Clamp holes sit at `y = ±7.7 mm` (`21.0 mm` strap) cleanly clear of the `±6.1 mm` SG90 flange, and pan horn X-slots span `±9.5..11.5 mm` to match the 6-hole 2-arm white horn.

---

## Assembly Notes

1. **Electrical prep (mandatory before closing):** Insulate exposed copper strands on GPIO Pins 32/33 (heat-shrink or neutral-cure silicone/hot glue) and cover underside `PP1`/`PP6` pads with Kapton tape. Use a **USB data-only cable / 5 V power blocker** whenever connecting `USB OTG` to a PC while external power is attached — see [`../../docs/PI_CAM_HARDWARE.md`](../../docs/PI_CAM_HARDWARE.md).
2. **Base & no-desolder power harness:** Slide the `1/4"-20` hex nut sideways (`+X`) into the captive tripod boss if needed. Mount the Pi Zero 2 W on the 4× `5 mm` standoffs (`M2.5`), press the U-shaped **TPU split grommet** sideways over the red+black cable, drop it straight down into the rear U-notch, and zip-tie the lead to the internal bridge at `(88, 38)`. Press the 4× **TPU feet** into the underside recesses (optional drop of CA glue).
3. **Cooling fan & lid:** Fasten the `LD3007MS` fan (with optional `1.2 mm` **TPU fan gasket**) to the lid underside using `M3 × 14–16 mm` countersunk screws + nuts. Consider orienting the fan with its lead corner facing the GPIO header (`+Y`) and evaluate **exhaust** orientation to reduce dust and heatsink hub dead-zone effects.
4. **CSI ribbon & servo leads:** Drop the pre-soldered servo leads straight into the rear-open lid slot (`x = 62..73 mm`) and thread the unplugged `150 mm` amber FPC ribbon through the chamfered right-side slot (`x = 90..94 mm`). Seat the flat lid inside the base's `1.2 mm` rim and fasten with 4× M3 countersunk screws.
5. **Version A camera mount:** Bolt `v1_cam_backplate` to the nylon tilt plate (`22 mm` pattern) FIRST, then clamp the `OV5647` PCB + `v1_cam_bezel` using 4× `M2 × 12 mm` countersunk screws.
6. **Version B pan/tilt assembly & ribbon sweep check:**
   - Center both SG90s electrically (`90°` / `1500 µs`) before locking horns.
   - Drop the pre-soldered Pan SG90 straight down into the lid turret with its tail cable sliding freely down the full-height **`-X` open slot**. Secure the `+X` ear (`1× M2 × 6 mm`) and bolt `v2_pan_clamp` across the `-X` slot (`2× M2 × 8–10 mm` at `y = ±7.7 mm`).
   - Seat the trimmed white pan horn into the `3.2 mm` deep `v2_pan_yoke` underside pocket, drive the **stock short horn screw** straight down through the open `Ø6.4 mm` center hole, and lock the 6-hole horn arms with `2× M2 × 6 mm` screws through the `±9.5..11.5 mm` X-slots.
   - Bolt the Tilt SG90 to the **outer** face of the right upright (`2× M2 × 10 mm` + nuts) with its **body tail pointing rearward (`+Y`)**. Press the trimmed single-arm horn into the right outer recess of `v2_tilt_camera_cradle`, secure its locking M2 screw at `(y = +9.5)`, engage the spline inside the trapped cradle, and install the left M3 passive pivot screw snug (pivoting freely).
   - **Ribbon sweep check:** Because the camera end of the `150 mm` FPC ribbon (`~16 mm` wide) is wider than the `10 mm` yoke scallop, route the ribbon **behind the yoke**, test with a `150 mm` paper strip first, and start with a **`±60°` pan limit** before attempting wider sweeps.

---

## Customizing Dimensions (`params.scad`)

All master parameters live in [`params.scad`](params.scad):
- `pi_heatsink_h` (`10.9`), `pi_so_h` (`5.0`), `lid_inset` (`1.45`), `base_rim_t` (`1.2`)
- `m2_tap` (`1.70`), `m25_tap` (`2.20`), `m3_tap` (`2.65`), `tol` (`0.25`)
- `keyhole_xs` (`[21.0, 79.0]`), `pwr_grom_x` (`82.0`), `pwr_notch_bot_z` (`14.0`)
- `v1_base_w` (`37.2`), `v1_base_d` (`33.1`), `v1_tilt_w` (`38.6`), `v1_tilt_h` (`35.7`), `v1_tilt_pitch` (`22.0`)
- `sg90_body_h` (`23.5`), `sg90_flange_z` (`17.0`), `sg90_boss_h` (`4.3`), `sg90_spline_h` (`2.9`), `sg90_horn_h` (`9.0`)
- `v2_turret_base_z` (`22.8`), `v2_thrust_top_z` (`35.3`), `v2_clamp_hole_y` (`7.7`), `v2_clamp_len` (`21.0`), `v2_yoke_base_t` (`6.5`), `v2_yoke_inner_l` (`18.0`), `v2_yoke_inner_r` (`23.2`), `v2_pan_horn_hole_x` (`10.5`), `v2_pan_horn_slot_len` (`4.3`), `v2_cradle_back_t` (`7.5`)

After editing, recompile any `.scad` file in OpenSCAD (`F6` → Export STL) or via `openscad_build_and_render`.
