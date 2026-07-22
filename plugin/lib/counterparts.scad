// ============================================================================
// counterparts.scad -- REAL-WORLD OBJECTS as parametric solids.
// ============================================================================
// Insight: model the real counterpart object ONCE, then reuse the same
// module both as a SUBTRACTION TOOL (design = block minus counterpart swept
// along its insertion path) and as the TEST BODY for fit checks
// (drop_fit_check / assembly_motion_check). One source of truth for the
// real object's dimensions -- a design and its own fit test can never
// silently disagree about how big the real thing is.
//
// Every module here is a POSITIVE solid. Axis convention: where the real
// object has a natural axis (a jar, a screw, a handle), that axis is Z,
// pointing the way the real object's own "up" points (jar mouth up, screw
// head up, handle cap up) -- gravity/gravity-adjacent, not print orientation.
// Callers rotate/translate as their own design's geometry requires.
//
// Usage: use <counterparts.scad>  (modules/functions only; no top-level geometry)
// ============================================================================

// ---------------------------------------------------------------------------
// mason_jar_regular(body_h) -- regular-mouth mason jar (Ball/Bernardin
// pint-size spec), band included, WITH the band's real skirt undercut.
//
// Given spec numbers (fixed, not caller-adjustable -- these are the facts
// that make the whole counterpart honest):
//   glass body OD   : 86mm    (Ball/Bernardin regular-mouth pint, max body dia)
//   neck/thread OD  : 67mm    (Ball/Bernardin spec range 66.5-67.5mm; matches
//                      examples/05-under-shelf-jar-rack's given neck_d)
//   metal band OD   : 76.5mm  (screw band outer diameter; matches examples/05)
//   band skirt height: 9.5mm  (matches examples/05's given band_skirt_h)
// The skirt undercut is NOT a separate feature bolted on -- it falls
// straight out of band_d (76.5) > neck_d (67): directly below the band,
// the solid steps IN to the narrower neck. That step is the ONLY reason a
// jar can be hung from its band at all, and it is modeled honestly as a
// plain stepped profile (brief explicitly allows this simplification)
// rather than a curled/rolled realistic skirt edge.
//
// Proportions below (shoulder_h=20, neck_h=15) are NOT given spec numbers
// -- they are reasonable, undocumented-elsewhere proportions chosen so the
// full jar looks and measures like a real pint jar. Unlike the four
// diameters/heights above, callers may reasonably need a SHORTER overall
// jar (e.g. a design that only needs the band/neck junction, not the full
// body) -- that's what body_h is for: it only trims the LOWER straight
// body segment, never the shoulder/neck/band geometry above it, so the
// undercut-defining numbers are never at risk of being changed by a caller.
//
// body_h: total jar height, base to top of band. Default ~120mm (regular-
// mouth pint jar, approx.). Minimum ~44.5mm (shoulder_h + neck_h + band_h);
// asserts otherwise. Passing a SHORT body_h (e.g. 44.6mm, the practical
// minimum) is a legitimate way to get just "shoulder start / neck / band"
// with almost no straight body below it -- used by
// examples/06-jar-rack-by-subtraction to build a local swept cutter that
// only needs the top of the jar, not the full ~120mm length.
//
// mason_jar_regular_2d(body_h) exposes the same shape as its 2D meridian
// profile (a polygon in the (r,z) half-plane, r=X, z=Y) BEFORE
// rotate_extrude -- feed it through OpenSCAD's offset() for a uniform
// clearance shell (offset(r=clearance) mason_jar_regular_2d(...);) rather
// than hand-deriving a separately-sized cutter. This is the same
// offset()-tolerance trick already used elsewhere in this project (see
// examples/14's dovetail connector), applied here to an axisymmetric part.
// ---------------------------------------------------------------------------
function mason_jar_profile_pts(body_h=undef) =
    let(
        bh          = is_undef(body_h) ? 120 : body_h,
        body_d      = 86,     // given: glass body OD
        neck_d      = 67,     // given: neck/thread OD
        band_d      = 76.5,   // given: metal band OD
        band_h      = 9.5,    // given: band skirt height
        shoulder_h  = 20,     // proportion (not given spec), caller-invisible
        neck_h      = 15,     // proportion (not given spec), caller-invisible
        body_cyl_h  = bh - band_h - neck_h - shoulder_h
    )
    assert(body_cyl_h > 0,
        "mason_jar_regular: body_h too small -- must exceed shoulder_h+neck_h+band_h (~44.5mm)")
    [
        [0, 0],
        [body_d/2, 0],
        [body_d/2, body_cyl_h],                                   // top of straight body
        [neck_d/2, body_cyl_h + shoulder_h],                      // shoulder taper -> neck OD
        [neck_d/2, body_cyl_h + shoulder_h + neck_h],             // top of straight neck --
                                                                   // THE UNDERCUT STEP: radius
                                                                   // jumps neck_d/2 -> band_d/2
                                                                   // at this single Z height
        [band_d/2, body_cyl_h + shoulder_h + neck_h],
        [band_d/2, bh],                                           // top of band
        [0, bh],
    ];

module mason_jar_regular_2d(body_h=undef){
    polygon(mason_jar_profile_pts(body_h));
}

module mason_jar_regular(body_h=undef){
    rotate_extrude(angle=360, convexity=6)
        mason_jar_regular_2d(body_h);
}

