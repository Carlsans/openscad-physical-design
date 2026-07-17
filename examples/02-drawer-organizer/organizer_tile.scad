// ============================================================================
// DRAWER ORGANIZER TILE -- same dovetail connector, generalized from an open
// lattice to a solid-walled tray
// ============================================================================
// A modular drawer organizer: solid-walled divider compartments (not an
// open lattice) that snap together edge-to-edge with no glue, using this
// plugin's reference tile/dovetail connector unchanged in principle --
// this example specifically tests whether that connector generalizes
// beyond an open crosshatch to a genuinely different cross-section (a
// floor + standing walls, not just crossing bars).
//
// CONSTRUCTION: the exact same 2D lattice-plus-connector pattern as the
// reference design (`tile_2d`, unchanged) is used for the WALLS, extruded
// from `floor_t` up to `floor_t+wall_h` -- but this tile also has a SOLID
// FLOOR underneath (a plain rectangle spanning the tile's own footprint
// exactly, extruded from 0 to `floor_t`) so small parts don't fall
// through. The connector's Z-invariant tenon/slot geometry lives entirely
// within the wall's height range, well above the floor -- assembling two
// tiles is still a straight Z-drop, and each tile's floor independently
// rests on the same drawer bottom as its neighbor's, with no new
// collision introduced by adding the floor.
//
// PRINTABILITY: floor sits flat on the bed; walls stand up from wherever
// the floor already has material (directly above it, not overhanging
// anything) -- zero overhang, same reasoning as the reference tile, just
// with an added solid floor underneath instead of open space.
//
// Actually tested (not just assumed): see this example's README.md for the
// full story -- short version: a real Z-invariance bug (fixed, see
// tile() below), a real false-positive in assembly_motion_check itself
// (fixed in the tool, with a regression test), 0.15mm uniform tolerance
// confirmed, 1 watertight body, and a real (small, honestly unresolved)
// 7-line support residual on slicing -- 102.99g filament, ~8h55m.
// ============================================================================

/* [Grid] */
pitch     = 50;   // cell size (mm) -- sized for utensils/small parts, smaller than the garden trellis's 35mm plant-climbing pitch
line_w    = 4;    // divider wall thickness in the connector zone (mm)
wall_h    = 25;   // compartment wall height above the floor (mm)
floor_t   = 2;    // solid floor thickness (mm)

/* [This tile's size] */
cells_x = 3;
cells_y = 2;

/* [Connector] */
tolerance  = 0.15;
tab_len    = 4.5;
tab_w_base = 1.6;
tab_w_tip  = 3.0;

/* [Verification] */
test_mode = false;

$fn = 24;

echo(str("male tenon tip w=", tab_w_tip, "mm, female slot tip w=", tab_w_tip + 2*tolerance,
         "mm, remaining bar material each side=", (line_w - (tab_w_tip + 2*tolerance))/2,
         "mm (keep comfortably > 0.4mm)"));
assert(tab_w_tip < line_w, "tab_w_tip must be smaller than line_w, or the slot breaks out of the boundary bar");
assert(tab_w_tip > tab_w_base, "tab_w_tip must be larger than tab_w_base, or this isn't a dovetail");

// ---------------------------------------------------------------------------
// Same lattice + connector pattern as the reference tile (unchanged)
// ---------------------------------------------------------------------------
module grid_2d(cx, cy){
    union(){
        for(j=[0:cy]){
            if (j==0)
                square([cx*pitch, line_w]);
            else if (j==cy)
                translate([0, cy*pitch - line_w]) square([cx*pitch, line_w]);
            else
                translate([0, j*pitch - line_w/2]) square([cx*pitch, line_w]);
        }
        for(i=[0:cx]){
            if (i==0)
                square([line_w, cy*pitch]);
            else if (i==cx)
                translate([cx*pitch - line_w, 0]) square([line_w, cy*pitch]);
            else
                translate([i*pitch - line_w/2, 0]) square([line_w, cy*pitch]);
        }
    }
}

module tab_2d(){
    polygon([
        [0, -tab_w_base/2],
        [0,  tab_w_base/2],
        [tab_len,  tab_w_tip/2],
        [tab_len, -tab_w_tip/2],
    ]);
}

module tab_slot_2d(){
    offset(r=tolerance) tab_2d();
}

// Lattice + male tenons ONLY (no slot cutout here) -- the female slots are
// applied separately, through the FULL tile height (floor included), see
// tile() below and the revision note there for why.
module tile_solid_2d(cx, cy){
    union(){
        grid_2d(cx, cy);
        for(j=[1:cy]) translate([cx*pitch, j*pitch]) tab_2d();
        for(i=[1:cx]) translate([i*pitch, cy*pitch]) rotate(90) tab_2d();
    }
}

module female_slots_2d(cx, cy){
    for(j=[0:cy]) translate([0, j*pitch]) tab_slot_2d();
    for(i=[0:cx]) translate([i*pitch, 0]) rotate(90) tab_slot_2d();
}

// ---------------------------------------------------------------------------
// Solid floor (own footprint exactly, no overshoot possible since it isn't
// centered on a grid line) + walls above it
// ---------------------------------------------------------------------------
module floor_2d(cx, cy){
    square([cx*pitch, cy*pitch]);
}

module tile_solid(cx, cy){
    union(){
        linear_extrude(height=floor_t) floor_2d(cx, cy);
        translate([0, 0, floor_t]) linear_extrude(height=wall_h) tile_solid_2d(cx, cy);
    }
}

// ---------------------------------------------------------------------------
// A REAL BUG FOUND HERE, caught by assembly_motion_check on the WHOLE tile
// (not just the isolated tenon/slot pair, which is all the reference
// design ever needed to check): the first version cut the female slot only
// through the WALL's own height range (floor_t to floor_t+wall_h), same as
// the reference tile -- but that tile had no floor at all, so its
// connector was already Z-invariant across its ENTIRE height by
// construction. Here, adding a floor UNDER the wall's connector zone broke
// that invariant: a neighboring tile's protruding tenon (in the wall's
// z-range) has nothing blocking it there, but the INCOMING tile's own
// FLOOR (solid, full footprint, still down at z=0..floor_t) has to
// descend PAST that tenon's height during the Z-drop -- and with no
// clearance cut into the floor at the tenon's footprint, they collided
// partway through the descent (confirmed via assembly_motion_check on the
// real exported mesh: a genuine collision at offset -26.4mm, not a false
// positive from touching surfaces).
//
// THE FIX: cut the female slot cavity through the tile's FULL height
// (0 to floor_t+wall_h), not just the wall's sub-range -- restoring the
// same "Z-invariant across the entire extrusion height" property the
// reference design relies on, this time explicitly, since adding a floor
// silently broke the assumption that the whole tile shared one uniform
// height.
module tile(cx, cy){
    difference(){
        tile_solid(cx, cy);
        translate([0, 0, -0.5])
            linear_extrude(height = floor_t + wall_h + 1)
                female_slots_2d(cx, cy);
    }
}

if (test_mode){
    tile(3,2);
    translate([3*pitch, 0, 0]) tile(2,2);
} else {
    tile(cells_x, cells_y);
}
