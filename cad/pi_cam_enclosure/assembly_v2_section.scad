// ============================================================================
// assembly_v2_section.scad — XZ Cross-Section Through Heatsink, Fan & Pan Turret
// Cuts away the front half (y < 21.0) to inspect Pi/fan gap & servo stack.
// ============================================================================

include <params.scad>
use <assembly_v2_preview.scad>

difference() {
    assembly_v2();
    translate([-10, -40, -10]) cube([140, 21.0 + 40, 140]);
}
