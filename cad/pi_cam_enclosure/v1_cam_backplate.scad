// ============================================================================
// v1_cam_backplate.scad — Version A Camera Adapter Backplate (PLA)
// Bridges 25x24 mm OV5647 Rev 1.3 (21x12.5 M2) to existing 38.6x35.7 mm tilt
// plate (22.0 mm hole-to-hole). Print flat on back face (z = 0). No supports.
//
// NOTE: Attach this backplate to the nylon tilt plate FIRST using 4x M2
// countersunk/pan screws (flush inside the 3.2 mm plate), THEN screw the
// OV5647 PCB + v1_cam_bezel onto the 4x M2 standoffs.
// ============================================================================

include <params.scad>

module v1_cam_backplate() {
    bp_w  = 32.0;                   // fits cleanly inside 38.6 x 35.7 mm tilt plate
    bp_h  = 32.0;
    bp_t  = 3.2;
    so_h  = 4.0;                    // clears rear 15-pin CSI connector (3.8 mm)

    // Place camera bottom at y = -16.0 so camera M2 holes (y = -6.5, +6.0)
    // clear the tilt-plate M2 holes (y = ±11.0) cleanly!
    cam_bot_y = -16.0;

    union() {
        difference() {
            rounded_box_c(bp_w, bp_h, bp_t, 2.5);

            // 4x counterbored M2 mounting slots at 22.0 x 22.0 mm (±1.5 mm Y adjust)
            for (sx = [-1, 1], sy = [-1, 1]) {
                translate([sx * v1_tilt_pitch/2, sy * v1_tilt_pitch/2, -eps]) {
                    linear_extrude(height = bp_t + 2*eps)
                        slot_y_2d(m2_clear, 4.6);
                    translate([0, 0, bp_t - 1.5])
                        linear_extrude(height = 2.0)
                            slot_y_2d(4.2, 5.4);
                }
            }

            // Shallow recessed bay for rear 15-pin CSI connector
            translate([-cam_csi_w/2, cam_bot_y - 0.5, bp_t - 1.0])
                cube([cam_csi_w, cam_csi_h + 1.5, 1.5]);
        }

        // 4x M2 standoffs for OV5647 Rev 1.3 PCB (21.0 x 12.5 mm)
        for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
            translate([sx * cam_hole_dx/2, cam_bot_y + sy, bp_t - eps])
            difference() {
                cylinder(d = 5.0, h = so_h + eps);
                translate([0, 0, -0.5])
                    cylinder(d = m2_tap, h = so_h + 1.5);
            }
        }
    }
}

v1_cam_backplate();
