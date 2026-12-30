# `pi_image` Project Roadmap

Central progress tracker, architecture status, technical decisions, and cross-session handover notes for `arunj123/pi_image` (Pi Zero 2 W camera streaming node, gateways, and 3D-printable enclosure CAD).

---

## Active Components

| Component | Path | Status |
| :--- | :--- | :--- |
| **Pi Zero 2 W Camera Enclosure CAD (v1 + v2)** | `cad/pi_cam_enclosure/` | All Version A + Version B STLs verified & cleared to print |
| **Pi Zero 2 W Camera Hardware Docs** | `docs/PI_CAM_HARDWARE.md` | Adding OTG 5 V back-powering warning & wiring insulation notes |
| **Buildroot `pi_cam` image** | `pi_cam/` | Existing image config (unchanged by CAD edits) |
| **Buildroot `pi_gateway` image** | `pi_gateway/` | Existing image config (unchanged by CAD edits) |
| **Raspberry Pi `pi_stream` image** | `pi_stream/` | Existing image config (unchanged by CAD edits) |

---

## Enclosure CAD Revision Milestone Checklist (`cad/pi_cam_enclosure/`)

### Baseline (`d337429`)
- [x] Initial parametric OpenSCAD PLA + TPU enclosure (`shared_base_enclosure`, `shared_tpu_accessories`, `v1_cam_bezel`, Version A `v1_*`, Version B `v2_*`)
- [x] Dual independent mechanical, thermal, electrical-integration, and DFM reviews completed

### Review-Fix Revision (Completed)
- [x] Shared `params.scad`: tightened self-tap pilots (`1.70 / 2.20 / 2.65`), base-side alignment rim (`lid_inset = 1.45 mm`), flat support-free `lid_base_plate()` (no downward lip, no hanging fan pins), chamfered CSI slot, rear-open servo slot, explicit SG90 boss/spline stackup params
- [x] `shared_base_enclosure.scad`: upward `1.2 mm` rim, rounded-rectangle front ports + `1.4 mm` recess, deeper microSD thumb relief, top-open rear power U-notch (`x = 82.0`), symmetric keyholes (`kx = [21.0, 79.0]`) with internal shrouds, captive `+X` side-loading `1/4"-20` tripod nut pocket (`z = 1.2..7.0`), right-bay cable-tie anchor (`88.0, 38.0`)
- [x] `shared_tpu_accessories.scad`: press-fit foot studs (`Ø12.20`), U-shaped split grommet with `45°` chamfered inner lip (`14.4 mm` barrel, `15.4 mm` flange, `Ø3.2 mm` bore, `0.8 mm` top slit), clean `30 mm` fan gasket
- [x] `v1_cam_bezel.scad`: `cam_bot_y = -12.0` (`1.75 mm` walls) + 4× internal `Ø4.8 mm` M2 clamping sleeves
- [x] Version A (`v1_cam_backplate.scad`, `v1_lid_existing_gimbal.scad`, `assembly_v1_preview.scad`): zero standoff/counterbore overlap, `3.5 mm` plate + `4.5 mm` standoffs (no CSI recess cut), X+Y bracket adjustment slots, flush bezel seating
- [x] Version B (`v2_lid_printed_pan_base.scad`, `v2_pan_yoke.scad`, `v2_tilt_camera_cradle.scad`, `assembly_v2_preview.scad`): raised thrust arches (`32.2 mm`), `-X` tail wire relief groove, `6.0 mm` yoke base with `1.8 mm` retention web + `0.20 mm` sacrificial bridge + pinning holes, right upright shifted `+3.5 mm`, Tilt SG90 flipped rearward (`+Y`) with M2 through-bolts, `7.5 mm` cradle back wall with enclosed left pivot + M2 horn arm lock, rear ribbon scallop
- [x] Recompiled all 8 printable + 4 reference STLs via `openscad_build_and_render` — all watertight & manifold (`boundary_half_edges=0`, `non_manifold_half_edges=0`):
  - `shared_base_enclosure.stl`: `339,684 B`, `36,650.0 mm³`, `6,792` tris
  - `shared_tpu_accessories.stl`: `142,384 B`, `3,488.5 mm³`, `2,846` tris
  - `v1_cam_bezel.stl`: `105,284 B`, `2,243.7 mm³`, `2,104` tris
  - `v1_cam_backplate.stl`: `127,084 B`, `4,254.5 mm³`, `2,540` tris
  - `v1_lid_existing_gimbal.stl`: `236,084 B`, `14,016.4 mm³`, `4,720` tris
  - `v2_lid_printed_pan_base.stl`: `212,684 B`, `30,046.4 mm³`, `4,252` tris
  - `v2_pan_yoke.stl`: `92,284 B`, `12,584.7 mm³`, `1,844` tris
  - `v2_tilt_camera_cradle.stl`: `94,884 B`, `7,700.7 mm³`, `1,896` tris
