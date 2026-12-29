// ============================================================================
// params.scad — Master Parametric Dimensions for Pi Zero 2 W Camera Enclosure
// Printer target: Anycubic Kobra 3 V2 (0.4 mm nozzle, 0.20 mm layer height)
// Compatible with OpenSCAD 2021.01+
// All units in millimeters (mm).
// ============================================================================

$fn = 36;
eps = 0.05;

// --- FDM Print Tolerances & Fasteners (PLA / TPU 95A) ---
wall        = 2.4;
floor_t     = 2.4;
lid_t       = 2.8;
tol         = 0.25;

m2_tap      = 1.85;
m2_clear    = 2.30;
m25_tap     = 2.35;
m25_clear   = 2.80;
m3_tap      = 2.80;
m3_clear    = 3.30;

// 1/4"-20 tripod hex nut (standard UNC: 7/16" AF = 11.11 mm, ~5.6 mm thick)
tripod_nut_af   = 11.35;
tripod_nut_h    = 5.8;
tripod_bore_d   = 6.6;

// --- Master Enclosure Envelope (Shared by v1 & v2) ---
enc_w       = 100.0;
enc_d       = 60.0;
enc_r       = 4.0;
cavity_h    = 26.0;
base_h      = floor_t + cavity_h;       // 28.4 mm
total_h     = base_h + lid_t;           // 31.2 mm
lid_lip_h   = 1.2;
lid_lip_t   = 1.6;

// --- Raspberry Pi Zero 2 W ---
pi_w            = 65.0;
pi_d            = 30.0;
pi_t            = 1.5;
pi_r            = 3.0;
pi_hole_dx      = 58.0;                 // 3.5 mm from each edge
pi_hole_dy      = 23.0;
pi_hole_inset   = 3.5;

pi_x            = 2.8;                  // left-front placement in enclosure
pi_y            = 2.8;
pi_so_h         = 5.0;                  // clearance below PCB for +5V/GND pads
pi_so_od        = 5.6;
pi_pcb_bot_z    = floor_t + pi_so_h;    // 7.4 mm
pi_pcb_top_z    = pi_pcb_bot_z + pi_t;  // 8.9 mm

// User-measured green heatsink height from BOTTOM of Pi Zero 2 W PCB
pi_heatsink_h   = 10.9;
pi_hs_top_z     = pi_pcb_bot_z + pi_heatsink_h; // 18.3 mm

// Pi Zero 2 W port centerlines along front I/O edge (relative to PCB x=0)
pi_hdmi_x       = 12.4;                 // Mini-HDMI
pi_usb_x        = 41.4;                 // Micro-USB OTG
pi_pwr_x        = 54.0;                 // Micro-USB PWR IN
pi_sd_y         = 16.9;                 // microSD slot center from front edge (y=0)

// --- Cooling Fan (LD3007MS 30x30x7 mm) ---
fan_sz          = 30.0;
fan_h           = 7.0;
fan_hole_pitch  = 24.0;
fan_bore_d      = 27.5;
fan_cx          = 28.0;                 // centered over Pi green heatsink
fan_cy          = 21.0;
fan_bot_z       = base_h - fan_h;       // 21.4 mm (3.1 mm gap over heatsink!)
fan_gasket_t    = 1.2;

// --- 4x Enclosure Lid M3 Screw Towers ---
tower_od        = 7.2;
tower_pos = [
    [7.0,  38.5],                       // mid-left behind Pi, clear of fan
    [7.0,  53.0],                       // rear-left
    [93.0, 53.0],                       // rear-right
    [93.0, 7.0]                         // front-right
];

// --- Rear Power Cable Grommet Port ---
pwr_grom_x      = 80.0;
pwr_grom_z      = 11.5;
pwr_grom_hole_d = 10.0;

// --- Gimbal & Cable Slot Coordinates on Lid ---
gimbal_cx       = 68.5;
gimbal_cy       = 29.0;

// Existing nylon pan-tilt bracket (user-measured)
v1_base_w       = 37.2;
v1_base_d       = 33.1;
v1_tilt_w       = 38.6;
v1_tilt_h       = 35.7;
v1_tilt_pitch   = 22.0;

// Lid cable exit slots
csi_slot_x1     = 90.0;
csi_slot_x2     = 94.0;                 // 4.0 mm wide slot
csi_slot_y1     = 14.0;
csi_slot_y2     = 35.0;                 // 21.0 mm long

servo_slot_x1   = 63.0;
servo_slot_x2   = 74.0;                 // 11.0 mm long
servo_slot_y1   = 49.0;
servo_slot_y2   = 53.5;                 // 4.5 mm wide

