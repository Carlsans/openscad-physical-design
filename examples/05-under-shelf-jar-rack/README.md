# Under-Shelf Jar Rack

The first example designed **end-to-end by a delegated Sonnet agent** running this plugin's loop, with the coordinating (larger) model acting only as supervisor — and the first example whose revision history includes the *supervisor* being wrong about the design being wrong.

A plate screws to a shelf's underside; a mason jar's SCREW BAND slides horizontally into C-channel rail pockets; the jar hangs through the open center gap. Two slots, parametric.

## What the loop caught, in order

1. **Agent's thin_section_check caught its own sizing mistake pre-review**: at the initial 3mm wall/lip, the measured thinnest connection was 2.5mm — sitting exactly at the check's pass/fail edge. Bumped to 4mm (measured 3.5mm, real margin) before ever presenting the design.
2. **The user caught a real fit bug no geometric check could see**: the design captured the lid disc (Ø70mm) with an assumed ≤60mm jar neck. A real regular-mouth mason jar's thread OD is ~67mm — nearly as wide as the lid itself, leaving ~1.5mm/side of bearing and a neck that cannot pass the 63mm gap. This is why real racks capture the SCREW BAND (~76.5mm OD, ~9.5mm skirt, ~4.5mm/side of true bearing). Redesigned accordingly: 71mm center gap, 11mm pocket, band-sized capture. The original "flagged assumption" was honest but wrong — physical facts still only arrive from outside the loop.
3. **The supervisor's independent re-check "caught" a drop_fit_check failure that was actually the supervisor's own stale coordinate**: the re-run used slot center ±40.5mm — correct for the pre-thickness-fix geometry, but the 3→4mm wall bump had shifted true centers to ±41.5mm, clipping the test box 0.5mm into a rail. The agent reconciled it with a boolean-intersection proof (a 0.5mm sliver exactly at the rail's inner face) and re-reproduced its original PASS on the identical STL. Lesson, now applied both directions: **derive check coordinates fresh from the current geometry's own echoes, never hand-carry them across a revision.**

## Design highlights

- **Print orientation chosen to make the overhang impossible rather than tolerable**: mounted, each retention lip is a 90° overhang. Authored instead with the slide axis as print-Z, every cross-section is identical along the rail run — zero overhang by construction. The slide stop sits at print-Z=0, resting on the bed, so even the pocket's closed end needs no bridge.
- Screw holes bore along a horizontal print axis → `teardrop_hole(axis="y")` from `lib/physical.scad`.

## Verified (rev2, band capture — supervisor-reproduced independently with fresh coordinates)

- `verify.sh`: single watertight body, **0 support lines** at paranoid threshold, 91.28cm³, ~9h.
- `drop_fit_check` (76.5×9.5×76.5mm band body): reached 108.26mm ≥ 105 required, approach clear; resting position matches the hand-derived stop position to 0.01mm.
- `thin_section_check`: 3.5mm ≥ 3.0mm at the lip/plate load path.
- `strength_check`: lip 74.7x, plate-between-screws (2-jar load) 20.7x.
- `keepout_plane_check`: 0.000mm past the shelf plane. `mount_orientation_check`: 0.0° off.

**Not tested**: a real print, a real band's fit (band OD tolerance vs the 0.5mm radial clearance), or long-term hanging load.
