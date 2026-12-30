// ============================================================================
// v2_tilt_camera_cradle.scad — Version B Direct OV5647 Tilt Cradle (PETG / PLA)
// Solid 7.5 mm back wall completely encloses left M3 pivot & right horn arm lock
// with zero breakthrough into the camera cavity and 1.3 mm rim under horn hub.
// Mates with v2_pan_yoke (right SG90 single-arm horn + left M3 pivot) and
// shared v1_cam_bezel front shroud. Print flat on back face (z = 0). No supports.
// ============================================================================

include <params.scad>

module v2_tilt_camera_cradle() {
    cw        = v2_cradle_w;                // 31.0 mm (x = -15.5 .. +15.5)
    ch        = v2_cradle_h;                // 28.0 mm (y = -14.0 .. +14.0)
    cd        = v2_cradle_depth;            // 13.0 mm (PCB front sits at z = 13.0)
    back_t    = v2_cradle_back_t;           // 7.5 mm solid back wall
    az        = v2_cradle_axis_z;           // 5.0 mm (inside solid 7.5 mm back wall!)
    cam_bot_y = -12.0;                      // symmetric 1.75 mm top & bottom walls (matches v1_cam_bezel)

    // Outer difference wraps union() so pilots cut TRUE 5.7 mm deep into standoffs + back wall!
    difference() {
        union() {
            difference() {
                // Outer cradle body
                rounded_box_c(cw, ch, cd, 2.5);

                // Inner pocket for OV5647 rear CSI connector & PCB seat
                translate([-(cam_w + 2*tol)/2, cam_bot_y - tol, back_t])
                    cube([cam_w + 2*tol, cam_h + 2*tol, cd - back_t + 0.5]);

                // Wide bottom CSI ribbon exit cutout
                translate([-9.5, -ch/2 - 0.5, back_t + 0.2])
                    cube([19.0, ch/2 + cam_bot_y + 2.5, cd]);

                // Left passive pivot: M3 self-tap teardrop (z_max = 6.87 < 7.5 cavity floor — ZERO breakthrough!)
                translate([-cw/2 + 4.0, 0, az])
                    teardrop_x(m3_tap, 8.2);

                // Right SG90 single-arm horn recess (1.5 mm deep into x = +15.5 outer face; 1.25 mm inner wall)
                // Arm points UPWARD (+Y) cleanly inside the solid side wall!
                translate([cw/2 - 1.5, 0, az])
                    hull() {
                        rotate([0, 90, 0]) cylinder(d = 4.6, h = 2.0);
                        translate([0, 10.5, 0]) rotate([0, 90, 0]) cylinder(d = 3.8, h = 2.0);
                    }
                // Horn center hub recess (Ø7.4 mm, 1.5 mm deep -> 1.3 mm solid bottom rim at z = 0..1.3)
                translate([cw/2 - 1.5, 0, az])
                    rotate([0, 90, 0]) cylinder(d = 7.4, h = 2.0);
                // Shallow 2.0 mm spline-tip clearance dimple (replaces unreachable blind interior screw!)
                translate([cw/2 - 2.5, 0, az])
                    rotate([0, 90, 0]) cylinder(d = 2.6, h = 3.0);

                // 1x M2 horn-arm locking pilot hole (x = +15.5..+9.5, y = +9.5, z = 5.0; fully inside back wall!)
                translate([cw/2 - 3.0, 9.5, az])
                    rotate([0, 90, 0]) cylinder(d = m2_tap, h = 6.5, center = true);
            }

            // 4x solid internal M2 camera standoffs (21.0 x 12.5 mm, z = 7.5 .. 12.0 -> 4.5 mm clear!)
            for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
                translate([sx * cam_hole_dx/2, cam_bot_y + sy, back_t - eps])
                    cylinder(d = 4.8, h = (cd - cam_t) - back_t + eps);
            }
        }

        // 4x M2 pilot holes drilled TRUE 5.7 mm deep from standoff top (z = 6.3..12.5)
        // Ensures M2x12 countersunk screws never bottom out!
        for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
            translate([sx * cam_hole_dx/2, cam_bot_y + sy, (cd - cam_t) - 5.7])
                cylinder(d = m2_tap, h = 6.2);
        }
    }
}

v2_tilt_camera_cradle();
