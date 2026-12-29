// ============================================================================
// v2_pan_yoke.scad — Version B Dual-Supported U-Shaped Pan Yoke (PLA)
// Reuses standard SG90 white horn on underside (no printed splines!).
// Right upright holds Tilt SG90 (shaft facing -X into cradle).
// Left upright provides coaxial M3 passive pivot bearing boss.
// Print flat on yoke base (z = 0). Minimal/no supports (teardrop bore!).
// ============================================================================

include <params.scad>

module v2_pan_yoke() {
    inner_x = v2_yoke_inner_w / 2;            // 18.0 mm
    outer_x = inner_x + v2_yoke_wall;         // 22.0 mm
    base_d  = 26.0;
    base_t  = v2_yoke_base_t;                 // 5.0 mm
    az      = v2_tilt_axis_z;                 // 26.0 mm

    // Tilt SG90 body centered along Y: shaft at y=0, body tail points -Y (rearward)
    sg_cy   = -sg90_center_off;               // -5.4 mm

    union() {
        // --- Base Plate with Underside SG90 White Horn Pocket ---
        difference() {
            union() {
                rounded_box_c(outer_x * 2, base_d, base_t, 4.0);
                // Circular bottom thrust ring for smooth contact with lid arches
                cylinder(d = 26.0, h = base_t);
            }

            // Underside horn pocket (2.0 mm deep for white SG90 2-arm / cross horn)
            translate([0, 0, -eps]) {
                cylinder(d = sg90_horn_hub_d, h = 2.0 + eps);
                linear_extrude(height = 2.0 + eps)
                    slot_x_2d(29.0, sg90_horn_arm_w);
                linear_extrude(height = 2.0 + eps)
                    slot_y_2d(sg90_horn_arm_w, 16.0);
            }

            // Center horn-screw through-hole + top countersink for screwdriver access
            translate([0, 0, -eps])
                cylinder(d = 2.8, h = base_t + 2*eps);
            translate([0, 0, 2.0])
                cylinder(d = 6.4, h = base_t);
        }

        // --- Left Upright (Passive M3 Pivot Bearing) ---
        difference() {
            union() {
                hull() {
                    translate([-outer_x, -10.0, 0])
                        cube([v2_yoke_wall, 20.0, base_t]);
                    translate([-outer_x, 0, az])
                        rotate([0, 90, 0]) cylinder(r = 10.0, h = v2_yoke_wall);
                }
                // Inward bearing boss (x = -18.0 .. -15.3, leaves 0.3 mm gap to cradle)
                translate([-inner_x - eps, 0, az])
                    rotate([0, 90, 0]) cylinder(d = 9.0, h = 2.7 + eps);
            }
            // Coaxial M3 clearance bore (teardrop for crisp horizontal print)
            translate([-outer_x + 3.0, 0, az])
                teardrop_x(m3_clear, v2_yoke_wall + 8.0);
            // Outer M3 screw head countersink
            translate([-outer_x - eps, 0, az])
                rotate([0, 90, 0]) cylinder(d = 6.4, h = 2.0);
        }

        // --- Right Upright (Tilt SG90 Mount, shaft facing -X into cradle) ---
        difference() {
            hull() {
                translate([inner_x, -13.0, 0])
                    cube([v2_yoke_wall, 26.0, base_t]);
                // Upper plate spans y = -22.5 .. +12.0 to carry 27.5 mm SG90 flange screws
                translate([inner_x, -22.5, az - 8.5])
                    cube([v2_yoke_wall, 34.5, 17.0]);
            }

            // Through-cutout for Tilt SG90 gear-tower & body pocket (23.3 x 12.7 mm)
            translate([inner_x + v2_yoke_wall/2, sg_cy, az])
                cube([v2_yoke_wall + 2.0, sg90_body_l + 0.5, sg90_body_w + 0.5], center = true);

            // 2x M2 pilot holes for SG90 mounting flange (pitch 27.5 mm around sg_cy)
            for (sy = [-1, 1]) {
                translate([inner_x + v2_yoke_wall/2, sg_cy + sy * sg90_pitch/2, az])
                    teardrop_x(m2_tap, v2_yoke_wall + 2.0);
            }
        }
    }
}

v2_pan_yoke();
