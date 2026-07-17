// ============================================================================
// GARDEN TRELLIS TILE -- outdoor-scale modular grid, reusing a real, tested
// dovetail connector pattern rather than re-deriving one from scratch
// ============================================================================
// A crosshatch trellis (bars in X and Y, open square cells) split into
// independently-printable tiles that snap together edge-to-edge with no
// glue -- the same tile/dovetail/pitch-modularity/Z-drop-assembly pattern
// as this plugin's own reference design (a separate personal project's
// modular grid tiles), scaled up for outdoor use: wider pitch (more
// climbing room for plants), thicker bars (wind load + long-term UV/weather
// margin), and explicitly NOT plain PLA (see the material note below).
//
// THE CONNECTOR (unchanged in principle from the tested original): each
// tile's right/top edges carry male trapezoid tenons (narrow at the seam,
// wide at the tip -- a genuine undercut), and left/bottom edges carry
// matching female slots (the same tenon outline expanded by `tolerance`
// via `offset(r=tolerance)`, guaranteeing a uniform gap everywhere). Both
// are extruded straight through the tile's full height with NO taper in
// Z, so a new tile assembles by lowering it straight down onto its
// already-placed neighbors' protruding tenons -- zero flex needed, and the
// wide tip is caught behind the narrower throat of the slot once seated,
// genuine mechanical retention against being pulled apart sideways.
// Boundary bars extend only inward from each tile's true edge (never past
// it) at FULL `line_w` thickness, so a mated seam is doubly reinforced
// rather than thinned at the exact point that takes the most handling
// stress. Two corner tenons are deliberately skipped (see `tile_2d`) --
// at full size they'd land on the exact same point as a perpendicular
// slot and sever each other; every other tile position keeps its full
// connector set.
//
// MATERIAL NOTE: plain PLA degrades and embrittles under sustained UV/
// weather exposure -- this file is sized and intended for PETG or ASA,
// both meaningfully more UV- and weather-resistant for an outdoor part
// left in the sun for months. This is general, well-established filament
// knowledge, not something this specific file tests.
//
// PRINTABILITY: every tile is a single 2D silhouette (lattice + tenons -
// slots) extruded straight up, lying flat on the bed -- zero overhang
// anywhere, the same reasoning as every flat part in this collection.
//
// Actually tested (not just assumed): see this example's README.md for
// the real mesh/slice-test results.
// ============================================================================

/* [Grid] */
pitch     = 35;   // distance between grid lines, center to center (mm) -- wider than the original 20mm for plant-climbing room
line_w    = 6;    // bar thickness (mm) -- thicker than the original 4.5mm for wind load and outdoor durability margin
height    = 6;    // extrusion height of the whole tile (mm)

/* [This tile's size] */
cells_x = 4;
cells_y = 4;

/* [Connector] */
tolerance  = 0.15;
tab_len    = 6.0;
tab_w_base = 2.2;
tab_w_tip  = 4.2;

/* [Verification] */
test_mode = false;

$fn = 24;

echo(str("male tenon tip w=", tab_w_tip, "mm, female slot tip w=", tab_w_tip + 2*tolerance,
         "mm, remaining bar material each side=", (line_w - (tab_w_tip + 2*tolerance))/2,
         "mm (keep comfortably > 0.4mm)"));
assert(tab_w_tip < line_w, "tab_w_tip must be smaller than line_w, or the slot breaks out of the boundary bar");
assert(tab_w_tip > tab_w_base, "tab_w_tip must be larger than tab_w_base, or this isn't a dovetail");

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

module tile_2d(cx, cy){
    difference(){
        union(){
            grid_2d(cx, cy);
            for(j=[1:cy]) translate([cx*pitch, j*pitch]) tab_2d();
            for(i=[1:cx]) translate([i*pitch, cy*pitch]) rotate(90) tab_2d();
        }
        for(j=[0:cy]) translate([0, j*pitch]) tab_slot_2d();
        for(i=[0:cx]) translate([i*pitch, 0]) rotate(90) tab_slot_2d();
    }
}

module tile(cx, cy){
    linear_extrude(height=height) tile_2d(cx, cy);
}

if (test_mode){
    tile(4,4);
    translate([4*pitch, 0, 0]) tile(3,4);
    translate([0, 4*pitch, 0]) tile(4,3);
} else {
    tile(cells_x, cells_y);
}
