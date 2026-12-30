// ============================================================================
// assembly_v2_preview.scad — Version B Complete Assembly Preview
// (Shared Base + Printed Pan Turret + U-Yoke + Tilt Cradle + Shared Bezel)
// ============================================================================

include <params.scad>
use <shared_base_enclosure.scad>
use <shared_tpu_accessories.scad>
use <v2_lid_printed_pan_base.scad>
use <v2_pan_clamp.scad>
use <v2_pan_yoke.scad>
use <v2_tilt_camera_cradle.scad>
use <v1_cam_bezel.scad>

module assembly_v2() {
    yoke_z = base_h + v2_thrust_top_z + 0.3; // 64.0 mm (clears 4.3 mm blue boss by 1.7 mm; fits H=9.0 mm horn!)

    // Base housing (PETG / PLA)
    color([0.22, 0.24, 0.28]) shared_base_enclosure();

    // TPU feet under base
    color([0.12, 0.12, 0.12])
    for (fx = [11.0, enc_w - 11.0], fy = [11.0, enc_d - 11.0])
        translate([fx, fy, -3.0]) tpu_foot();

    // U-shaped TPU split grommet in rear U-notch
    color([0.12, 0.12, 0.12])
    translate([pwr_grom_x, enc_d + 1.8, pwr_notch_cz])
        rotate([90, 0, 0]) tpu_split_grommet();

    // Hardware dummies inside base
    translate([pi_x, pi_y, pi_pcb_bot_z]) pi_zero_2w_dummy();
    translate([fan_cx, fan_cy, fan_bot_z]) fan_30mm_dummy();

    // Version B Lid with integrated SG90 Pan Turret (flat on z = 0, sits inside base rim)
    color([0.30, 0.34, 0.40])
    translate([0, 0, base_h]) v2_lid_printed_pan_base();

    // Pan SG90 dummy inside turret (tail points -X)
    translate([gimbal_cx, gimbal_cy, base_h + v2_turret_base_z])
        sg90_dummy();

    // Pan SG90 -X flange clamp strap (straddles open full-height cable slot)
    color([0.92, 0.55, 0.20])
    translate([gimbal_cx - sg90_center_off - sg90_pitch/2, gimbal_cy, base_h + v2_turret_base_z + sg90_flange_t])
        v2_pan_clamp();

    // Printed Pan Yoke seated above thrust arches
    color([0.92, 0.55, 0.20])
    translate([gimbal_cx, gimbal_cy, yoke_z])
        v2_pan_yoke();

    // Tilt SG90 dummy mounted honestly on OUTER face of right upright (x = +27.2..+29.7 flange)
    // Shaft faces -X into cradle (4.3 mm boss clears cradle by 3.4 mm; H=9.0 horn clears recess floor by 0.2 mm), body tail +Y!
    translate([gimbal_cx + v2_yoke_inner_r + v2_yoke_wall + sg90_flange_t, gimbal_cy, yoke_z + v2_tilt_axis_z])
        rotate([0, -90, 0])
            rotate([0, 0, -90])
                sg90_dummy();

    // Printed Tilt Camera Cradle + OV5647 + Shared Clamping Bezel facing front (-Y)
    translate([gimbal_cx, gimbal_cy + v2_cradle_axis_z, yoke_z + v2_tilt_axis_z])
        rotate([90, 0, 0]) {
            color([0.24, 0.62, 0.85]) v2_tilt_camera_cradle();
            translate([0, -12.0, v2_cradle_depth]) pi_cam_v13_dummy();
            color([0.92, 0.55, 0.20])
                translate([0, 0, v2_cradle_depth + v2_bezel_d])
                    rotate([0, 180, 0]) v1_cam_bezel();
        }
}

assembly_v2();
