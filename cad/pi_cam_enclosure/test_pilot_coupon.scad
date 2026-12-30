// ============================================================================
// test_pilot_coupon.scad — Parametric M2 / M2.5 / M3 Self-Tap & Clearance Coupon
// Uses exact pilot & clearance diameters from params.scad.
// Print flat on build plate (z = 0). No supports required.
// ============================================================================

include <params.scad>
$fn = 64;

module test_pilot_coupon() {
    block_w     = 52.0;
    block_d     = 24.0;
    block_h     = 8.0;
    corner_r    = 2.5;
    floor_solid = 2.0;                  // solid floor under 6.0 mm blind pilot holes
    chamfer_h   = 0.4;                  // 45-degree top lead-in chamfer

    col_xs      = [14.0, 28.0, 42.0];   // M2, M2.5, M3 columns
    clear_ds    = [m2_clear, m25_clear, m3_clear];
    tap_ds      = [m2_tap, m25_tap, m3_tap];
    labels      = ["2", "2.5", "3"];

    clear_y     = 6.5;                  // front row: clearance through-holes ("C")
    tap_y       = 17.5;                 // rear row: 6.0 mm blind tap pilots ("T")
    label_y     = 12.0;
    label_depth = 0.5;
    label_sz    = 3.5;

    difference() {
        rounded_box(block_w, block_d, block_h, corner_r);

        for (i = [0 : 2]) {
            // Front row: through clearance hole
            translate([col_xs[i], clear_y, -eps])
                cylinder(d = clear_ds[i], h = block_h + 2 * eps);

            // Rear row: 6.0 mm blind self-tap pilot hole + 0.4 mm 45-deg top chamfer
            translate([col_xs[i], tap_y, floor_solid])
                cylinder(d = tap_ds[i], h = block_h - floor_solid + eps);
            translate([col_xs[i], tap_y, block_h - chamfer_h])
                cylinder(d1 = tap_ds[i], d2 = tap_ds[i] + 2 * chamfer_h, h = chamfer_h + eps);

            // Top face debossed size label
            translate([col_xs[i], label_y, block_h - label_depth])
                linear_extrude(height = label_depth + eps)
                    text(labels[i], size = label_sz, halign = "center", valign = "center");
        }

        // Row labels: "C" (clearance) and "T" (tap pilot)
        translate([5.5, clear_y, block_h - label_depth])
            linear_extrude(height = label_depth + eps)
                text("C", size = label_sz, halign = "center", valign = "center");

        translate([5.5, tap_y, block_h - label_depth])
            linear_extrude(height = label_depth + eps)
                text("T", size = label_sz, halign = "center", valign = "center");
    }
}

test_pilot_coupon();
