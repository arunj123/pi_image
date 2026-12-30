// ============================================================================
// shared_base_enclosure.scad — Pi Zero 2 W Base Housing (PETG / PLA)
// Print flat on bottom face (z = 0). No supports required.
// ============================================================================

include <params.scad>

module shared_base_enclosure() {
    difference() {
        union() {
            // Main outer shell + upward lid alignment rim (z = 0..29.6)
            difference() {
                rounded_box(enc_w, enc_d, base_h + lid_lip_h, enc_r);

                // Inner cavity (z = floor_t..base_h)
                translate([wall, wall, floor_t])
                    rounded_box(enc_w - 2*wall, enc_d - 2*wall, cavity_h + eps, max(1.0, enc_r - wall));

                // Upward lid alignment step recess (z = base_h..base_h + lid_lip_h)
                translate([base_rim_t, base_rim_t, base_h])
                    rounded_box(enc_w - 2*base_rim_t, enc_d - 2*base_rim_t, lid_lip_h + eps, max(1.0, enc_r - base_rim_t));

                // --- Front Wall (y = 0): Rounded-Rect Mini-HDMI + Dual Micro-USB ---
                // Mini-HDMI cutout (pi_hdmi_x = 12.4 -> world x = 15.2)
                translate([pi_x + pi_hdmi_x, -eps, 11.25])
                    rotate([-90, 0, 0])
                        linear_extrude(height = wall + 2*eps)
                            rounded_rect_c_2d(16.5, 9.5, 1.5);
                // Deeper 1.4 mm outer collar recess for wide mini-HDMI plug overmolds
                translate([pi_x + pi_hdmi_x, -eps, 11.25])
                    rotate([-90, 0, 0])
                        linear_extrude(height = 1.4)
                            rounded_rect_c_2d(19.5, 12.0, 2.0);

                // Combined Dual Micro-USB cutout (OTG + PWR IN)
                translate([50.5, -eps, 10.8])
                    rotate([-90, 0, 0])
                        linear_extrude(height = wall + 2*eps)
                            rounded_rect_c_2d(26.5, 9.0, 1.5);
                translate([50.5, -eps, 10.8])
                    rotate([-90, 0, 0])
                        linear_extrude(height = 1.4)
                            rounded_rect_c_2d(29.0, 11.5, 2.0);

                // --- Left Wall (x = 0): microSD Card Slot + Deep Thumb Relief + Vents ---
                translate([-eps, pi_y + pi_sd_y, 10.5])
                    rotate([0, 90, 0])
                        linear_extrude(height = wall + 2*eps)
                            rounded_rect_c_2d(6.0, 16.5, 1.2);
                // Deeper 1.6 mm outer thumb-pull relief (leaves 0.8 mm inner wall)
                translate([-eps, pi_y + pi_sd_y, 10.5])
                    rotate([0, 90, 0])
                        linear_extrude(height = 1.6)
                            rounded_rect_c_2d(10.0, 20.0, 2.5);

                // Left rear exhaust louvers (between Tower 1 y=38.5 and Tower 2 y=53.0)
                for (vy = [44.0, 47.5]) {
                    translate([-eps, vy, 15.5])
                        rotate([0, 90, 0])
                            linear_extrude(height = wall + 2*eps)
                                slot_x_2d(14.0, 2.2);
                }

                // --- Rear Wall (y = enc_d): Exhaust Louvers + Top-Open Power U-Notch ---
                for (vx = [18.0, 24.0, 30.0, 36.0, 42.0, 48.0, 54.0]) {
                    translate([vx, enc_d - wall - eps, 16.0])
                        rotate([-90, 0, 0])
                            linear_extrude(height = wall + 2*eps)
                                slot_y_2d(2.8, 15.0);
                }

                // Top-open U-notch power port (z = 14.0..29.6) — no desoldering needed!
                hull() {
                    translate([pwr_grom_x, enc_d - wall - eps, pwr_notch_cz])
                        rotate([-90, 0, 0])
                            cylinder(d = pwr_grom_hole_d, h = wall + 2*eps);
                    translate([pwr_grom_x - pwr_notch_r, enc_d - wall - eps, pwr_notch_cz])
                        cube([pwr_grom_hole_d, wall + 2*eps, base_h + lid_lip_h - pwr_notch_cz + 1.0]);
                }

                // --- Underside Mounting Features ---
                // 4x corner TPU foot recesses (Ø12.0 x 1.2 mm)
                for (fx = [11.0, enc_w - 11.0], fy = [11.0, enc_d - 11.0]) {
                    translate([fx, fy, -eps])
                        cylinder(d = 12.0, h = 1.2 + eps);
                }

                // 2x Symmetric Keyhole wall-mount slots (kx = [21.0, 79.0])
                for (kx = keyhole_xs) {
                    translate([kx, 44.0, -eps]) cylinder(d = 7.4, h = floor_t + 2*eps);
                    translate([kx, 48.0, -eps])
                        linear_extrude(height = floor_t + 2*eps)
                            slot_y_2d(4.0, 10.0);
                }
            }

            // --- Internal Pi Zero 2 W M2.5 Standoffs (5.0 mm tall for solder pad clearance) ---
            for (hx = [pi_hole_inset, pi_w - pi_hole_inset],
                 hy = [pi_hole_inset, pi_d - pi_hole_inset]) {
                translate([pi_x + hx, pi_y + hy, floor_t - eps])
                difference() {
                    cylinder(d = pi_so_od, h = pi_so_h + eps);
                    translate([0, 0, -0.5])
                        cylinder(d = m25_tap, h = pi_so_h + 1.5);
                }
            }

            // --- Captive 1/4"-20 Tripod Nut Boss (solid block z=0..8.6 before pocket cut) ---
            translate([50.0, 44.0, 0])
                cylinder(d = 17.5, h = 8.6);

            // --- Internal Keyhole Safety Shrouds (isolate metal screw heads from wiring) ---
            for (kx = keyhole_xs) {
                difference() {
                    translate([kx - 5.5, 38.5, floor_t - eps])
                        cube([11.0, 18.0, 5.6 + eps]);
                    translate([kx - 3.9, 40.0, floor_t - 0.5])
                        cube([7.8, 15.0, 4.5]);
                }
            }

            // --- Internal Cable-Tie Anchor Bridge (right bay, clears shroud x_max=84.5 & towers) ---
            translate([88.0, 38.0, floor_t - eps])
            difference() {
                translate([-2.0, -5.0, 0]) cube([4.0, 10.0, 6.5 + eps]);
                translate([-2.5, -2.5, 0.5]) cube([5.0, 5.0, 2.5]);
            }

            // --- 4x Enclosure Lid M3 Screw Towers ---
            for (p = tower_pos) {
                translate([p[0], p[1], floor_t - eps])
                difference() {
                    cylinder(d = tower_od, h = cavity_h + eps);
                    translate([0, 0, cavity_h - 14.0])
                        cylinder(d = m3_tap, h = 15.0);
                }
            }
        }

        // --- Subtract Captive Side-Loading 1/4"-20 Tripod Nut Pocket & Bore ---
        // Lowered to z = 1.2 mm so standard 4.5-5.5 mm QR tripod screws reach cleanly!
        // Open +X slot clears right keyhole shroud (x = 73.5) by 14.75 mm.
        translate([50.0, 44.0, -eps])
            cylinder(d = tripod_bore_d, h = 9.2);
        // Hex pocket (parallel flats along X for smooth +X side insertion, solid 1.6 mm roof z=7.0..8.6)
        translate([50.0, 44.0, 1.2])
            cylinder(d = tripod_nut_af / cos(30), h = tripod_nut_h, $fn = 6);
        // Side-entry drop-in trough opening toward +X (x = 50..72 mm, z = 1.2..7.0 mm)
        // Opens a 13.25 x 11.30 mm drop-in well clear of boss (58.75) & right shroud (73.5)
        // so a standard 5.56 mm thick 1/4"-20 hex nut drops straight down & slides under roof!
        translate([50.0, 44.0 - tripod_nut_af/2, 1.2])
            cube([22.0, tripod_nut_af, tripod_nut_h]);
    }
}

shared_base_enclosure();
