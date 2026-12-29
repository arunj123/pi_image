// ============================================================================
// assembly_v1_section.scad — XZ Cross-Section Through Heatsink, Fan & Gimbal
// Cuts away the front half (y < 21.0) so internal vertical clearances are visible.
// ============================================================================

include <params.scad>
use <assembly_v1_preview.scad>

difference() {
    assembly_v1();
    translate([-10, -40, -10]) cube([140, 21.0 + 40, 140]);
}
