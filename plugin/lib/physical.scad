// ============================================================================
// physical.scad -- tested parametric parts for printable physical designs
// ============================================================================
// Each module here was extracted from a real, slice-tested design after its
// bug class was found and fixed the hard way. Compose these instead of
// re-deriving the geometry; the lesson lives here once.
//
// Usage: use <physical.scad>  (modules only; no top-level geometry)
// Conventions: mm units, Z = print-vertical (part lies as authored on the bed).
// ============================================================================

// ---------------------------------------------------------------------------
// teardrop_2d(d) -- 2D hole profile for HORIZONTAL-axis holes.
// Apex at +Y, apex height r*sqrt(2) from center.
// Why: a plain round hole with a horizontal axis is a real overhang (75-76
// support lines measured on a wall bracket); the 45-degree pointed roof
// prints support-free. Use via teardrop_hole(); only use this directly if
// you re-verify apex orientation against the exported mesh.
// ---------------------------------------------------------------------------
module teardrop_2d(d){
    r = d/2;
    union(){
        circle(d=d);
        polygon([
            [-r*cos(45), r*sin(45)],
            [ r*cos(45), r*sin(45)],
            [0, r*sqrt(2)],
        ]);
    }
}

// ---------------------------------------------------------------------------
// teardrop_hole(d, len, axis) -- 3D hole cutter with the overhang problem
// solved per-axis. Bore starts at the origin and extends along +axis.
//   axis="x" or "y": teardrop profile, apex at global +Z (print-up).
//   axis="z": plain circle (a vertical hole needs no teardrop).
// The apex-up property for each axis is verified by vertex sampling in the
// plugin's test suite, not assumed from the rotation math (a camera-angle
// check once nearly hid an apex-down bug).
// Subtract this from your solid; oversize len by ~1mm on each end for
// through-holes to avoid coincident-face artifacts.
// ---------------------------------------------------------------------------
module teardrop_hole(d, len, axis="x"){
    if (axis == "x")
        rotate([0, 90, 0]) rotate([0, 0, 90])
            linear_extrude(height=len) teardrop_2d(d);
    else if (axis == "y")
        rotate([-90, 0, 0])
            linear_extrude(height=len) rotate([0, 0, 180]) teardrop_2d(d);
    else if (axis == "z")
        linear_extrude(height=len) circle(d=d);
    else
        assert(false, "teardrop_hole: axis must be \"x\", \"y\", or \"z\"");
}

// ---------------------------------------------------------------------------
// inner_fillet_2d(r, orient) -- material ADDED into a concave corner, so a
// leg/bar junction avoids a sudden cross-section jump.
// Corner at origin; orient=0 fills the quadrant between a wall going up
// (+Y) and a floor going right (+X); orient=90/180/270 rotates that.
// Why a module: the subtraction circle must sit at the corner DIAGONALLY
// OPPOSITE the notch, not at the notch corner itself -- getting this
// backwards produced tiny disconnected slivers (3-body mesh) in a drawer
// pull, invisible at normal render zoom. Solved here once.
// ---------------------------------------------------------------------------
module inner_fillet_2d(r, orient=0){
    rotate([0, 0, orient])
        difference(){
            square(r);
            translate([r, r]) circle(r=r);
        }
}

// ---------------------------------------------------------------------------
// wall_plate(h, t, depth, hole_d, hole_margin) -- vertical mounting plate,
// wall-contact face at x=0 (normal [1,0,0]), two teardrop mounting holes
// bored along X through the plate's own thickness, apex up.
// Why: two real designs drilled mounting holes along the WRONG axis (the
// extrude axis instead of the plate's thickness) before this pattern was
// nailed down. If your wall face is not this plate's x=0 face, do NOT
// pattern-match this module -- re-derive, then run mount_orientation_check
// against a face normal stated from the real-world use case, not from the
// code's own construction.
// ---------------------------------------------------------------------------
module wall_plate(h, t, depth, hole_d, hole_margin){
    difference(){
        cube([t, h, depth]);
        for (y = [hole_margin, h - hole_margin])
            translate([-1, y, depth/2])
                teardrop_hole(hole_d, t + 2, axis="x");
    }
}

// ---------------------------------------------------------------------------
// funnel_channel_2d(cable_d, mouth_w, funnel_h, wall_t, clearance) --
// open-top cradle-to-mouth funnel cross-section (extrude to taste).
// Cradle circle centered at origin, mouth opens toward +Y.
// Why: a closed ring sized to a cable's diameter cannot admit the cable's
// rigid CONNECTOR (a USB-A plug is ~12mm wide vs a ~6mm cable) -- wrong
// topology, not wrong size. mouth_w must be sized to the largest rigid
// object that has to pass through, measured, not guessed.
// NOTE: the hull() taper is NOT linear in height -- if you need the real
// open width at a given height, sample the cross-section (Shapely), don't
// interpolate. Width is monotonically non-decreasing with Y by
// construction, so a rigid object dropped from above can never jam before
// the height where it fits.
// ---------------------------------------------------------------------------
module funnel_channel_2d(cable_d, mouth_w, funnel_h, wall_t=2.5, clearance=0.5){
    channel_r = cable_d/2 + clearance;
    difference(){
        hull(){
            circle(r=channel_r + wall_t);
            translate([-mouth_w/2 - wall_t, funnel_h]) circle(r=0.01);
            translate([ mouth_w/2 + wall_t, funnel_h]) circle(r=0.01);
        }
        hull(){
            circle(r=channel_r);
            translate([-mouth_w/2, funnel_h]) circle(r=0.01);
            translate([ mouth_w/2, funnel_h]) circle(r=0.01);
        }
    }
}
