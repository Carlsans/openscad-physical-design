// UNDER-SHELF JAR RACK -- plate screws to a shelf's underside; a regular-
// mouth mason jar's SCREW BAND slides horizontally into C-channel rail
// pockets on the plate's underside and is retained vertically by inward
// lips; the jar (threaded into the band, lid disc sandwiched inside it)
// hangs through the open center gap below. Release: unscrew jar from lid,
// or slide the band back out.
//
// REVISION 2 (supervision-caught bug fixed): v1 tried to capture the bare
// LID DISC (Ø70mm) with rails sized around an ASSUMED 60mm jar neck. Real
// spec numbers (Ball/Bernardin, regular mouth): jar neck/thread OD is
// ~67mm -- nearly as wide as the 70mm disc itself, so v1's rails could
// only ever have overlapped the disc's rim by ~1.5mm (nowhere near enough
// to bear a hanging load), and its 63mm center gap was physically smaller
// than the real 67mm neck -- the jar could not have passed through at
// all. This is exactly why real under-shelf jar racks capture the BAND,
// not the disc: the metal screw band (OD ~76.5mm, skirt height ~9.5mm)
// oversails the glass thread by ~4.5mm per side, and THAT overhang is the
// real available bearing surface. Rails now size around the band.
//
// Interrogated: mount face = plate's Y=0 face (shelf underside), screw
// axis = [0,-1,0] (2x #8 wood screw, 4.2mm shaft, UP into shelf, ONE PAIR
// for the whole rack regardless of n_slots); opening = the jar's SCREW
// BAND (Ø76.5mm OD, 9.5mm skirt -- the largest RIGID feature the rails
// must admit; the glass jar neck it's threaded onto is narrower, ~67mm,
// and just hangs through the open center gap, so it is not the assembly-
// motion test body); load = up to 10N/jar (1kg), independent per slot
// (each lip only ever carries its own slot's jar -- the shared plate/
// screws see the combined total for n_slots); keepout = the shelf-contact
// plane itself, nothing may cross Y=0.
// GIVEN (not an assumption this time -- Ball/Bernardin regular-mouth
// spec): band OD 76.5mm, band skirt height 9.5mm, jar neck/thread OD
// 67mm (band skirt oversails the neck by ~4.75mm/side, matching the
// spec's stated ~4.5mm/side within rounding).
//
// PRINT vs MOUNTED orientation: mounted, the plate is horizontal and each
// lip is a horizontal shelf cantilevered off a vertical rail wall with
// open air below it -- printed in THAT orientation the lip is a flat-
// topped 90-degree overhang. Instead this model is authored with the
// LID'S SLIDE AXIS as print-Z: every X-Y cross-section is then identical
// along the whole rail run (a plain vertical extrusion of an L-shaped
// rail profile) -- zero overhang by construction, not by a support-
// generation trick. The mount face (Y=0) becomes a VERTICAL wall during
// printing instead of lying on the bed. The closed "stop" (which blocks
// the lid at its retained position) is placed at print-Z=0, the very
// first bed-touching layer, specifically so plugging the pocket there
// needs no bridge at all -- it rests directly on the bed, not floating
// over open channel like a mid-print bridge would. Mounting screw holes
// bore along Y, now a HORIZONTAL print axis -- teardrop profile used,
// apex verified +Z (see notes at bottom).
//
// Tested: see "// Tested:" block at end of file.

include <BOSL2/std.scad>
use <../../plugin/lib/physical.scad>

/* [Lid + band + jar -- given facts] */
lid_d           = 70;    // mason lid disc diameter (given, informational -- the BAND is what the rails actually capture)
band_d          = 76.5;  // screw band OD (given: Ball/Bernardin regular-mouth spec)
band_skirt_h    = 9.5;   // band skirt height (given) -- sets the pocket's vertical clearance
neck_d          = 67;    // jar neck/thread OD (given: Ball/Bernardin spec 66.5-67.5mm) -- sets the min center gap

/* [Slots] */
n_slots         = 2;    // parametric slot count
inter_slot_gap  = 4;    // clear gap between adjacent slots' outer rail walls

/* [Fit clearances] */
band_clear_r    = 0.5;  // radial clearance, band edge to rail inner wall face
channel_clear   = 1.5;  // extra vertical clearance beyond band_skirt_h inside the pocket
neck_clear      = 4;    // extra clearance beyond neck_d, sizing the center gap ( >= "sensible" margin over 67mm)

/* [Rail structure] */
wall_t          = 4;    // rail vertical wall thickness (bumped from 3->4mm after thin_section_check measured
                         // the as-drawn 3mm right at its 3mm pass/fail edge -- real margin now, not a tie)