// ---------------------------------------------------------------------------
// usb_a_plug() -- USB-A connector: 12x4.5mm metal shell (~12mm long) plus
// a 16x8x18mm overmold body behind it. Real-world numbers per brief.
// Axis: +Y is the insertion direction (shell leads, overmold trails).
// Shell occupies Y in [0,12] (mates into a socket in the +Y direction);
// overmold occupies Y in [-18,0] (the cable-strain-relief body behind the
// shell). Both centered on X and Z for simplicity -- a real plug's shell
// sits nearer one edge of the overmold, but centering doesn't change any
// dimension a fit check cares about (overall envelope, or the shell's own
// cross-section), so it's kept simple rather than falsely precise.
// This is exactly the "largest RIGID feature" example from SKILL.md's
// Interrogate stage #2 -- a cable clip sized to the bare cable (~6mm)
// cannot admit this ~16mm-wide overmold; use this module as the real test
// body instead of guessing a connector envelope.
// ---------------------------------------------------------------------------
module usb_a_plug(){
    shell_w = 12; shell_t = 4.5; shell_len = 12;   // given: metal shell 12x4.5, ~12mm long
    body_w  = 16; body_t  = 8;   body_len  = 18;   // given: overmold 16x8x18

    union(){
        translate([-shell_w/2, 0, -shell_t/2])
            cube([shell_w, shell_len, shell_t]);
        translate([-body_w/2, -body_len, -body_t/2])
            cube([body_w, body_len, body_t]);
    }
}

// ---------------------------------------------------------------------------
// wood_screw_no8(l) -- #8 wood screw, 4.2mm shaft, 8.4mm head, 82-deg
// countersink head (US standard flathead countersink included angle).
// Axis: +Z, tip at Z=0, top of head at Z=l -- "l" is the screw's NOMINAL
// length (tip to flush-with-material top), the standard convention for a
// countersunk head since the head sits flush with the surface at that
// point, not proud of it.
// head_h is COMPUTED from the 82-degree included angle and the shaft/head
// diameter difference (a real geometric relationship, not a guessed
// number): a cone widening from shaft_d to head_d over height head_h has
// half-angle atan((head_d-shaft_d)/2 / head_h) from the axis; solving for
// head_h at half-angle = 41deg (82/2) gives head_h below.
// Tip is modeled flat (no point) -- deliberately simplified; the tip's
// exact shape doesn't matter for the checks this counterpart supports
// (countersunk clearance-hole fit, head bearing area), so it's not drawn.
// ---------------------------------------------------------------------------
module wood_screw_no8(l=25){
    shaft_d = 4.2;      // given
    head_d  = 8.4;      // given
    countersink_deg = 82;                 // given: US standard flathead countersink
    half_angle = countersink_deg / 2;     // 41deg, measured from the screw axis
    head_h = (head_d - shaft_d) / 2 / tan(half_angle);   // computed, ~2.42mm
    shaft_h = l - head_h;
    assert(shaft_h > 0, "wood_screw_no8: l too short -- must exceed the countersink head height");

    union(){
        cylinder(d=shaft_d, h=shaft_h);
        translate([0, 0, shaft_h])
            cylinder(d1=shaft_d, d2=head_d, h=head_h);
    }
}

// ---------------------------------------------------------------------------
// broom_handle(l) -- Ø25 handle shaft with a Ø30x8 end cap at the top (the
// mushroom-style cap real broom handles use so they can hang from a hook
// or captured slot -- the counterpart for examples/04-broom-wall-holder).
// Axis: +Z, base of shaft at Z=0, top of cap at Z=l. "l" is the total
// modeled length (shaft + cap) -- a caller modeling only the end region
// relevant to a hanging feature (not the whole ~1.5m broom) passes a
// short l, exactly like mason_jar_regular's body_h.
// ---------------------------------------------------------------------------
module broom_handle(l=120){
    shaft_d = 25;   // given
    cap_d   = 30;   // given
    cap_h   = 8;    // given
    shaft_h = l - cap_h;
    assert(shaft_h > 0, "broom_handle: l too short -- must exceed the end cap height (8mm)");

    union(){
        cylinder(d=shaft_d, h=shaft_h);
        translate([0, 0, shaft_h])
            cylinder(d=cap_d, h=cap_h);
    }
}

// ---------------------------------------------------------------------------
// us_dime() -- US dime coin: Ø17.91mm x 1.35mm thick, mass 2.268g (given,
// real minted spec). Added for examples/35 (espresso balance calibration
// weights): dimes are the "final coarse trim" mass a user stacks inside a
// printed weight shell to correct for FDM print-to-print mass variation --
// this is the SAME counterparts.scad pattern as every other module here
// (one real-object source of truth, used BOTH as a subtraction tool to cut
// the coin-stack cavity AND as the drop_fit_check test body confirming a
// stack of N coins actually fits the cavity depth).
// Axis: +Z, base (one face) at Z=0, top face at Z=1.35 -- same "base at
// z=0" convention as wood_screw_no8's tip. A caller stacking N dimes simply
// translates copies by n*1.35 in Z (see examples/35's dime_stack()).
// Modeled as a plain flat cylinder -- no reeded edge, no portrait relief.
// Real dimes have a fine reeded (ridged) edge and raised design in low
// relief, but neither changes the envelope a cavity/fit check cares about
// (overall diameter and thickness), so -- like wood_screw_no8's flat tip --
// the surface detail is deliberately not modeled.
// ---------------------------------------------------------------------------
module us_dime(){
    d = 17.91;  // given: US dime diameter
    h = 1.35;   // given: US dime thickness
    cylinder(d=d, h=h);
}
