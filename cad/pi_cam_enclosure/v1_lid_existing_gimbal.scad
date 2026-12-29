// ============================================================================
// v1_lid_existing_gimbal.scad — Version A Lid for Existing Nylon PTZ Bracket (PLA)
// Fits user-measured 37.2 x 33.1 mm pan-tilt base flange.
// Print upside-down OR flat on outer top (plinth up, check minor rim bridging).
// Recommended: Print flat with z = 0 (lid underside) on plate, lip trimmed or tiny support.
// Best orientation: Flip X 180° in slicer (top flat on bed) if omitting raised plinth,
// or print plinth UP with standard tree support under perimeter lip only.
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

        // 4x elongated M3 mounting slots accommodating slight nylon bracket variance
        // Spans ±13.5..16.5 mm (X) by ±11.5..14.5 mm (Y)
        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([gimbal_cx + sx * 15.0, gimbal_cy + sy * 13.0, -eps])
                linear_extrude(height = lid_t + plinth_h + 2*eps)
                    slot_x_2d(6.2, m3_clear);
        }
    }
}

v1_lid_existing_gimbal();
