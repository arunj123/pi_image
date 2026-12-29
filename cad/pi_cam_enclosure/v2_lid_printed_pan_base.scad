// ============================================================================
// v2_lid_printed_pan_base.scad — Version B Lid w/ Integrated SG90 Pan Turret
// Drops an SG90 micro servo straight in from the TOP (no printed splines!).
// Front & rear thrust arches rise to z = 32.2 mm to clear the Ø11.8 mm SG90
// gear boss by 0.2 mm while supporting v2_pan_yoke under load.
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
            // Main turret housing (z = lid_t .. v2_turret_base_z = 22.3)
            translate([tur_cx, gimbal_cy, lid_t - eps])
                rounded_box_c(tur_w, tur_d, v2_turret_base_z - lid_t + eps, 3.0);

            // SG90 body pocket (z = 4.8..22.3 -> 17.5 mm deep, 1.5 mm clearance below 16.0 body)
            translate([servo_cx - body_w_pkt/2, gimbal_cy - body_d_pkt/2, lid_t + 2.0])
                cube([body_w_pkt, body_d_pkt, v2_turret_base_z]);

            // -X tail-end wire relief groove (x = 48.0..53.0, z = 4.8..10.8, safely below -X M2 pilot at z=12.3..22.3)
            // Routes the SG90 tail cable smoothly out the rear (+Y) face toward the lid servo slot!
            translate([48.0, gimbal_cy - 2.5, lid_t + 2.0])
                cube([5.0, tur_d/2 + 4.0, 6.0]);

            // 2x M2 pilot holes for SG90 mounting flange (pitch 27.5 mm, z = 12.3..22.3)
            for (sx = [-1, 1]) {
                translate([servo_cx + sx * sg90_pitch/2, gimbal_cy, v2_turret_base_z - 10.0])
                    cylinder(d = m2_tap, h = 11.0);
            }
        }

        // Front & Rear raised crescent thrust-bearing arches (z = v2_turret_base_z .. v2_thrust_top_z = 32.2)
        // Clears the Ø11.8 mm gear boss by 0.2 mm; open central drop-in channel for SG90 & flange!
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
