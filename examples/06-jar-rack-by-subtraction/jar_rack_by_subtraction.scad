// JAR RACK BY SUBTRACTION -- same function as examples/05 (a shelf-mounted
// rack whose C-channel captures a regular-mouth mason jar's metal SCREW
// BAND, jar hanging through an open gap below) but generated the OTHER
// way: instead of hand-drawing a wall+lip cross-section, this model is a
// solid slab MINUS the real jar counterpart (plugin/lib/counterparts.scad's
// mason_jar_regular_2d, offset by a uniform clearance) SWEPT along the
// horizontal slide-insertion axis. The functional lip EMERGES from that
// subtraction because band OD (76.5mm) > neck OD (67mm) -- it is not drawn
// as a separate feature anywhere in this file.
//
// Interrogated: mount face = plate's outer Y face (Y = rail_y_span+plate_t,
// contacts the shelf underside), screw axis = +Y (into the shelf); opening
// = the jar's SCREW BAND (the largest rigid feature the channel must
// admit -- same reasoning as examples/05); load = up to 10N/jar (1kg);
// keepout = the shelf-contact plane, nothing may cross it.
//
// SWEEP METHOD (documented per the brief -- and revised once by a real
// geometry bug found in Study, see below): mason_jar_regular_2d() is the
// jar's 2D MERIDIAN profile (radius vs height, in the counterpart's own
// frame). offset(r=clearance) on that profile gives a uniform 0.5mm
// clearance shell in BOTH radial and axial directions at once (an offset
// on the meridian curve of an axisymmetric solid is a true perpendicular
// 3D offset, not an approximation) -- the same offset()-tolerance trick
// already used elsewhere in this project (examples/14's dovetail
// connector), applied here to an axisymmetric part instead of a flat 2D
// one.
//
// FIRST ATTEMPT (wrong, caught by Study before any check ran): hull() of
// the jar solid translated to its two travel endpoints. hull(K, K+d) only
// equals the true linear sweep (Minkowski sum of K with a segment) when K
// is CONVEX -- and this jar is deliberately NOT convex: the whole point of
// the undercut is a concave step where the meridian profile's radius jumps
// neck_r -> band_r at a single height. hull() across that concavity
// filled it in across the ENTIRE travel distance, not just locally -- the
// montage's front view showed a single huge bowl-shaped cavity consuming
// most of the block instead of a channel, confirming the bug before any
// numeric check was even run.
//
// FIXED, exact construction (no hull, no minkowski, no discretization):
// at any FIXED jar-height Y, the true swept cross-section (in the X-Z
// plane) is a stadium -- two circular end caps (radius r(Y), at Z=z0 and
// Z=z1) joined by a FLAT-SIDED straight section of width 2*r(Y). The end
// caps are just two ordinary jar_cutter() solids (rotate_extrude, exact).
// The straight section needs no curvature at all -- it's built directly
// by linear_extrude()-ing the SAME clipped 2D profile (X=radius, Y=jar
// height) along Z, then mirroring across X=0 for the other side. Union of
// the two end caps and the connecting slab is the exact swept solid.
// The reorientation is unchanged: jar_cutter() has the jar's own vertical
// axis along code-Y (perpendicular to the code-Z slide axis).
//
// PRINT ORIENTATION: chosen so this sweep property does the printability
// work for free, exactly like examples/05's core trick. Within the
// straight/rectangular part of the swept stadium (code-Z between the two
// hull endpoints, away from their end caps), the code-X/code-Y cross-
// section is EXACTLY constant regardless of code-Z -- a plain vertical
// extrusion when code-Z is the print axis. The slide axis is authored AS
// code-Z from the start (not rotated in after the fact) for exactly this
// reason. The "stop" that blocks the jar from sliding all the way through
// emerges the same way examples/05's did -- but here it too EMERGES from
// subtraction rather than being a separate hand-added fill module: the
// swept cutter's near hull endpoint is positioned so its own end-cap radius
// stops short of code-Z=0 by exactly stop_t, leaving genuinely unswept
// solid material there, at the print's very first (bed) layer -- no bridge.
// Mounting screw holes bore along code-Y, a HORIZONTAL print axis exactly
// like examples/05's -- teardrop_hole(axis="y") used for the same reason
// (a plain round horizontal hole is a real overhang, 75-76 support lines
// measured elsewhere in this project).
//
// Tested: see "// Tested:" block at end of file.

use <../../plugin/lib/counterparts.scad>
use <../../plugin/lib/physical.scad>

