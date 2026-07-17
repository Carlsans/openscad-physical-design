# Garden Trellis Tile

A modular, snap-together crosshatch trellis for climbing plants, at outdoor scale. Reuses this plugin's own tested tile/dovetail connector pattern rather than inventing a new one — the underlying mechanism (a Z-invariant trapezoid tenon assembled by lowering a tile straight down onto its neighbors' protruding tenons) is already validated; only the scale and material changed.

## Try

Scaled up from the reference pattern: `pitch=35mm` (vs. 20mm), `line_w=6mm` (vs. 4.5mm), `height=6mm` (vs. 5mm) — wider cells for plants to climb through, thicker bars for wind load and long-term outdoor durability margin. The connector geometry (tenon/slot shape, boundary-bar-extends-inward-only, corner-tenon-skip) is unchanged in principle from the tested original, just re-scaled.

**Material note, stated explicitly rather than assumed**: this file is sized for **PETG or ASA, not plain PLA**. PLA degrades and embrittles under sustained UV/weather exposure; PETG and ASA are both meaningfully more UV- and weather-resistant for a part left outdoors for months. This is general, well-established filament knowledge — not something this specific file tests.

## Study

- **Geometry**: verified in Shapely that the female slot (male tenon outline expanded by `tolerance=0.15mm`) has a uniform ~0.150mm gap to the male outline (checked: 0.14999–0.14999mm across the boundary) — the offset-based tolerance trick holds at this larger scale exactly as it did at the original 20mm pitch.
- **Boundary bars**: confirmed no overshoot past either tile's true nominal edge (right bar ends exactly at `cx*pitch`, left bar starts exactly at 0) — same fix as the original file, re-verified rather than assumed to carry over.
- **`assembly_motion_check`**: a Z-drop (lowering straight down, the intended assembly motion) reports the path clear across all 80 sampled offsets. A straight X-push (pressing sideways, the motion this connector is NOT meant to allow) reports a genuine collision — confirming the dovetail's retention is real at this scale, not just visually similar to the original.
- **Mesh**: `trimesh` confirms a single watertight body for a 4×4 tile, bounds `[0,0,0]` to `[146,146,6]mm`.

## Test

PrusaSlicer CLI, this project's real Hypercube printer profile, 0.2mm layers, support-material-auto on, threshold 0 (this project's standard, deliberately strict test):

- **0 support lines**
- 36.25g filament
- ~3h7m for one 4×4 tile

Confirms the flat-extrusion printability reasoning: every layer is the identical footprint as the one below it, lying flat on the bed, so there is no overhang anywhere regardless of scale.

## Analyse

The connector pattern generalized cleanly to a larger pitch and thicker bars with no surprises — every check that passed at the original 20mm scale also passed here, and the numbers scaled in the expected direction (more material, more time, same 0 supports). No design corrections were needed this time, unlike several other files in this collection.

**Not tested, and can't be from here**: real outdoor weathering (the PETG/ASA recommendation rests on general material knowledge, not a fresh test), and the actual mechanical fit/retention on a real printer (geometry and slicing are both confirmed clean, but physical snugness always needs a real two-tile test print, the same honest caveat as the original file).
