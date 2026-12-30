// ============================================================================
// v2_lid_printed_pan_base.scad — Version B Lid w/ Integrated SG90 Pan Turret
// Drops a pre-soldered SG90 micro servo straight in from the TOP with a
// full-height -X open cable slot (no desoldering needed!) + clamp strap holes.
// Crescent thrust arches rise to z = 35.3 mm to clear the measured 23.5 mm
// case / 4.3 mm blue boss (33.6 mm) by 1.7 mm and fit H = 9.0 mm horn height.
// Print FLAT on underside (z = 0). 100% support-free!
// ============================================================================

include <params.scad>

module v2_lid_printed_pan_base() {
    servo_cx   = gimbal_cx - sg90_center_off;       // 63.1 mm (tail points -X away from CSI slot)
    body_w_pkt = sg90_body_l + 0.5;                 // 23.3 mm
    body_d_pkt = sg90_body_w + 0.5;                 // 12.7 mm
    tur_x1     = servo_cx - sg90_flange_l/2 - 1.2;  // 45.8 mm (clear of fan countersinks!)
    tur_x2     = 82.4;                              // aligns flush with Ø27.6 mm thrust arches (7.6 mm clear of CSI slot)
    tur_w      = tur_x2 - tur_x1;                   // 36.6 mm
    tur_cx     = (tur_x1 + tur_x2) / 2;             // 64.1 mm
    tur_d      = 28.0;                              // matches thrust arches cleanly

    union() {
        lid_base_plate();

        difference() {
            // Main turret housing (z = lid_t .. v2_turret_base_z = 22.8)
            translate([tur_cx, gimbal_cy, lid_t - eps])
                rounded_box_c(tur_w, tur_d, v2_turret_base_z - lid_t + eps, 3.0);

            // SG90 body pocket (z = 4.8..22.8 -> 18.0 mm deep, 1.0 mm clearance below 17.0 body)
            translate([servo_cx - body_w_pkt/2, gimbal_cy - body_d_pkt/2, lid_t + 2.0])
                cube([body_w_pkt, body_d_pkt, v2_turret_base_z]);

            // Full-height open -X tail cable slot (z = 4.8..23.3, 5.0 mm wide)
            // Lets pre-soldered Pan SG90 drop straight in from above with zero cable pinching!
            translate([tur_x1 - 1.0, gimbal_cy - 2.5, lid_t + 2.0])
                cube([servo_cx - body_w_pkt/2 + 1.0 - (tur_x1 - 1.0), 5.0, v2_turret_base_z - (lid_t + 2.0) + 1.0]);

            // +X M2 pilot hole for SG90 mounting flange (shaft end)
            translate([servo_cx + sg90_pitch/2, gimbal_cy, v2_turret_base_z - 10.0])
                cylinder(d = m2_tap, h = 11.0);

            // 2x straddling M2 pilot holes on -X end (y = 21.3, 36.7) for v2_pan_clamp strap
            // y = ±7.7 mm clears ±6.1 mm SG90 flange by 0.6 mm per side (5.45 mm wall to turret edge)
            for (sy = [-1, 1]) {
                translate([servo_cx - sg90_pitch/2, gimbal_cy + sy * v2_clamp_hole_y, v2_turret_base_z - 10.0])
                    cylinder(d = m2_tap, h = 11.0);
            }
        }

        // Front & Rear raised crescent thrust-bearing arches (z = v2_turret_base_z .. v2_thrust_top_z = 35.3)
        // Clears the measured 4.3 mm blue gear boss (33.6 mm) by 1.7 mm; open central drop-in channel!
        difference() {
            translate([gimbal_cx, gimbal_cy, v2_turret_base_z - eps])
                cylinder(d = 27.6, h = v2_thrust_top_z - v2_turret_base_z + eps);

            // Open drop-in channel matching SG90 flange width (13.6 mm wide, full height)
            translate([gimbal_cx - 20.0, gimbal_cy - 6.8, v2_turret_base_z - 0.5])
                cube([40.0, 13.6, (v2_thrust_top_z - v2_turret_base_z) + 2.0]);

            // Inner clearance bore for SG90 upper gear tower & boss (Ø14.0 mm)
            translate([gimbal_cx, gimbal_cy, v2_turret_base_z - 0.5])
                cylinder(d = 14.0, h = (v2_thrust_top_z - v2_turret_base_z) + 2.0);
        }
    }
}

v2_lid_printed_pan_base();
