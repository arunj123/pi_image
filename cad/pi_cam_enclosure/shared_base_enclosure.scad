// ============================================================================
// shared_base_enclosure.scad — Pi Zero 2 W Base Housing (PLA)
// Print flat on bottom face (z = 0). No supports required.
// ============================================================================

include <params.scad>

module shared_base_enclosure() {
    union() {
        difference() {
            // Outer shell
            rounded_box(enc_w, enc_d, base_h, enc_r);

            // Inner cavity
            translate([wall, wall, floor_t])
                rounded_box(enc_w - 2*wall, enc_d - 2*wall, cavity_h + eps, max(1.0, enc_r - wall));

            // --- Front Wall (y = 0): Exposed Mini-HDMI + Dual Micro-USB ---
            // Mini-HDMI cutout (pi_hdmi_x = 12.4 -> world x = 15.2)
            translate([pi_x + pi_hdmi_x, -eps, 11.25])
                rotate([-90, 0, 0])
                    linear_extrude(height = wall + 2*eps)
                        slot_x_2d(15.5, 8.5);
            // Outer chamfer recess for bulky mini-HDMI plug collar
            translate([pi_x + pi_hdmi_x, -eps, 11.25])
                rotate([-90, 0, 0])
                    linear_extrude(height = 0.9)
                        slot_x_2d(18.5, 11.2);

            // Combined clean Dual Micro-USB cutout (OTG + PWR IN, x = 38.0..63.0)
            // Avoids fragile 0.1 mm bridge between adjacent ports & fits bulky plugs
            translate([50.5, -eps, 10.8])
                rotate([-90, 0, 0])
                    linear_extrude(height = wall + 2*eps)
                        slot_x_2d(25.0, 8.0);
            translate([50.5, -eps, 10.8])
                rotate([-90, 0, 0])
                    linear_extrude(height = 0.9)
                        slot_x_2d(27.6, 10.4);

            // --- Left Wall (x = 0): microSD Card Slot + Exhaust Vents ---
            translate([-eps, pi_y + pi_sd_y, 10.5])
                rotate([0, 90, 0])
                    linear_extrude(height = wall + 2*eps)
                        slot_y_2d(5.5, 16.0);
            // Outer thumb-pull relief
            translate([-eps, pi_y + pi_sd_y, 10.5])
                rotate([0, 90, 0])
                    linear_extrude(height = 1.0)
                        slot_y_2d(8.0, 18.5);

            // Left rear exhaust louvers (between Tower 1 y=38.5 and Tower 2 y=53.0)
            for (vy = [44.0, 47.5]) {
                translate([-eps, vy, 15.5])
                    rotate([0, 90, 0])
                        linear_extrude(height = wall + 2*eps)
                            slot_x_2d(14.0, 2.2);
            }

            // --- Rear Wall (y = enc_d): Louvered Exhaust Vents + Power Grommet ---
            for (vx = [18.0, 24.0, 30.0, 36.0, 42.0, 48.0, 54.0]) {
                translate([vx, enc_d - wall - eps, 16.0])
                    rotate([-90, 0, 0])
                        linear_extrude(height = wall + 2*eps)
                            slot_y_2d(2.8, 15.0);
            }

            // Rear circular cable-grommet port for USB-A power harness
            translate([pwr_grom_x, enc_d - wall/2, pwr_grom_z])
                teardrop_y(pwr_grom_hole_d, wall + 2*eps);

            // --- Underside Mounting Features ---
            // 4x corner TPU foot recesses (Ø12.0 x 1.2 mm)
            for (fx = [11.0, enc_w - 11.0], fy = [11.0, enc_d - 11.0]) {
                translate([fx, fy, -eps])
                    cylinder(d = 12.0, h = 1.2 + eps);
            }

            // 2x Keyhole wall-mount slots (flush bottom)
            for (kx = [30.0, 70.0]) {
                translate([kx, 44.0, -eps]) cylinder(d = 7.4, h = floor_t + 2*eps);
                translate([kx, 48.0, -eps])
                    linear_extrude(height = floor_t + 2*eps)
                        slot_y_2d(4.0, 10.0);
            }

            // Centered 1/4"-20 tripod screw clearance hole through floor
            translate([50.0, 44.0, -0.5])
                cylinder(d = tripod_bore_d, h = floor_t + 1.5);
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

        // --- Internal 1/4"-20 Tripod Nut Boss (reinforces hex pocket from floor) ---
        translate([50.0, 44.0, floor_t - eps])
        difference() {
            cylinder(d = 16.5, h = tripod_nut_h + 2.2);
            translate([0, 0, -0.5])
                cylinder(d = tripod_bore_d, h = tripod_nut_h + 3.5);
            translate([0, 0, 1.0])
                cylinder(d = tripod_nut_af / cos(30), h = tripod_nut_h + 2.0, $fn = 6);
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
}

shared_base_enclosure();