lip_t           = 4;    // lip material thickness (the load-bearing cantilever's own thickness)
stop_t          = 4;    // stop-block length along Z -- also the base/bed layer, so it needs no bridge
entry_margin    = 20;   // extra channel run length beyond the band's own footprint, for easy hand insertion

/* [Mounting] */
plate_t         = 6;    // plate thickness = screw bore length
hole_d          = 5;    // clearance hole for #8 wood screw (4.2mm shaft + print clearance)
end_margin      = 14;   // plate extension beyond outermost slot, to host a screw hole
hole_inset      = 7;    // screw hole center inset from the plate's outer X edge

$fn = 48;
eps = 0.2;              // deliberate overlap so touching faces become real CSG volume overlap (CGAL touching-face lesson)

// --- derived ----------------------------------------------------------
rail_inner_x    = band_d/2 + band_clear_r;                  // 38.75 -- half-spacing to each rail's inner wall face
channel_h       = band_skirt_h + channel_clear;              // 11.0  -- clear pocket height, ceiling to lip-top
lip_len         = rail_inner_x - (neck_d+neck_clear)/2;      // 3.25  -- how far the lip reaches under the band skirt
slot_width_outer= 2*(rail_inner_x+wall_t);                  // 85.5  -- one slot's outer-wall-to-outer-wall width
slot_pitch      = slot_width_outer + inter_slot_gap;        // 89.5
slots_span      = (n_slots-1)*slot_pitch + slot_width_outer;// total X span occupied by all slots
plate_w         = slots_span + 2*end_margin;
z_channel       = band_d + entry_margin;                    // 96.5 -- open-channel run length
z_total         = stop_t + z_channel;                       // 100.5 -- total Z length of the printed part
hole_x          = plate_w/2 - hole_inset;
hole_z          = z_total/2;
center_gap      = 2*(rail_inner_x - lip_len);               // 71 -- clear passage for the jar neck

assert(lip_len > band_clear_r, "lip_len must exceed the slide clearance to actually catch the band skirt");
assert(center_gap >= neck_d + 3, "center gap must clear the real jar neck diameter with sensible margin");

// ---------------------------------------------------------------------------
// One rail (right-hand / +X side of a slot; mirrored for the left side).
// Constant cross-section for the FULL Z run -- a plain vertical extrusion,
// so this alone is zero-overhang regardless of where it sits in the print.
// ---------------------------------------------------------------------------
module rail_wall_lip(){
    // wall: ceiling down to lip-bottom, full Z length; overlaps the plate in Y by eps
    translate([rail_inner_x, plate_t-eps, 0])
        cuboid([wall_t, channel_h+lip_t+eps, z_total], anchor=LEFT+FRONT+BOTTOM);
    // lip: inward protrusion, lip's own Y-band only; overlaps the wall in X by eps
    translate([rail_inner_x-lip_len, plate_t+channel_h, 0])
        cuboid([lip_len+eps, lip_t, z_total], anchor=LEFT+FRONT+BOTTOM);
}

// Stop-block: plugs the pocket (ceiling to lip-top) for Z in [0,stop_t] only
// -- this is what physically blocks the band at its retained position. Placed
// at Z=0 (the bed layer) on purpose: filling this area needs no bridge
// because the bed itself is the support, not the (absent) layer below.
module rail_stop_fill(){
    translate([rail_inner_x-lip_len, plate_t-eps, 0])
        cuboid([lip_len+eps, channel_h+2*eps, stop_t], anchor=LEFT+FRONT+BOTTOM);
}

module slot(x0){
    translate([x0, 0, 0]){
        rail_wall_lip();
        rail_stop_fill();
        mirror([1,0,0]){
            rail_wall_lip();
            rail_stop_fill();
        }
    }
}

module rack_body(){
    translate([-plate_w/2, 0, 0])
        cuboid([plate_w, plate_t, z_total], anchor=LEFT+FRONT+BOTTOM);
    for (i=[0:n_slots-1])
        slot(-slots_span/2 + slot_width_outer/2 + i*slot_pitch);
}

difference(){
    rack_body();
    for (sx=[-1,1])
        translate([sx*hole_x, -1, hole_z])
            teardrop_hole(hole_d, plate_t+2, axis="y");
}

echo(str("rail_inner_x=", rail_inner_x, " channel_h=", channel_h, " lip_len=", lip_len, " center_gap=", center_gap));
echo(str("plate_w=", plate_w, " z_total=", z_total, " hole_x=", hole_x, " hole_z=", hole_z));
echo("mount face normal = [0,-1,0] (outward, toward shelf); screw hole axis = [0,-1,0] (interrogated, then checked)");
echo("keepout plane: point=[0,0,0], normal=[0,1,0] -- nothing may fall on the -Y side of the mount face");