// --- Raspberry Pi Camera Module Rev 1.3 (OV5647) ---
cam_w           = 25.0;
cam_h           = 24.0;
cam_t           = 1.0;
cam_hole_dx     = 21.0;                 // x = 2.0, 23.0 mm from left edge
cam_hole_dy     = 12.5;                 // y = 9.5, 22.0 mm from bottom/ribbon edge
cam_hole_y_bot  = 9.5;
cam_hole_y_top  = 22.0;
cam_lens_x      = 12.5;
cam_lens_y      = 14.5;                 // from bottom/ribbon edge
cam_lens_d      = 11.5;                 // clear aperture for lens + bezel chamfer
cam_csi_w       = 21.5;                 // rear 15-pin CSI connector bay
cam_csi_h       = 7.5;
cam_csi_depth   = 3.8;

// --- SG90 Micro Servo ---
sg90_body_l     = 22.8;
sg90_body_w     = 12.2;
sg90_body_h     = 22.5;
sg90_flange_l   = 32.2;
sg90_flange_t   = 2.5;
sg90_flange_z   = 16.0;                 // bottom of body to underside of flange
sg90_pitch      = 27.5;                 // mounting screw center-to-center
sg90_shaft_off  = 6.0;                  // shaft center from front end of body
sg90_center_off = sg90_body_l/2 - sg90_shaft_off; // 5.4 mm offset from shaft to body center
sg90_horn_hub_d = 7.6;
sg90_horn_arm_w = 5.6;
sg90_horn_t     = 2.0;

// --- Version B: Printed Pan-Tilt Mechanism Parameters ---
v2_turret_base_z = 21.3;                // flange underside height in lid local coords (world 49.7)
v2_gear_top_z    = 27.8;                // SG90 gear-tower top in lid local coords (world 56.2)
v2_yoke_inner_w  = 36.0;                // inner span between left & right uprights (±18.0)
v2_yoke_wall     = 4.0;                 // upright wall thickness
v2_yoke_base_t   = 5.0;                 // yoke floor thickness
v2_tilt_axis_z   = 26.0;                // tilt axis height above yoke bottom
v2_cradle_w      = 30.0;                // outer cradle width (±15.0, fits inside 36.0 span)
v2_cradle_h      = 28.0;                // outer cradle height
v2_cradle_depth  = 10.0;                // rear depth behind PCB front (4.5 back + 4.5 CSI + 1.0 PCB)
v2_cradle_axis_z = 4.0;                 // tilt axis z inside solid 4.5 mm back wall
v2_bezel_d       = 6.5;                 // shared front shroud thickness

// ============================================================================
// Reusable 2D / 3D Primitives (OpenSCAD 2021.01 compatible)
// ============================================================================

module rounded_rect_2d(w, d, r) {
    rr = min(r, min(w, d) / 2 - 0.01);
    hull() {
        translate([rr, rr])         circle(r = rr);
        translate([w - rr, rr])     circle(r = rr);
        translate([rr, d - rr])     circle(r = rr);
        translate([w - rr, d - rr]) circle(r = rr);
    }
}

module rounded_rect_c_2d(w, d, r) {
    translate([-w/2, -d/2]) rounded_rect_2d(w, d, r);
}

module rounded_box(w, d, h, r) {
    linear_extrude(height = h) rounded_rect_2d(w, d, r);
}

module rounded_box_c(w, d, h, r) {
    translate([-w/2, -d/2, 0]) rounded_box(w, d, h, r);
}

// 2D capsule / slot along X centered at origin
module slot_x_2d(len, wid) {
    r = wid / 2;
    if (len <= wid) {
        circle(r = r);
    } else {
        hull() {
            translate([-(len - wid)/2, 0]) circle(r = r);
            translate([ (len - wid)/2, 0]) circle(r = r);
        }
    }
}

// 2D capsule / slot along Y centered at origin
module slot_y_2d(wid, len) {
    rotate([0, 0, 90]) slot_x_2d(len, wid);
}

// Printable horizontal teardrop hole along Y (prevents top sagging)
module teardrop_y(d, h) {
    r = d / 2;
    rotate([-90, 0, 0]) linear_extrude(height = h, center = true) {
        union() {
            circle(r = r);
            polygon([[-r*0.707, -r*0.707], [0, -r*1.414], [r*0.707, -r*0.707]]);
        }
    }
}

// Printable horizontal teardrop hole along X (top peak at +Z)
module teardrop_x(d, h) {
    r = d / 2;
    rotate([0, 90, 0]) linear_extrude(height = h, center = true) {
        union() {
            circle(r = r);
            polygon([[-r*0.707, -r*0.707], [-r*1.414, 0], [-r*0.707, r*0.707]]);
        }
    }
}

