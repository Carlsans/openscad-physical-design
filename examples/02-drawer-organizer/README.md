# Drawer Organizer Tile

A modular drawer organizer with solid-walled divider compartments (not an open lattice), snapping together edge-to-edge with no glue. Reuses this plugin's reference tile/dovetail connector, but this example specifically tests whether that connector generalizes beyond an open crosshatch to a genuinely different cross-section — a floor plus standing walls, not just crossing bars — and it did NOT generalize for free.

## Try

`pitch=50mm` cells sized for utensils/small parts, `wall_h=25mm` compartment walls, `floor_t=2mm` solid floor underneath so small items don't fall through. The wall lattice (including the tenon/slot connector) reuses the reference `tile_2d` pattern unchanged in principle, extruded from `floor_t` up to `floor_t+wall_h`, with a separate solid floor slab underneath.

## Study

**A real bug, found by checking the WHOLE tile with `assembly_motion_check`, not just the isolated connector** (which is all the reference design ever needed): the first version cut the female slot only through the wall's own height range, exactly like the reference tile — but the reference tile had no floor at all, so its connector was already Z-invariant across its *entire* height by construction. Adding a floor under the wall's connector zone broke that invariant silently: a neighboring tile's protruding tenon has nothing blocking it in the wall's z-range, but the *incoming* tile's own floor (still solid, full footprint, down at z=0..floor_t) has to descend past that tenon's height during the Z-drop. With no clearance cut into the floor at the tenon's footprint, they collided partway through the descent — confirmed on the real exported mesh, not assumed.

**Fixed** by cutting the female slot cavity through the tile's full height (floor included), restoring the same "Z-invariant across the entire extrusion height" property the reference design relies on — this time explicit, since adding a floor silently broke the assumption that the whole tile shared one uniform height.

**A second, more interesting finding, this time about the TOOL itself**: after the fix, `assembly_motion_check` *still* reported a Z-drop collision at almost the same offset. Direct investigation (computing the actual boolean intersection volume, not just the binary collision flag) showed the intersection volume was exactly **0.0** at every sampled offset along the path — the tiles' boundary walls were only ever touching flush at the seam (by design — that's how the mated seam is meant to work), never actually overlapping. `trimesh`/FCL's binary collision check can't distinguish "touching contact" from "genuine interpenetration"; only checking actual volume can. This was real enough to be worth fixing in the tool itself: `assembly_motion_check` now computes intersection volume at any flagged offset and only reports a true collision above a small threshold (`min_penetration_volume_mm3`, default 0.5mm³) — verified against a minimal two-box reproduction and regression-tested (`test_flush_touching_contact_is_not_a_real_collision`) so this doesn't regress.

With the fix, both checks now report correctly on the real mesh:
- Z-drop (intended assembly): clear, touching-only contact correctly not flagged as a collision.
- X-push (sideways, not the intended axis): genuine collision, 14,481mm³ of real overlap — confirming the dovetail's retention is still real, not accidentally lost by the floor addition.

## Test

PrusaSlicer CLI, this project's real Hypercube printer profile, 0.2mm layers, threshold 0:

- **7 support lines** (not zero) — small, and honestly not fully root-caused. Support material appears right at Z=5mm, a few mm into the wall height, likely a small/isolated feature at the base of the walls interacting with the floor in a way not present in the pure-lattice reference design. Given the small magnitude, this is documented honestly as a real, minor imperfection rather than chased to full resolution — the same practice this project uses elsewhere for small residual support needs (e.g. the Schwarz TPMS shell, the Sierpinski tetrix) rather than over-iterating on something this size.
- 102.99g filament
- ~8h55m for a 3×2-cell tile (the floor and thicker walls cost real material/time compared to the open-lattice trellis)

Mesh: `trimesh` confirms a single watertight body for both the lone tile and the two-tile test assembly.

## Analyse

The connector mechanism itself (tenon/slot shape, offset-tolerance, retention) survived the generalization to a solid-walled tray intact — but the assumption that "Z-invariant within the wall's own height range" was enough turned out to be wrong the moment a floor was added underneath; the correct invariant has to span the tile's *entire* height, floor included. This is exactly the kind of thing worth generalizing into the reference doc: adding a feature (a floor) below an existing Z-invariant connector zone can silently break the invariant elsewhere in the design.

The touching-contact false positive was arguably the more valuable finding: it's not a flaw in this specific tile, it's a real limitation of binary collision detection that would have affected every future design with intentionally flush-touching parts. Fixing it in the tool itself (with a regression test) means this project — and anything else using this plugin — benefits from it going forward, not just this one file.

**Not tested**: real assembly and fit on an actual print (geometry and slicing are both confirmed, physical snugness always needs a real two-tile test print), and the un-investigated 7-line support residual's exact cause.