/* [Jar -- given facts, ONE source of truth: plugin/lib/counterparts.scad] */
band_d      = 76.5;  // metal band OD (given spec, matches counterparts.scad)
band_h      = 9.5;   // band skirt height (given spec, matches counterparts.scad)
neck_d      = 67;    // jar neck/thread OD (given spec, matches counterparts.scad)
shoulder_h  = 20;     // MUST match counterparts.scad's internal constant (not a
neck_h      = 15;     // given spec number, but this file needs to know it to
                       // locate where the neck/band boundary lands along the sweep)

/* [Fit clearance] */
clearance   = 0.5;   // uniform offset applied to the jar's 2D meridian profile
                       // (see header) -- both radial AND axial, by construction

/* [Rack structure] */
wall_t      = 4;     // wall material beyond the widest swept radius (band)
stop_t      = 4;     // solid, UNSWEPT material at the closed end of the slide
                       // (the stop) -- emerges from cutter placement, not hand-drawn
travel      = 80;    // sweep distance: resting position -> fully-open mouth position.
                       // NOT a free choice -- see the "Tested" block at the end of
                       // this file: a first attempt at 30mm FAILED drop_fit_check
                       // (jammed almost immediately). The swept channel's near END
                       // CAP is a genuine round taper (see header), not a flat
                       // opening -- a rigid 76.5mm-deep band-sized test body only
                       // has full (>=38.25mm) radial clearance within about 6.2mm
                       // of the cap's own center (z0) PLUS however much of the
                       // straight section it needs. The real minimum travel for the
                       // band to reach a valid resting position at all is ~70.3mm
                       // (derived from the cap's own circle equation, confirmed by
                       // re-running drop_fit_check); 80mm gives real margin.
plate_t     = 6;     // mounting-plate thickness (matches examples/05's plate_t)
hole_d      = 5;      // clearance hole for #8 wood screw (matches examples/05)
hole_inset  = 10;     // screw hole inset from each end of the slide run

$fn = 48;
eps = 0.2;   // deliberate overlap so touching faces become real CSG volume
             // overlap (the CGAL touching-face lesson, same as examples/05/14)

// --- derived ------------------------------------------------------------
body_stub           = 0.1;  // minimal stub so counterparts.scad's body_cyl_h > 0
cutter_body_h        = shoulder_h + neck_h + band_h + body_stub;  // 44.6
neck_bottom_local_z  = shoulder_h + body_stub;                     // 20.1 --
    // shift applied so the neck's bottom (the undercut step) lands at
    // local Z=0, i.e. code-Y=0 after reorientation below

band_r_clear = band_d/2 + clearance;   // 38.75
neck_r_clear = neck_d/2 + clearance;   // 34.0 -- NOT hand-set: this is simply
    // the real neck radius plus the same uniform clearance as everything else
lip_reach    = band_r_clear - neck_r_clear;  // 4.75mm -- see README: this is
    // the FULL real band-oversail-neck distance (76.5-67)/2, un-shrunk,
    // because clearance was applied uniformly and cancels in the difference

rail_y_span  = neck_h + band_h;        // 24.5 -- code-Y extent of the channel
                                         // (neck region 0..15, band region 15..24.5)

z0 = stop_t + band_r_clear;   // 42.75 -- resting-position sweep-endpoint (code-Z)
z1 = z0 + travel;             // 72.75 -- mouth-position sweep-endpoint (code-Z)
block_len = z1;               // 72.75 -- total code-Z run (rail AND plate)

block_x = 2*(band_r_clear + wall_t);  // 85.5

hole_z_positions = [hole_inset, block_len - hole_inset];

assert(lip_reach > clearance, "lip_reach must exceed the slide clearance to actually catch the band");

// ---------------------------------------------------------------------------
// The jar cutter, reoriented so its own vertical axis lies along code-Y
// (perpendicular to the code-Z slide axis) instead of code-Z.
// ---------------------------------------------------------------------------
// offset(r=clearance) on a profile that touches the revolve axis (X=0)
// rounds that corner outward on BOTH sides, pushing a sliver to X<0 --
// meaningless for a radius, and rotate_extrude() rejects it outright.
// Clip back to the X>=0 half-plane after offsetting (the clip removes
// only that impossible sliver; it does not touch the real clearance shell
// anywhere the profile is away from the axis). Shared by both the end-cap
// solids of revolution and the flat-sided connecting slab below, so the
// clearance shell is identical everywhere -- one source of truth.
module cutter_profile_2d(){
    intersection(){
        offset(r=clearance) mason_jar_regular_2d(cutter_body_h);
        translate([0, -2000]) square([2000, 4000]);
    }
}