// Shared base lid plate with fan grille, cable slots, M3 holes, and alignment lip
module lid_base_plate() {
    union() {
        difference() {
            // Main lid plate (z = 0..lid_t in local frame; sits at world z = base_h)
            rounded_box(enc_w, enc_d, lid_t, enc_r);

            // 4x countersunk M3 enclosure screw holes
            for (p = tower_pos) {
                translate([p[0], p[1], -eps])
                    cylinder(d = m3_clear, h = lid_t + 2*eps);
                translate([p[0], p[1], lid_t - 1.6])
                    cylinder(d1 = m3_clear, d2 = 6.2, h = 1.6 + eps);
            }

            // 30 mm cooling fan intake grille (slotted concentric bars for finger safety)
            translate([fan_cx, fan_cy, -eps]) {
                difference() {
                    cylinder(d = fan_bore_d, h = lid_t + 2*eps);
                    // Cross bars + ring for strong printable grille
                    for (ang = [0, 90])
                        rotate([0, 0, ang])
                            translate([-fan_bore_d/2 - 1, -1.0, -eps])
                                cube([fan_bore_d + 2, 2.0, lid_t + 4*eps]);
                    difference() {
                        cylinder(d = 15.0, h = lid_t + 4*eps);
                        translate([0, 0, -eps])
                            cylinder(d = 11.4, h = lid_t + 6*eps);
                    }
                }
            }

            // 4x M3 fan mounting holes (24x24 mm, countersunk on top)
            for (dx = [-1, 1], dy = [-1, 1]) {
                fx = fan_cx + dx * fan_hole_pitch/2;
                fy = fan_cy + dy * fan_hole_pitch/2;
                translate([fx, fy, -eps])
                    cylinder(d = m3_clear, h = lid_t + 2*eps);
                translate([fx, fy, lid_t - 1.5])
                    cylinder(d1 = m3_clear, d2 = 6.0, h = 1.5 + eps);
            }

            // CSI ribbon exit slot (right side of gimbal)
            translate([(csi_slot_x1 + csi_slot_x2)/2, (csi_slot_y1 + csi_slot_y2)/2, -eps])
                linear_extrude(height = lid_t + 2*eps)
                    slot_y_2d(csi_slot_x2 - csi_slot_x1, csi_slot_y2 - csi_slot_y1);

            // Servo wire pass-through slot (rear of gimbal)
            translate([(servo_slot_x1 + servo_slot_x2)/2, (servo_slot_y1 + servo_slot_y2)/2, -eps])
                linear_extrude(height = lid_t + 2*eps)
                    slot_x_2d(servo_slot_x2 - servo_slot_x1, servo_slot_y2 - servo_slot_y1);
        }

        // Stepped perimeter alignment lip on underside (fits inside cavity with tol)
        // Interrupted around the 4 screw towers and fan body
        translate([0, 0, -lid_lip_h])
        difference() {
            translate([wall + tol, wall + tol, 0])
                rounded_box(enc_w - 2*(wall + tol), enc_d - 2*(wall + tol), lid_lip_h + eps, max(1.0, enc_r - wall));
            translate([wall + tol + lid_lip_t, wall + tol + lid_lip_t, -eps])
                rounded_box(enc_w - 2*(wall + tol + lid_lip_t), enc_d - 2*(wall + tol + lid_lip_t), lid_lip_h + 3*eps, max(0.5, enc_r - wall - lid_lip_t));
            // Relief around 4 corner screw towers
            for (p = tower_pos)
                translate([p[0], p[1], -eps])
                    cylinder(d = tower_od + 2*tol + 0.8, h = lid_lip_h + 3*eps);
            // Relief for front edge fan clearance
            translate([fan_cx - fan_sz/2 - 0.5, 0, -eps])
                cube([fan_sz + 1.0, fan_cy - fan_sz/2 + 4.5, lid_lip_h + 3*eps]);
        }

        // Internal corner locating ribs around 30 mm fan (keep fan centered)
        for (dx = [-1, 1], dy = [-1, 1]) {
            rx = fan_cx + dx * (fan_sz/2 + tol + 0.8);
            ry = fan_cy + dy * (fan_sz/2 + tol + 0.8);
            translate([rx - 1.0, ry - 1.0, -3.5])
                cube([2.0, 2.0, 3.5 + eps]);
        }
    }
}

// ============================================================================
// Reference Hardware Dummy Solids (for assembly previews & section cuts only)
// ============================================================================

