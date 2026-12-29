// ============================================================================
// v2_lid_printed_pan_base.scad — Version B Lid w/ Integrated SG90 Pan Turret (PLA)
// Drops an SG90 micro servo straight in from the TOP (no printed splines!).
// Front & rear thrust arches support the rotating v2_pan_yoke under load while
// leaving the top channel completely open for servo insertion & both M2 screws.
// ============================================================================

include <params.scad>

module v2_lid_printed_pan_base() {
    servo_cx   = gimbal_cx - sg90_center_off; // 63.1 mm (tail points -X away from CSI slot)
    body_w_pkt = sg90_body_l + 0.5;           // 23.3 mm
    body_d_pkt = sg90_body_w + 0.5;           // 12.7 mm
    tur_x1     = servo_cx - sg90_flange_l/2 - 1.2; // 45.8 mm (clear of fan grille!)
    tur_x2     = 82.4;                        // aligns flush with Ø27.6 mm thrust arches (zero overhang, 7.6 mm clear of CSI slot!)
    tur_w      = tur_x2 - tur_x1;             // 34.8 mm
    tur_cx     = (tur_x1 + tur_x2) / 2;       // 63.2 mm
    tur_d      = 28.0;                        // matches Ø28 mm thrust arches with zero overhang

    union() {
        lid_base_plate();

        difference() {
            // Main turret housing (z = lid_t .. v2_turret_base_z = 21.3)
            translate([tur_cx, gimbal_cy, lid_t - eps])
                rounded_box_c(tur_w, tur_d, v2_turret_base_z - lid_t + eps, 3.0);

            // SG90 body pocket (starts 2.5 mm above lid_t for wire exit channel)
            translate([servo_cx - body_w_pkt/2, gimbal_cy - body_d_pkt/2, lid_t + 2.5])
                cube([body_w_pkt, body_d_pkt, v2_turret_base_z]);

            // Rear wire exit channel (leads straight toward servo wire slot at y = 49..53.5)
            translate([servo_cx - 3.5, gimbal_cy, lid_t + 2.5])
                cube([7.0, tur_d/2 + 1.5, 5.0]);

            // 2x M2 pilot holes for SG90 mounting flange (pitch 27.5 mm)
            for (sx = [-1, 1]) {
                translate([servo_cx + sx * sg90_pitch/2, gimbal_cy, v2_turret_base_z - 12.0])
                    cylinder(d = m2_tap, h = 13.0);
            }
        }

        // Front & Rear raised crescent thrust-bearing arches (z = v2_turret_base_z .. v2_gear_top_z)
        // Central slot cuts cleanly ALL THE WAY UP so SG90 drops straight in from above!
        difference() {
            translate([gimbal_cx, gimbal_cy, v2_turret_base_z - eps])
                cylinder(d = 27.6, h = v2_gear_top_z - v2_turret_base_z + eps);

            // Open drop-in channel matching SG90 flange width (13.6 mm wide, full height!)
            translate([gimbal_cx - 20.0, gimbal_cy - 6.8, v2_turret_base_z - 0.5])
                cube([40.0, 13.6, (v2_gear_top_z - v2_turret_base_z) + 2.0]);

            // Inner clearance bore for SG90 upper gear tower (Ø14.0 mm)
            translate([gimbal_cx, gimbal_cy, v2_turret_base_z - 0.5])
                cylinder(d = 14.0, h = (v2_gear_top_z - v2_turret_base_z) + 2.0);
        }
    }
}

v2_lid_printed_pan_base();
