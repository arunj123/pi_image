// ============================================================================
// assembly_v1_preview.scad — Version A Complete Assembly Preview
// (Shared Base + Existing Nylon PTZ Reference + Camera Backplate + Bezel)
// ============================================================================

include <params.scad>
use <shared_base_enclosure.scad>
use <shared_tpu_accessories.scad>
use <v1_lid_existing_gimbal.scad>
use <v1_cam_backplate.scad>
use <v1_cam_bezel.scad>

module v1_existing_gimbal_ref() {
    // Simplified reference silhouette of the user's 37.2 x 33.1 mm nylon PTZ
    color([0.16, 0.16, 0.18, 0.85]) {
        // Base flange seated in pocket (bottom at z=0)
        rounded_box_c(v1_base_w, v1_base_d, 3.0, 2.0);
        // Pan hub
        translate([0, 0, 3.0]) cylinder(d = 20.0, h = 10.0);
        // Mid yoke silhouette
        translate([-18.0, -14.0, 13.0]) cube([36.0, 28.0, 26.0]);
        // Tilt camera plate (38.6 x 35.7 mm) facing front (-Y)
        translate([0, -18.0, 46.0]) rotate([90, 0, 0])
            rounded_box_c(v1_tilt_w, v1_tilt_h, 3.2, 2.0);
    }
}

module assembly_v1() {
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

    // Lid (PETG / PLA) — sits flat inside base rim at z = base_h
    color([0.30, 0.34, 0.40])
    translate([0, 0, base_h]) v1_lid_existing_gimbal();

    // Existing nylon bracket reference seated inside plinth pocket (z = 31.6)
    translate([gimbal_cx, gimbal_cy, base_h + lid_t + 0.4])
        v1_existing_gimbal_ref();

    // Camera adapter backplate (bp_t=3.5, so_h=4.5) + OV5647 (t=1.0) + clamping bezel
    // Bezel internal sleeves seat directly on camera PCB front face at z = 9.0 (zero gap!)
    translate([gimbal_cx, gimbal_cy - 21.2, base_h + lid_t + 0.4 + 46.0]) {
        rotate([90, 0, 0]) {
            color([0.85, 0.50, 0.18]) v1_cam_backplate();
            translate([0, -15.75, 9.0]) pi_cam_v13_dummy();
            color([0.92, 0.55, 0.20])
            translate([0, -3.75, 9.0 + v2_bezel_d]) rotate([0, 180, 0]) v1_cam_bezel();
        }
    }
}

assembly_v1();
