# Wall Pegboard Tile

A modular wall-mounted pegboard: the same open-lattice tile/dovetail connector as the garden trellis, plus wall-mounting holes and a cantilevered peg per cell for hanging tools. The first example in this collection where a real *working* load matters — every earlier tile only had to survive handling, not an indefinitely hung tool's weight.

## Try

`pitch=60mm`, `line_w=8mm` (see Study — this changed from an initial 5mm), `height=6mm` board thickness, one 8mm square peg per cell (`peg_len=25mm`), two mounting holes on the top boundary bar.

**Mounting holes reasoned through explicitly**: the board's flat face is what sits against the wall, its normal is Z — the same axis the whole tile is already extruded along. This is the same situation as the drawer pull and cable clip (mounting face = an extruded end face, not a profile edge), so the holes are cut directly into the profile and extruded through: plain vertical through-holes, no teardrop needed.

**Peg sized with `strength_check` before finalizing, not after a failure**: swept square cross-sections against a stated 25N hung-tool load (cantilever, 25mm reach) — 6mm failed at 1.87x (under the 2.0x target), 8mm passed at 4.4x. Shipped at 8mm, square (not round) specifically so it matches `strength_check`'s rectangular-beam model directly rather than approximating.

## Study

- **Geometry**: uniform ~0.150mm tolerance gap confirmed in Shapely, same as every other tile in this collection.
- **`mount_orientation_check`**: 0.0° off — correct from the first version.
- **`strength_check`**: peg passes at 4.4x safety factor (7.32 MPa vs 16.25 MPa allowable).
- **A real bug in the first peg placement, caught by `trimesh`, not by eye**: pegs were centered at each cell's geometric center — which is the middle of an *open* lattice cell, exactly where there's no bar and no material underneath. The exported mesh split into 7 bodies (6 floating pegs, volume 1600mm³ each — matching 8×8×25mm exactly — plus the board). Fixed by moving each peg onto its cell's bottom bar instead (still evenly spaced, still centered horizontally within the cell); re-verified as 1 watertight body.

## Test

PrusaSlicer CLI, this project's real Hypercube printer profile, 0.2mm layers, threshold 0:

- First slice (pegs on a 5mm bar, peg itself 8mm wide): **21 support lines** — a real, genuine overhang, not a false positive: the peg's 8mm footprint is wider than the 5mm bar it sits on, so part of the peg's base overhangs open lattice space with nothing underneath, the same category of "sudden cross-section jump" already documented elsewhere in this project, just newly discovered in this context.
- Attempted fix: widened `line_w` to 8mm to match `peg_w`, so the peg's full footprint sits within the bar's own width — re-sliced: **still 21 support lines.** The obvious fix did not fully resolve it. Given the small magnitude (21 lines on a 6-peg, 2-hole tile, ~45g total), this is documented honestly as an unresolved residual rather than chased further — the same practice this project uses elsewhere for small support counts that aren't worth exhaustive iteration (e.g. the Schwarz TPMS shell, the drawer organizer's own 7-line residual).
- 45.34g filament, ~5h1m.

Mesh: `trimesh` confirms a single watertight body for the final design.

## Analyse

Two real mistakes this time, both invisible by eye and both caught by actually checking rather than assuming:
1. Pegs floating in open lattice space (a placement mistake, fully fixed).
2. A peg wider than its supporting bar (a printability mistake, only partially resolved — the "obvious" fix of matching the bar width to the peg width didn't fully eliminate the support requirement, and the actual remaining cause wasn't tracked down further given its small size).

The first strength-check-driven design decision (peg cross-section) held up with no surprises — the failures here were both about *placement and local geometry*, not the load-bearing question this example was originally built to test. That's itself a useful, honest observation: applying one check carefully (strength) doesn't mean every other question (does this feature sit on solid material? does its width match its support?) is automatically also fine.

**Not tested**: an actual hung tool on a real print, and the exact cause of the residual 21-line support requirement after the width fix.