- [x] Visually inspected fresh renders (`assembly_v1_preview`, `assembly_v2_preview`, `assembly_v1_section_front`, `assembly_v2_section_front`, `assembly_v2_section`, `assembly_v2_preview_right/top`, `shared_base_enclosure_iso/top/front/multiview`, `shared_tpu_accessories_multiview`, both flat lids, `v1_cam_bezel/backplate`, `v2_pan_yoke`, `v2_tilt_camera_cradle_right/multiview`) via `read_file`
- [x] Updated `docs/PI_CAM_HARDWARE.md` and `cad/pi_cam_enclosure/README.md` (23/23 relative links verified, 0 missing; total `cad/pi_cam_enclosure/` = `5.96 MB`)
- [x] Committed verified build to Git (commit recorded via `git log -1`)

### Review-Fix v2 Revision (Completed — Physical Measurements Applied)
- [x] `params.scad`: applied measured SG90 height (`30.2 mm` base-to-spline: `sg90_boss_h = 4.8 mm`, `sg90_spline_h = 2.9 mm`), raised `v2_thrust_top_z = 34.8 mm` (`1.2 mm` boss clearance), set `v2_yoke_base_t = 6.5 mm`
- [x] `shared_base_enclosure.scad`: extended `+X` tripod nut drop-in trough to `x = 50..72 mm` (`13.25 × 11.30 mm` well clear of `58.75` boss & `73.5` shroud) so standard `5.56 mm` `1/4"-20` hex nuts drop in cleanly
- [x] `v1_cam_backplate.scad` & `v2_tilt_camera_cradle.scad`: moved 4× `m2_tap` cuts into outer `difference()` wrapping `union()` — mathematically verified **true `5.7 mm` pilot depth** (`-10.84 mm³` delta each)
- [x] `v1_lid_existing_gimbal.scad`: shifted 4× `6.0 × 5.2 mm` M3 slots to `(±14.8, ±14.0)` matching user-measured `32.5 × 31.5 mm` outer-to-outer (`~29.5 × 28.5 mm` C-to-C) nylon bracket holes
- [x] `v2_lid_printed_pan_base.scad` & new `v2_pan_clamp.scad`: full-height `-X` open cable drop-in slot (`z = 4.8..23.3 mm`) + 2× straddling M2 clamp holes (`y = ±6.5 mm`) + flat printed clamp strap (`4.4 × 18.5 × 2.5 mm`)
- [x] `v2_pan_yoke.scad`: `3.2 mm` horn arm pocket (`4.0 mm` hub pocket), open `Ø6.4 mm` stock horn-screw access (no sacrificial bridge), 2× `M2 × 6 mm` arm-clamping bolt holes at `±10.5 mm`
- [x] Recompiled all affected STLs via `openscad_build_and_render` (all watertight & manifold, `0` boundary/non-manifold edges):
  - `shared_base_enclosure.stl`: `36,487.3 mm³`, `6,792` tris
  - `v1_cam_backplate.stl`: `4,243.6 mm³`, `2,540` tris (`-10.84 mm³` = true `5.7 mm` pilots)
  - `v1_lid_existing_gimbal.stl`: `13,982.1 mm³`, `4,720` tris
  - `v2_lid_printed_pan_base.stl`: `30,555.3 mm³`, `4,380` tris
  - `v2_pan_clamp.stl`: `179.7 mm³`, `452` tris (new printable part — 9 total)
  - `v2_pan_yoke.stl`: `12,875.3 mm³`, `1,872` tris
  - `v2_tilt_camera_cradle.stl`: `7,689.9 mm³`, `1,896` tris (`-10.84 mm³` = true `5.7 mm` pilots)
