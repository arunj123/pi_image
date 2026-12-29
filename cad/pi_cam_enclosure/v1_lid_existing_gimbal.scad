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

        // 4x rounded-rect M3 mounting slots accommodating BOTH X & Y bracket variance
        // Centers at ±15.0 (X), ±13.0 (Y); slot 6.2 x 4.6 -> M3 shank adjusts ±13.55..16.45 (X)
        // and ±12.35..13.65 (Y) — use M3 flat washers under screw heads!
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([gimbal_cx + sx * 15.0, gimbal_cy + sy * 13.0, -eps])
                linear_extrude(height = lid_t + plinth_h + 2*eps)
                    rounded_rect_c_2d(6.2, 4.6, 2.0);
        }
    }
}

v1_lid_existing_gimbal();
