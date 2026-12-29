// ============================================================================
// v2_tilt_camera_cradle.scad — Version B Direct OV5647 Tilt Cradle (PLA)
// Mates with v2_pan_yoke (right SG90 single-arm horn + left M3 pivot) and
// shared v1_cam_bezel front shroud. Print flat on back face (z = 0). No supports.
// ============================================================================

include <params.scad>

module v2_tilt_camera_cradle() {
    cw        = v2_cradle_w;                // 30.0 mm (x = -15.0 .. +15.0)
    ch        = v2_cradle_h;                // 28.0 mm (y = -14.0 .. +14.0)
    cd        = v2_cradle_depth;            // 10.0 mm (PCB front sits at z = 10.0)
    back_t    = 4.5;                        // solid 4.5 mm back wall for pivot threads!
    az        = v2_cradle_axis_z;           // 4.0 mm (inside solid back wall & right wall!)
    cam_bot_y = -11.0;                      // matches v1_cam_bezel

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

            // Left passive pivot: M3 self-tap bore deep into solid 4.0 mm back wall
            translate([-cw/2 + 3.5, 0, az])
                teardrop_x(m3_tap, 7.6);

            // Right SG90 single-arm horn recess (1.4 mm deep into x = +15.0 outer face)
            // Arm points UPWARD (+Y) cleanly inside the solid side wall!
            translate([cw/2 - 1.4, 0, az])
                hull() {
                    rotate([0, 90, 0]) cylinder(d = 4.6, h = 2.0);
                    translate([0, 10.5, 0]) rotate([0, 90, 0]) cylinder(d = 3.8, h = 2.0);
                }
            // Horn center hub recess (Ø7.4 mm, 1.4 mm deep)
            translate([cw/2 - 1.4, 0, az])
                rotate([0, 90, 0]) cylinder(d = 7.4, h = 2.0);
            // Horn center screw clearance hole from right outer face
            translate([cw/2 - 4.0, 0, az])
                teardrop_x(2.6, 9.0);
        }

        // 4x internal M2 camera standoffs (21.0 x 12.5 mm, z = back_t .. 8.5 -> 4.5 mm clear!)
        for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
            translate([sx * cam_hole_dx/2, cam_bot_y + sy, back_t - eps])
            difference() {
                cylinder(d = 5.0, h = (cd - cam_t) - back_t + eps);
                translate([0, 0, -0.5])
                    cylinder(d = m2_tap, h = (cd - cam_t) - back_t + 1.5);
            }
        }
    }
}

v2_tilt_camera_cradle();