module jar_cutter(){
    rotate([-90, 0, 0])
    translate([0, 0, -neck_bottom_local_z])
        rotate_extrude(angle=360, convexity=6)
            cutter_profile_2d();
}

// Flat-sided straight section of the stadium: linear_extrude (no curvature
// introduced) of the SAME 2D profile along code-Z, mirrored across X=0 for
// the far side. At any fixed code-Y, this is exactly [-r(Y), r(Y)] in X --
// the correct flat stadium side wall, not hull()'s wrongly-rounded fill.
module connecting_slab(){
    translate([0, -neck_bottom_local_z, z0])
        union(){
            linear_extrude(height=(z1 - z0)) cutter_profile_2d();
            mirror([1, 0, 0])
                linear_extrude(height=(z1 - z0)) cutter_profile_2d();
        }
}

module swept_cutter(){
    union(){
        translate([0, 0, z0]) jar_cutter();
        translate([0, 0, z1]) jar_cutter();
        connecting_slab();
    }
}

module rail_block(){
    translate([-block_x/2, 0, 0])
        cube([block_x, rail_y_span, block_len]);
}

module plate_block(){
    translate([-block_x/2, rail_y_span - eps, 0])
        cube([block_x, plate_t + eps, block_len]);
}

module rack(){
    difference(){
        union(){
            rail_block();
            plate_block();
        }
        swept_cutter();
        for (hz = hole_z_positions)
            translate([0, rail_y_span - eps, hz])
                teardrop_hole(hole_d, plate_t + 2*eps + 1, axis="y");
    }
}

rack();

echo(str("cutter_body_h=", cutter_body_h, " neck_bottom_local_z=", neck_bottom_local_z));
echo(str("band_r_clear=", band_r_clear, " neck_r_clear=", neck_r_clear, " lip_reach=", lip_reach));
echo(str("rail_y_span=", rail_y_span, " block_x=", block_x, " block_len=", block_len));
echo(str("z0(resting)=", z0, " z1(mouth)=", z1, " stop_t=", stop_t));
echo(str("hole_z_positions=", hole_z_positions, " plate Y range=[", rail_y_span, ",", rail_y_span+plate_t, "]"));
echo("mount face outward normal = [0,1,0] (toward shelf); screw hole axis = [0,1,0] (parallel, as mount_orientation_check wants)");
echo(str("keepout plane: point=[0,", rail_y_span+plate_t, ",0], normal=[0,-1,0] (points to the ALLOWED side, per check_keepout_plane's own convention) -- nothing may cross the shelf-contact plane"));

// ============================================================================
// Tested (see README.md for the full writeup and the comparison against
// examples/05's hand-drawn lip):
// verify.sh: watertight=True bodies=1 volume=124971.0mm3, bounds
//   [-42.8,0.0,0.0]..[42.8,30.5,122.8] -- 0 support lines at paranoid
//   threshold, 66.54cm3 filament, ~6h25m. PASS.
// drop_fit_check (76.5x9.5x76.5mm band-sized box, axis=[0,0,-1],
//   start_position=[0,19.75,200], search_bound_mm=210,
//   required_reach_mm=120): reached 125.419mm, approach clear across all
//   60 samples, resting_center=[0,19.75,74.58]. PASS.
//   FIRST ATTEMPT (travel=30) FAILED this check: jammed at 75.4mm of a
//   150mm approach, nowhere near the intended resting spot -- root cause
//   was the swept channel's round end caps (see header), which only give
//   a rigid 76.5mm-long test body full clearance within ~6.2mm of a cap's
//   own center, so the minimum viable travel is ~70.3mm, not 30mm. Fixed
//   by raising travel to 80mm (real margin, not exactly at the edge).
// thin_section_check (lip root, region_a=[38,-5,44,20], region_b=
//   [30,-5,36,20], z=90mm, min_wall_mm=3.0): measured 4.00mm. PASS.
// keepout_plane_check (plane_point=[0,30.5,0], plane_normal=[0,-1,0]):
//   worst_violation=0.000mm. PASS.
// montage_views.sh: confirmed the hull()-bug's huge single bowl cavity
//   before any numeric check ran (front view); after the exact-sweep fix,
//   the top view (looking down the slide axis) shows a clean, constant
//   channel cross-section with the lip and both screw holes visible.
//
// NOT tested: an actual printed part, a real mason jar/band, or real
// hanging load over time -- same honest scope as examples/05.
// ============================================================================
