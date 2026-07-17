// BROOM/TOOL WALL HOLDER -- open funnel collar on a wall plate with ear
// tabs; handle pushes in horizontally, broom hangs by its head on the
// collar's top face. Validation build for the reformed design loop.
//
// Interrogated (before geometry): wall-contact = plate back edge (y=y_wall),
// screw axis [0,-1,0]; largest rigid pass-through = 30mm end cap -> mouth_w
// 34; loads 15N hang + 20N racking shove, cantilever from wall.
//
// Tested: see verify.sh report + MCP checks in session notes / experiments.jsonl.

include <BOSL2/std.scad>
use <../../plugin/lib/physical.scad>

/* [Handle + funnel] */
handle_d  = 25;   // broom handle diameter (measure yours; 22-25 typical)
mouth_w   = 34;   // funnel mouth opening -- must admit the widest rigid feature (30mm hanging end cap + margin), NOT just the handle
funnel_h  = 18;   // cradle center to mouth
wall_t    = 4;    // funnel wall thickness
collar_h  = 20;   // extrude height = vertical bearing surface for the broom head

/* [Wall plate] */
plate_w   = 80;   // full plate width incl. ear tabs
plate_t   = 8;    // plate thickness (screw bore length)
hole_d    = 4.5;
hole_x    = 30;   // hole centers at +-hole_x (in the ear tabs, clear of the funnel)

$fn = 48;

channel_r = handle_d/2 + 0.5;              // matches funnel_channel_2d's clearance default
y_plate_front = -(channel_r + wall_t) + 0.5;  // 0.5 genuine overlap into funnel solid (CGAL touching-face lesson)
y_wall = y_plate_front - plate_t;          // wall-contact line; nothing may extend below this

module holder_2d(){
    // round2d(ir=) fillets the plate/funnel junctions in one call
    round2d(ir=3)
        union(){
            funnel_channel_2d(handle_d, mouth_w, funnel_h, wall_t=wall_t);
            translate([-plate_w/2, y_wall]) square([plate_w, plate_t]);
        }
}

difference(){
    linear_extrude(height=collar_h) holder_2d();
    for (x = [-hole_x, hole_x])
        translate([x, y_wall - 1, collar_h/2])
            teardrop_hole(hole_d, plate_t + 2, axis="y");
}

echo(str("handle_d=", handle_d, " mouth_w=", mouth_w, " projection=", funnel_h - y_wall, "mm from wall"));
echo("wall-contact face normal = [0,-1,0]; mounting hole axis = [0,-1,0] (interrogated, then checked)");
