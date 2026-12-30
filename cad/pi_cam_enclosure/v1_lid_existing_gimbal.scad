// ============================================================================
// v1_lid_existing_gimbal.scad — Version A Lid for Existing Nylon PTZ Bracket
// Fits user-measured 37.2 x 33.1 mm pan-tilt base flange.
// Print FLAT on underside (z = 0). 100% support-free!
// ============================================================================

include <params.scad>

module v1_lid_existing_gimbal() {
    plinth_h = 2.0;
    plinth_w = v1_base_w + 4.4;     // 41.6 mm
    plinth_d = v1_base_d + 4.4;     // 37.5 mm
    pkt_w    = v1_base_w + 0.4;     // 37.6 mm
    pkt_d    = v1_base_d + 0.4;     // 33.5 mm
    pkt_dep  = 1.6;

    difference() {
        union() {
            lid_base_plate();
            // Raised alignment plinth for existing nylon pan-tilt base
            translate([gimbal_cx, gimbal_cy, lid_t - eps])
                rounded_box_c(plinth_w, plinth_d, plinth_h + eps, 3.0);
        }

        // Shallow alignment pocket matching 37.2 x 33.1 mm base flange
        translate([gimbal_cx, gimbal_cy, lid_t + plinth_h - pkt_dep])
            rounded_box_c(pkt_w, pkt_d, pkt_dep + eps, 2.2);

        // Center clearance bore for pan-servo horn screw
        translate([gimbal_cx, gimbal_cy, -eps])
            cylinder(d = 10.5, h = lid_t + plinth_h + 2*eps);

        // 4x rounded-rect M3 mounting slots matched to user-measured 32.5 x 31.5 mm
        // outer-to-outer (~29.5 x 28.5 mm center-to-center) nylon bracket holes.
        // Centers at ±14.8 (X), ±14.0 (Y); slot 6.0 x 5.2 adjusts M3 across 26.6..32.6 (X)
        // and 25.8..30.2 (Y) [M2.5: 25.3..30.7 Y] — use flat washers under heads AND nuts!
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([gimbal_cx + sx * 14.8, gimbal_cy + sy * 14.0, -eps])
                linear_extrude(height = lid_t + plinth_h + 2*eps)
                    rounded_rect_c_2d(6.0, 5.2, 2.0);
        }
    }
}

v1_lid_existing_gimbal();
