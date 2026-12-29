// ============================================================================
// shared_tpu_accessories.scad — Printable TPU 95A Damping & Grommet Kit
// Includes: 4x anti-slip feet, 1x U-shaped split cable grommet, 1x 30mm fan gasket
// Print flat on build plate (z = 0). No supports required.
// ============================================================================

include <params.scad>

module tpu_foot() {
    // 14 mm contact pad (3.0 mm tall) + 12.20 mm press-fit stud (1.15 mm tall, snug in Ø12.0 recess)
    cylinder(d = 14.0, h = 3.0);
    translate([0, 0, 3.0 - eps])
        cylinder(d1 = 12.20, d2 = 11.80, h = 1.15);
}

// 2D U-profile centered on bottom semicircle origin (0, 0).
// Bottom sits at y = -w/2; flat top sits at y = top_y.
module u_profile_2d(w, top_y) {
    r = w / 2;
    hull() {
        circle(r = r);
        translate([-r, 0]) square([w, top_y]);
    }
}

module tpu_split_grommet() {
    // U-shaped slide-in split grommet matching rear wall U-notch (10.0 wide x 14.4 tall under lid).
    // Semicircle center at (0, 0); bottom y = -5.0 (world z=14.0), barrel top y = +9.4 (world z=28.4).
    // Outer flange covers up to y = +10.4 (world z=29.4, flush below 29.6 rim).
    // 45-degree chamfered inner retention bead eliminates 90-degree overhang in TPU 95A!
    barrel_w = pwr_grom_hole_d + 0.10; // 10.1 mm snug press-fit
    bar_top  = base_h - pwr_notch_cz;  // 9.4 mm (total barrel height = 14.4 mm)
    flg_top  = bar_top + 1.0;          // 10.4 mm (total flange height = 15.4 mm)
    bead_out = 0.7;                    // 45-degree ramp height & radial flare

    difference() {
        union() {
            // Outer retaining flange (flat on build plate, z = 0..1.8)
            linear_extrude(height = 1.8)
                u_profile_2d(barrel_w + 3.4, flg_top);

            // Wall seat barrel (matches wall = 2.4 mm)
            translate([0, 0, 1.8 - eps])
                linear_extrude(height = wall + eps)
                    u_profile_2d(barrel_w, bar_top);

            // Inner 45-deg retention bead: flare out (z = 4.2..4.9) then taper back in (z = 4.9..5.6)
            // Flat top stays clamped at y = bar_top so lid never pinches the bead.
            hull() {
                translate([0, 0, 1.8 + wall - eps])
                    linear_extrude(height = 0.02)
                        u_profile_2d(barrel_w, bar_top);
                translate([0, 0, 1.8 + wall + bead_out])
                    linear_extrude(height = 0.02)
                        intersection() {
                            offset(r = bead_out) u_profile_2d(barrel_w, bar_top);
                            translate([-(barrel_w + 2*bead_out), -barrel_w])
                                square([2*(barrel_w + 2*bead_out), barrel_w + bar_top]);
                        }
            }
            hull() {
                translate([0, 0, 1.8 + wall + bead_out])
                    linear_extrude(height = 0.02)
                        intersection() {
                            offset(r = bead_out) u_profile_2d(barrel_w, bar_top);
                            translate([-(barrel_w + 2*bead_out), -barrel_w])
                                square([2*(barrel_w + 2*bead_out), barrel_w + bar_top]);
                        }
                translate([0, 0, 1.8 + wall + 2*bead_out])
                    linear_extrude(height = 0.02)
                        u_profile_2d(barrel_w, bar_top);
            }
        }

        // Snug cable bore (Ø3.2 mm centered 5.0 mm from curved bottom = origin (0, 0))
        translate([0, 0, -eps])
            cylinder(d = 3.2, h = 7.0);

        // 0.8 mm vertical top slit so pre-soldered red+black leads slip in sideways
        translate([-0.4, 0, -eps])
            cube([0.8, flg_top + 2.0, 7.0]);
    }
}

module tpu_fan_gasket() {
    // 30x30x1.2 mm anti-vibration gasket between lid underside and LD3007MS fan
    difference() {
        rounded_box_c(fan_sz, fan_sz, fan_gasket_t, 2.5);
        translate([0, 0, -eps])
            cylinder(d = fan_bore_d, h = fan_gasket_t + 2*eps);
        for (dx = [-1, 1], dy = [-1, 1])
            translate([dx*fan_hole_pitch/2, dy*fan_hole_pitch/2, -eps])
                cylinder(d = m3_clear, h = fan_gasket_t + 2*eps);
    }
}

// Arranged neatly as a single build-plate kit
module shared_tpu_plate() {
    // 4x Feet
    translate([-26, -12, 0]) tpu_foot();
    translate([-9,  -12, 0]) tpu_foot();
    translate([-26,   6, 0]) tpu_foot();
    translate([-9,    6, 0]) tpu_foot();

    // 1x U-Shaped Split Power Grommet (centered slightly forward so cleanly separated)
    translate([5, -6, 0]) tpu_split_grommet();

    // 1x 30 mm Fan Gasket (cleanly separated from grommet and feet)
    translate([32, 4, 0]) tpu_fan_gasket();
}

shared_tpu_plate();