- [x] Visually inspected fresh renders (`shared_base_enclosure_iso/top`, `v1_cam_backplate_multiview`, `v1_lid_existing_gimbal_multiview`, `v2_lid_printed_pan_base_multiview`, `v2_pan_clamp`, `v2_pan_yoke_multiview`, `v2_tilt_camera_cradle_multiview`, `assembly_v2_preview/right`, `assembly_v2_section_front/iso`) via `read_file`
- [x] Updated `cad/pi_cam_enclosure/README.md` with corrected BOM (`M2×8` v1 backplate, M3 washers head+nut, `M2×10` v2 tilt servo, `M2×8` clamp, `M2×6` pan horn arms), `±60°` initial pan limit & `150 mm` ribbon-behind-yoke note

### Test Coupon & Cleanup Revision (Completed)
- [x] Removed 6 tracked + 1 untracked redundant `.off` mesh exports from `cad/pi_cam_enclosure/stl/` and added `cad/pi_cam_enclosure/stl/*.off` to `.gitignore`
- [x] Added parametric `cad/pi_cam_enclosure/test_pilot_coupon.scad` (`52 × 24 × 8 mm`, `$fn = 64`) referencing `params.scad` directly (`m2/m25/m3_tap` `6.0 mm` blind pilots with `0.4 mm` 45° chamfer + `m2/m25/m3_clear` through-holes, debossed `"T"`, `"C"`, `"2"`, `"2.5"`, `"3"` labels)
- [x] Compiled `test_pilot_coupon.stl` via `openscad_build_and_render` — watertight & manifold (`boundary_half_edges=0`, `non_manifold_half_edges=0`): `300,284 B`, `9,710.2 mm³`, `6,004` tris, `4,007.7 mm²` surface area
- [x] Visually inspected `renders/test_pilot_coupon.png`, `stl/test_pilot_coupon_top.png`, and `stl/test_pilot_coupon_multiview.png` via `read_file`
- [x] Updated `cad/pi_cam_enclosure/README.md` (10 printable STLs total, all zero-support)

### Review-Fix v3 / Version B Finalization (Completed — Measured `T = 32.1`, `H = 9.0`, `case = 23.5`, `boss = 4.3`)
- [x] `params.scad`: applied final SG90 caliper values (`sg90_body_h = 23.5`, `sg90_flange_z = 17.0`, `sg90_boss_h = 4.3`, `sg90_horn_h = 9.0`); set `v2_turret_base_z = 22.8`, `v2_gear_top_z = 29.3`, `v2_thrust_top_z = max(v2_gear_top_z + sg90_boss_h + 1.0, v2_gear_top_z + sg90_horn_h - 3.0)` (`35.3 mm`), `v2_yoke_inner_r = 14.2 + sg90_horn_h` (`23.2 mm`), `v2_clamp_hole_y = 7.7`, `v2_clamp_len = 21.0`, `v2_pan_horn_hole_x = 10.5`, `v2_pan_horn_slot_len = 4.3`
- [x] `v2_lid_printed_pan_base.scad` & `v2_pan_clamp.scad`: moved `-X` clamp screws from `±6.5` to `±7.7 mm` (`0.6 mm` clear outside `±6.1 mm` SG90 flange, `5.45 mm` solid turret wall) and lengthened strap from `18.5` to `21.0 mm`
- [x] `v2_pan_yoke.scad`: widened right upright to `x = +23.2..+27.2 mm` (`0.2 mm` horn cap clearance in cradle recess, `3.4 mm` boss clearance) and converted `±10.5 mm` circular arm holes to `4.3 × 2.3 mm` X-slots (`±9.5..11.5 mm` for 6-hole 2-arm white horn, zero drilling)
- [x] `assembly_v2_preview.scad`: updated comments (`yoke_z = 64.0 mm`)
- [x] Recompiled all 5 affected STLs via `openscad_build_and_render` (all watertight & manifold, `0` boundary/non-manifold edges):
  - `v2_lid_printed_pan_base.stl`: `219,084 B`, `30,901.7 mm³`, `4,380` tris (`z_max = 35.3 mm`)
  - `v2_pan_clamp.stl`: `22,684 B`, `207.2 mm³`, `452` tris (`4.4 × 21.0 × 2.5 mm`)
  - `v2_pan_yoke.stl`: `94,484 B`, `13,132.2 mm³`, `1,888` tris (`x_max = 27.2 mm`)
  - `assembly_v2_preview.stl`: `1,133,884 B`, `118,600.8 mm³`, `22,676` tris
  - `assembly_v2_section.stl`: `742,984 B`, `83,895.3 mm³`, `14,858` tris
