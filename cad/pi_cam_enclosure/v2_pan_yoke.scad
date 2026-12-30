// ============================================================================
// v2_pan_yoke.scad — Version B Dual-Supported U-Shaped Pan Yoke (PETG / PLA)
// Reuses standard SG90 white horn in a 3.2 mm deep underside pocket (clears
// measured 23.5 mm case / 4.3 mm boss / H = 9.0 mm horn on 35.3 mm arches!).
// Open Ø6.4 mm center hole lets the stock short SG90 horn screw reach directly
// into the spline (no sacrificial bridge); 2x M2x6 clamping screws in short
// ±9.5..11.5 mm X-slots match 6-hole 2-arm white horns with zero drilling.
// Right upright at x = +23.2..+27.2 mm (inner_r = 14.2 + 9.0 = 23.2 mm); Tilt
// SG90 body tail points REARWARD (+Y). Print flat on z = 0. No supports.
// ============================================================================

include <params.scad>

module v2_pan_yoke() {
    inner_l = v2_yoke_inner_l;                // 18.0 mm -> left upright x = -22.0..-18.0
    outer_l = inner_l + v2_yoke_wall;         // 22.0 mm
    inner_r = v2_yoke_inner_r;                // 23.2 mm -> right upright x = +23.2..+27.2
    outer_r = inner_r + v2_yoke_wall;         // 27.2 mm
    base_d  = 26.0;                           // y = -13..+13
    base_t  = v2_yoke_base_t;                 // 6.5 mm
    az      = v2_tilt_axis_z;                 // 30.0 mm

    // Tilt SG90 body tail points REARWARD (+Y, away from camera lens facing -Y)!
    sg_cy   = sg90_center_off;                // +5.4 mm

    union() {
        // --- Base Plate with 3.2 mm Deep SG90 White Horn Pocket ---
        difference() {
            union() {
                translate([-outer_l, -base_d/2, 0])
                    rounded_box(outer_l + outer_r, base_d, base_t, 4.0);
                // Circular bottom thrust ring aligned with lid crescent arches
                cylinder(d = 26.0, h = base_t);
            }

            // Underside horn arm pocket (3.2 mm deep for white SG90 2-arm / cross horn)
            translate([0, 0, -eps]) {
                linear_extrude(height = 3.2 + eps)
                    slot_x_2d(29.0, sg90_horn_arm_w);
                linear_extrude(height = 3.2 + eps)
                    slot_y_2d(sg90_horn_arm_w, 16.0);
            }
            // Deeper center hub recess (Ø8.0 x 4.0 mm) clears horn hub cap
            translate([0, 0, -eps])
                cylinder(d = 8.0, h = 4.0 + eps);

            // Open Ø6.4 mm center driver/screw hole straight through (stock SG90 horn screw fits!)
            translate([0, 0, -eps])
                cylinder(d = 6.4, h = base_t + 2*eps);

            // 2x short M2 X-slots (4.3 x 2.30 mm) centered at ±10.5 mm (±9.5..11.5 mm C-to-C)
            // Adjusts to an existing hole on 6-hole 2-arm white SG90 horns with no drilling!
            for (sx = [-1, 1]) {
                translate([sx * v2_pan_horn_hole_x, 0, -eps])
                    linear_extrude(height = base_t + 2*eps)
                        slot_x_2d(v2_pan_horn_slot_len, m2_clear);
            }

            // Rear ribbon-clearance scallop (clears +Y horn arm at y=±8.0 by 1.5 mm)
            translate([0, 14.5, -eps])
                cylinder(d = 10.0, h = base_t + 2*eps);
        }

        // --- Left Upright (Passive M3 Pivot Bearing) ---
        difference() {
            union() {
                hull() {
                    translate([-outer_l, -10.0, 0])
                        cube([v2_yoke_wall, 20.0, base_t]);
                    translate([-outer_l, 0, az])
                        rotate([0, 90, 0]) cylinder(r = 10.0, h = v2_yoke_wall);
                }
                // Inward bearing boss (x = -18.0 .. -15.8, leaves 0.3 mm gap to 31.0 mm cradle at -15.5)
                translate([-inner_l - eps, 0, az])
                    rotate([0, 90, 0]) cylinder(d = 9.0, h = 2.2 + eps);
            }
            // Coaxial M3 clearance bore (teardrop for crisp horizontal print)
            translate([-outer_l + 3.0, 0, az])
                teardrop_x(m3_clear, v2_yoke_wall + 8.0);
            // Outer M3 screw head countersink
            translate([-outer_l - eps, 0, az])
                rotate([0, 90, 0]) cylinder(d = 6.4, h = 2.0);
        }

        // --- Right Upright (Tilt SG90 Mount, outer-mounted flange, shaft facing -X, tail +Y) ---
        difference() {
            hull() {
                translate([inner_r, -13.0, 0])
                    cube([v2_yoke_wall, 26.0, base_t]);
                // Upper plate spans y = -12.0 .. +23.0 and z = az ± 9.5 (3.15 mm top bridge!)
                translate([inner_r, -12.0, az - 9.5])
                    cube([v2_yoke_wall, 35.0, 19.0]);
            }

            // Through-cutout for Tilt SG90 gear tower (23.3 x 12.7 mm, centered at sg_cy = +5.4)
            translate([inner_r + v2_yoke_wall/2, sg_cy, az])
                cube([v2_yoke_wall + 2.0, sg90_body_l + 0.5, sg90_body_w + 0.5], center = true);

            // 2x M2 through-holes for M2x10 bolts + nuts (avoids splitting thin piers with self-taps!)
            for (sy = [-1, 1]) {
                translate([inner_r + v2_yoke_wall/2, sg_cy + sy * sg90_pitch/2, az])
                    teardrop_x(m2_clear, v2_yoke_wall + 2.0);
            }
        }
    }
}

v2_pan_yoke();
