// ============================================================================
// v1_cam_bezel.scad — Shared Protective Front Camera Shroud (PETG / PLA, v1 & v2)
// Fits OV5647 Rev 1.3 (25x24 mm, 21x12.5 M2 pattern).
// Includes 4x internal Ø4.8 mm standoff sleeves that clamp the PCB solidly
// with exact 4.5 mm lens clearance on both Version A and Version B!
// Print flat on FRONT face (lens hood down, z = 0). No supports required.
// ============================================================================

include <params.scad>

module v1_cam_bezel() {
    bz_w      = 29.0;
    bz_h      = 28.0;
    bz_t      = v2_bezel_d;         // 6.5 mm
    face_t    = 2.0;
    cam_bot_y = -12.0;              // symmetric 1.75 mm top & bottom walls (matches v2_tilt_camera_cradle)

    difference() {
        union() {
            difference() {
                rounded_box_c(bz_w, bz_h, bz_t, 2.5);

                // Inner cavity for camera PCB (rear side open at z = bz_t)
                translate([-(cam_w + 2*tol)/2, cam_bot_y - tol, face_t])
                    cube([cam_w + 2*tol, cam_h + 2*tol, bz_t - face_t + eps]);

                // Bottom CSI ribbon exit cutout
                translate([-9.5, -bz_h/2 - eps, face_t + 0.6])
                    cube([19.0, bz_h/2 + cam_bot_y + 2.5, bz_t]);
            }

            // 4x internal Ø4.8 mm standoff sleeves (z = face_t .. bz_t)
            // Clamps OV5647 PCB solidly against backplate/cradle standoffs!
            for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
                translate([sx * cam_hole_dx/2, cam_bot_y + sy, face_t - eps])
                    cylinder(d = 4.8, h = bz_t - face_t + eps);
            }
        }

        // Clear lens aperture centered at OV5647 optical axis
        translate([0, cam_bot_y + cam_lens_y, -eps])
            cylinder(d1 = cam_lens_d + 2.0, d2 = cam_lens_d, h = face_t + 2*eps);

        // 4x M2 through-holes (countersunk on front) through face + internal sleeves
        for (sx = [-1, 1], sy = [cam_hole_y_bot, cam_hole_y_top]) {
            translate([sx * cam_hole_dx/2, cam_bot_y + sy, -eps]) {
                cylinder(d = m2_clear, h = bz_t + 2*eps);
                cylinder(d1 = 4.4, d2 = m2_clear, h = 1.4);
            }
        }
    }
}

v1_cam_bezel();
