// ============================================================================
// v2_pan_clamp.scad — Version B Pan SG90 -X Flange Clamp Strap (PETG / PLA)
// Straddles the full-height open -X tail cable slot in v2_lid_printed_pan_base
// using 2x M2x8 self-tapping screws at y = ±6.5 mm.
// Print flat on build plate (z = 0). No supports required.
// ============================================================================

include <params.scad>

module v2_pan_clamp() {
    difference() {
        rounded_box_c(4.4, 18.5, 2.5, 1.2);
        for (sy = [-1, 1]) {
            translate([0, sy * 6.5, -eps])
                cylinder(d = m2_clear, h = 2.5 + 2*eps);
        }
    }
}

v2_pan_clamp();
