# `pi_image` Project Roadmap

Central progress tracker, architecture status, technical decisions, and cross-session handover notes for `arunj123/pi_image` (Pi Zero 2 W camera streaming node, gateways, and 3D-printable enclosure CAD).

---

## Active Components

| Component | Path | Status |
| :--- | :--- | :--- |
| **Pi Zero 2 W Camera Enclosure CAD (v1 + v2)** | `cad/pi_cam_enclosure/` | Fixing critical/major findings from dual independent reviews |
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

### Next Planned Hardware Steps
- [ ] Verify physical measurements with calipers: existing nylon PTZ hole pitch (Version A) and SG90 clone boss/horn/cable exit (Version B)
- [ ] Print 3-hole self-tap test coupon and chosen variant (recommend **PETG** for lids/gimbal/cradle, **TPU 95A** for kit)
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

- Baseline CAD commit: `d33742919105d4954f94c58b17c300e30e3acef7`.
- Pre-fix review snapshot lives outside `pi_image/` at `../review_packages/pi_cam_enclosure_review/` (left untouched intentionally).
- Verified revision commit hash and STL metrics will be recorded here upon completion of compilation and visual inspection.