// ============================================================================
// Tested (n_slots=2 defaults, REVISION 2 -- band capture, real numbers):
// verify.sh: watertight=True bodies=1 volume=152075.8mm3, bounds
//   [-101.5,0,0]..[101.5,21.0,100.5] -- 0 support lines at paranoid
//   threshold, PASS. The taller band pocket (channel_h 5.5->11mm) did NOT
//   break the zero-overhang construction -- still a plain vertical
//   extrusion along the slide axis, confirmed by re-slicing, not assumed.
// keepout_plane_check(pt=[0,0,0], normal=[0,1,0]): worst_violation=0.000mm,
//   PASS.
// drop_fit_check: BAND modeled as a 76.5x9.5x76.5mm box (X=band_d,
//   Y=band_skirt_h, Z=depth -- conservative box stand-in for the round
//   band, same reasoning as before), axis=[0,0,-1], start_position=
//   [-44.75, 12.25, 150.5] (slot0's true echoed center, gravity-resting Y),
//   search_bound_mm=140, required_reach_mm=105: reached 108.260mm, approach
//   clear across all 60 samples. PASS. resting_center z=42.24, matching the
//   hand-derived stop_t+band_d/2=4+38.25=42.25 almost exactly.
// thin_section_check (lip-to-plate-bulk, z=50, region boxes recomputed for
//   the new lip coordinates): 3.5mm >= 3.0mm required. PASS.
// strength_check, rail lip (cantilever, width=28mm recomputed bearing arc
//   for the band radius, thickness=4mm, span=lip_len=3.25mm, 10N/jar):
//   0.44 MPa vs 16.25 MPa allowable, 74.7x safety factor. PASS. 2-jar
//   safety story unchanged in principle (each lip only ever carries its
//   OWN slot's jar); shared plate checked separately: strength_check,
//   plate span between the 2 screws (simply_supported, width=z_total=
//   100.5mm, thickness=plate_t=6mm, span=2*hole_x=189mm, 20N for both jars
//   at once): 1.57 MPa vs 16.25 MPa allowable, 20.7x safety factor. PASS.
// mount_orientation_check(normal=[0,-1,0], hole_axis=[0,-1,0]): 0.0 deg
//   off. PASS.
// render_views.sh (iso/top/front/side): same layout as rev.1, scaled up --
//   top confirms 4 rail nubs sit on the plate's far Y edge with correct
//   spacing and no overlap; front shows both teardrop holes clear of all
//   rail material; side confirms a thin (21mm) slab.
//
// REVISION HISTORY / supervision-caught issues, both fixed this pass:
// (1) v1 captured the bare 70mm lid disc around an ASSUMED 60mm jar neck --
//   wrong: real regular-mouth neck OD is ~67mm (near-equal to the disc),
//   so v1's lips could only have overlapped the disc rim by ~1.5mm (not
//   enough to bear a hanging load) and its 63mm center gap was physically
//   smaller than the real 67mm neck -- the jar could not have passed.
//   Fixed by capturing the screw BAND (Ø76.5mm, 9.5mm skirt, given spec)
//   instead, whose skirt genuinely oversails the neck by ~3.25mm/side of
//   real lip bearing (matches the ~3mm/side estimate from the redesign
//   brief).
// (2) An external re-run of drop_fit_check on the v1(post-thin-section-fix)
//   STL, start_position=[40.5,8.0,144], reported jammed at 15.25mm --
//   reproduced exactly. Root cause identified by boolean-intersecting the
//   test box with the mesh: intersection bounds [[5.5,6.0,93.75],
//   [75.5,10.0,94.0]], a 0.5mm sliver at the neighboring rail's inner face
//   (x=6.0) right at the print's top (mouth, z~94) -- x=40.5 was the
//   correct slot1 center for the PRE-fix (wall_t=3mm) geometry, but the
//   fix had already shifted true slot centers to +-41.5mm; the stale 1mm
//   offset clipped the neighboring rail. My own original call
//   (start_position=[-41.5,9.5,144], matching the post-fix echoed value)
//   reproduced 105.018mm PASS on the identical STL -- the original claim
//   was real, not a false positive; the external re-run used a stale
//   coordinate. Lesson: any hand-copied coordinate (test script, region
//   box) must be re-derived from the model's OWN echoed values after a
//   parameter change shifts derived geometry, not carried over by memory.
//
// NOT tested: an actual printed part, a real mason jar/band, or a real
// jar's hanging weight over time (this project's tools stop at
// slicing/analysis).
// ============================================================================
