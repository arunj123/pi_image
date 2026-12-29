// ============================================================================
// shared_tpu_accessories.scad — Printable TPU 95A Damping & Grommet Kit
// Includes: 4x anti-slip feet, 1x split grooved cable grommet, 1x 30mm fan gasket
// Print flat on build plate (z = 0). No supports required.
// ============================================================================

include <params.scad>

module tpu_foot() {
    // 14 mm contact pad (3.0 mm tall) + 11.7 mm snap-in stud (1.1 mm tall)
    cylinder(d = 14.0, h = 3.0);
    translate([0, 0, 3.0 - eps])
        cylinder(d1 = 11.75, d2 = 11.4, h = 1.15);
}

module tpu_split_grommet() {
    // Split grommet installs around already-soldered power cable without desoldering!
    difference() {
        union() {
            // Outer retaining flange
            cylinder(d = 13.8, h = 1.8);
            // Wall seat barrel (matches wall = 2.4 mm + slight compression)
            translate([0, 0, 1.8 - eps])
                cylinder(d = pwr_grom_hole_d + 0.15, h = wall + 0.2);
            // Inner retaining lip (chamfered to snap through Ø10 mm hole)
            translate([0, 0, 1.8 + wall + 0.1])
                cylinder(d1 = 12.2, d2 = 9.4, h = 1.6);
        }
        // Cable bore (4.5 mm for dual 20-22 AWG leads)
        translate([0, 0, -eps])
            cylinder(d = 4.5, h = 7.0);
        // Radial slit so cable slips sideways into grommet
        translate([0, -0.45, -eps])
            cube([8.0, 0.9, 7.0]);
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

    // 1x Split Power Grommet
    translate([4, -10, 0]) tpu_split_grommet();

    // 1x 30 mm Fan Gasket (cleanly separated from grommet and feet)
    translate([32, 4, 0]) tpu_fan_gasket();
}

shared_tpu_plate();