module pi_zero_2w_dummy() {
    color([0.1, 0.55, 0.18])
    difference() {
        rounded_box(pi_w, pi_d, pi_t, pi_r);
        for (hx = [pi_hole_inset, pi_w - pi_hole_inset],
             hy = [pi_hole_inset, pi_d - pi_hole_inset])
            translate([hx, hy, -eps]) cylinder(d = 2.75, h = pi_t + 2*eps);
    }
    // Mini-HDMI connector
    color([0.75, 0.75, 0.78])
    translate([pi_hdmi_x - 5.6, -0.5, pi_t]) cube([11.2, 7.5, 3.2]);
    // Micro-USB OTG connector
    color([0.75, 0.75, 0.78])
    translate([pi_usb_x - 3.8, -0.5, pi_t]) cube([7.6, 5.5, 2.6]);
    // Micro-USB PWR IN connector
    color([0.75, 0.75, 0.78])
    translate([pi_pwr_x - 3.8, -0.5, pi_t]) cube([7.6, 5.5, 2.6]);
    // microSD slot & card
    color([0.75, 0.75, 0.78])
    translate([0, pi_sd_y - 6.0, pi_t]) cube([12.0, 12.0, 1.8]);
    color([0.85, 0.15, 0.15])
    translate([-2.5, pi_sd_y - 5.5, pi_t + 0.3]) cube([11.0, 11.0, 1.0]);
    // Green heatsink (10.9 mm total from PCB bottom!)
    color([0.08, 0.65, 0.25])
    translate([17.5, 7.5, pi_t]) cube([15.0, 15.0, pi_heatsink_h - pi_t]);
    // RP3A0 SiP shield
    color([0.65, 0.65, 0.68])
    translate([38.0, 9.0, pi_t]) cube([11.0, 11.0, 1.2]);
}

module fan_30mm_dummy() {
    color([0.15, 0.15, 0.17])
    difference() {
        translate([-fan_sz/2, -fan_sz/2, 0]) rounded_box(fan_sz, fan_sz, fan_h, 2.5);
        translate([0, 0, -eps]) cylinder(d = fan_bore_d, h = fan_h + 2*eps);
        for (dx = [-1, 1], dy = [-1, 1])
            translate([dx*fan_hole_pitch/2, dy*fan_hole_pitch/2, -eps])
                cylinder(d = 3.2, h = fan_h + 2*eps);
    }
    color([0.12, 0.12, 0.14])
    translate([0, 0, 1.0]) cylinder(d = 14.0, h = fan_h - 2.0);
}

module pi_cam_v13_dummy() {
    // Centered in X at x=0, bottom (ribbon) edge at y=0, front face at z=0
    color([0.1, 0.55, 0.2])
    translate([-cam_w/2, 0, -cam_t])
    difference() {
        cube([cam_w, cam_h, cam_t]);
        for (dx = [-1, 1], hy = [cam_hole_y_bot, cam_hole_y_top])
            translate([cam_w/2 + dx*cam_hole_dx/2, hy, -eps])
                cylinder(d = 2.2, h = cam_t + 2*eps);
    }
    // Lens barrel on front (+Z)
    color([0.12, 0.12, 0.14])
    translate([-4.25, cam_lens_y - 4.25, 0]) cube([8.5, 8.5, 3.2]);
    color([0.08, 0.08, 0.10])
    translate([0, cam_lens_y, 3.2]) cylinder(d = 7.4, h = 2.2);
    // Rear 15-pin CSI connector
    color([0.85, 0.85, 0.80])
    translate([-cam_csi_w/2, 0.5, -cam_t - cam_csi_depth]) cube([cam_csi_w, cam_csi_h, cam_csi_depth]);
}

// SG90 dummy with output shaft axis on Z, mounting flange underside at z=0
module sg90_dummy() {
    color([0.12, 0.35, 0.85, 0.92]) {
        // Lower body below flange
        translate([-sg90_center_off - sg90_body_l/2, -sg90_body_w/2, -sg90_flange_z])
            cube([sg90_body_l, sg90_body_w, sg90_flange_z]);
        // Mounting flange
        translate([-sg90_center_off - sg90_flange_l/2, -sg90_body_w/2, 0])
            cube([sg90_flange_l, sg90_body_w, sg90_flange_t]);
        // Upper gear tower
        translate([-sg90_center_off - sg90_body_l/2, -sg90_body_w/2, sg90_flange_t])
            cube([sg90_body_l, sg90_body_w, sg90_body_h - sg90_flange_z - sg90_flange_t]);
        // Main shaft cylinder
        translate([0, 0, sg90_body_h - sg90_flange_z])
            cylinder(d = 11.8, h = 3.2);
    }
    // Spline
    color([0.92, 0.92, 0.92])
    translate([0, 0, sg90_body_h - sg90_flange_z + 3.2])
        cylinder(d = 4.9, h = 3.5);
}
