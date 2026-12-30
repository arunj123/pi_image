// ============================================================================
// v1_cam_backplate.scad — Version A Camera Adapter Backplate (PETG / PLA)
// Bridges 25x24 mm OV5647 Rev 1.3 (21x12.5 M2) to existing 38.6x35.7 mm tilt
// plate (22.0 mm hole-to-hole). Print flat on back face (z = 0). No supports.
//
// NOTE: Attach this backplate to the nylon tilt plate FIRST using 4x M2
// countersunk/pan screws (flush inside the 3.5 mm plate), THEN screw the
// OV5647 PCB + v1_cam_bezel onto the 4x M2 standoffs using M2x12 countersunk
// screws (bezel clamping sleeves seat directly on the PCB front face).
// ============================================================================

include <params.scad>

module v1_cam_backplate() {
    bp_w  = 34.0;                   // fits cleanly inside 38.6 x 35.7 mm tilt plate
    bp_h  = 35.0;
    bp_t  = 3.5;                    // full strength beneath counterbores (no CSI pocket needed!)
    so_h  = 4.5;                    // clears rear 15-pin CSI connector (3.8 mm) by 0.7 mm

    // cam_bot_y = -15.75 puts camera M2 holes at y = -6.25, +6.25 (standoffs Ø4.8 -> y = ±3.85..8.65),
    // cleanly clearing the horizontal tilt-plate counterbores (y = ±8.9..13.1) with zero overlap!
    cam_bot_y = -15.75;

    // Outer difference wraps union() so pilots cut TRUE 5.7 mm deep into plate + standoffs!
    difference() {
        union() {
            difference() {
                rounded_box_c(bp_w, bp_h, bp_t, 2.5);

                // 4x counterbored M2 horizontal mounting slots at 22.0 x 22.0 mm (±0.75 mm X adjust)
                for (sx = [-1, 1], sy = [-1, 1]) {
                    translate([sx * v1_tilt_pitch/2, sy * v1_tilt_pitch/2, -eps]) {
                        linear_extrude(height = bp_t + 2*eps)
                            slot_x_2d(3.8, m2_clear);
                        translate([0, 0, bp_t - 1.6])
                            linear_extrude(height = 2.0)
                                slot_x_2d(5.2, 4.2);
                    }
                }
            }

            // 4x solid M2 standoff bosses for OV5647 Rev 1.3 PCB (21.0 x 12.5 mm)
            for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
                translate([sx * cam_hole_dx/2, cam_bot_y + sy, bp_t - eps])
                    cylinder(d = 4.8, h = so_h + eps);
            }
        }

        // 4x M2 pilot holes drilled TRUE 5.7 mm deep from standoff top (z = 2.3..8.5)
        // Gives 1.2 mm tip margin for M2x12 countersunk screws (6.5 bezel + 1.0 PCB + 4.5 = 12.0)!
        for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
            translate([sx * cam_hole_dx/2, cam_bot_y + sy, (bp_t + so_h) - 5.7])
                cylinder(d = m2_tap, h = 6.2);
        }
    }
}

v1_cam_backplate();