- [x] Visually inspected fresh renders (`v2_lid_printed_pan_base_top/multiview`, `v2_pan_clamp_top`, `v2_pan_yoke_top/multiview`, `assembly_v2_preview`, `assembly_v2_section`, `assembly_v2_section_front`) via `read_file`
- [x] Updated `cad/pi_cam_enclosure/README.md` (measured SG90 stackup, `M2 × 8–10 mm` clamp screws, `m2_tap = 1.75 mm` splitting tip, 6-hole horn X-slots)

### Next Planned Hardware Steps
- [x] Verify physical measurements with calipers: existing nylon PTZ hole pitch (`32.5 × 31.5 mm` outer-to-outer), SG90 case height (`23.5 mm`), boss (`4.3 mm`), fitted horn `H = 9.0 mm` / `T = 32.1 mm` — all applied
- [ ] Print `stl/test_pilot_coupon.stl` self-tap test coupon and chosen variant (recommend **PETG** for lids/gimbal/cradle, **TPU 95A** for kit)
- [ ] Insulate exposed copper strands on GPIO Pins 32/33 and underside pads; use USB data-only cable / 5 V blocker for PC OTG access
- [ ] Test-fit hardware and confirm live WebRTC/MJPEG + servo pan/tilt limits

---

## Key Technical Decisions

1. **Flat support-free lids:** Alignment rim moved from lid underside to top outer rim of `shared_base_enclosure` (`1.2 mm` thick × `1.2 mm` tall); redundant `3.5 mm` corner fan pegs removed.
2. **No-desolder assembly:** Rear power port converted to a top-open U-notch (`10.0 mm` wide, `z = 14.0..29.6`) paired with a U-shaped split TPU grommet; lid servo slot opened through the rear edge (`y = 49.0..lid edge`).
3. **Captive side-loading `1/4"-20` nut:** Keyholes moved to `kx = [21.0, 79.0]` so the right shroud (`x = 73.5..84.5`) gives `14.75 mm` clear straight-in access to the tripod boss (`x = 58.75`) for the `11.11 mm` AF / `12.83 mm` corner-to-corner hex nut.
4. **Electrical safety:** Raspberry Pi Zero 2 W ties `USB OTG` VBUS directly to `PWR IN` / `PP1` / GPIO `5V` with no diode isolation. PC OTG access requires a data-only cable (5 V wire cut / power blocker) when using external power.
5. **Material guidance:** PETG (or ASA for sunlit windows) recommended over PLA for thermal creep resistance near `~48 °C` operating temps and servo preload.

---

## Cross-Session Handover Notes

- Verified CAD commits: baseline `d33742919105d4954f94c58b17c300e30e3acef7`, Rev 2 fixes `a37d7cffe48d539f5cb77e60f4d70bdd65109fd3`, Rev 3 measured-dimension fixes `427f029827069ed54d719337280d4f12289a900c`, coupon + `.off` cleanup `58221d6d5c375bd813dc98a1561bfcddfafc1cc5` (plus Version B finalization commit on top).
- Review packages live outside `pi_image/` at `../review_packages/pi_cam_enclosure_review/`, `pi_cam_enclosure_review_v2/`, `pi_cam_enclosure_review_v3/`, and `pi_cam_enclosure_review_v4/` (flat-root zip).
