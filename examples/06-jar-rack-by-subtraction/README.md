# Jar Rack By Subtraction

Same function as [examples/05](../05-under-shelf-jar-rack/): a rack whose C-channel captures a regular-mouth mason jar's metal SCREW BAND (jar hanging through an open gap below), sized around the same real spec (band OD 76.5mm, band skirt 9.5mm, neck OD 67mm). The difference is **how the retention lip is generated**: instead of hand-drawing a wall+lip cross-section, this model is `plugin/lib/counterparts.scad`'s `mason_jar_regular()` (a real, one-source-of-truth model of the jar, band undercut included) **swept along the horizontal slide axis and subtracted from a solid slab**. The lip is not drawn anywhere in this file — it is whatever material the subtraction leaves behind.

## Sweep method

`mason_jar_regular_2d()` is the jar's 2D meridian profile (radius vs. height). `offset(r=0.5)` on that profile gives a uniform 0.5mm clearance shell in both the radial AND axial directions at once — the offset()-tolerance trick already used elsewhere in this project (examples/14's dovetail connector), applied here to an axisymmetric part.

**First attempt (wrong, caught in Study before any numeric check ran):** `hull()` of the jar solid at its two travel endpoints. This is only a true linear sweep when the swept solid is convex — and the jar is deliberately *not* convex (the whole point of the undercut is a concave step where the radius jumps neck→band at one height). `hull()` filled that concavity in across the *entire* travel distance, producing one huge bowl-shaped cavity instead of a channel — visible in a `montage_views.sh` front view before any check ran, then confirmed numerically (the buggy version removed far more volume: 189,454mm³ solid → 66,660mm³ vs the fixed version's 84,560mm³).

**Fixed, exact construction:** at any fixed jar-height, the true swept cross-section is a stadium — two circular end caps (ordinary `rotate_extrude` solids at the two travel endpoints) joined by a flat-sided straight section built with `linear_extrude()` + mirror of the *same* clipped 2D profile (no curvature introduced, since a stadium's straight sides are flat). No `hull()`, no `minkowski()`, no discretized union-of-many-copies.

## A real parameter mistake, caught by drop_fit_check, not assumed away

First `travel` value tried: 30mm. `drop_fit_check` with the band-sized test body (76.5×9.5×76.5mm box, per the brief) **jammed almost immediately** (reached only 75.4mm of a 150mm approach, resting far outside the channel). Root cause, worked out from the cap's own circle equation: the swept channel's end caps are genuinely *round* (a consequence of sweeping the jar's own circular cross-section) — a rigid 76.5mm-deep test body only has full (≥38.25mm) radial clearance within about ±6.2mm of a cap's own center, so nearly the entire 76.5mm-long test body has to sit inside the *straight* section at once. The minimum viable `travel` is therefore ~70.3mm, not 30mm. Fixed by raising `travel` to 80mm (real margin, not exactly-at-the-edge — see this project's own banked lesson from examples/05 rev.1 about sizing at a threshold rather than past it). This is an honest example of Interrogate/Try producing a plausible-looking number that Study's own check caught as wrong, not a case where the check merely confirmed an assumption.

## Emergent lip dimensions vs. examples/05's hand-drawn ones

| | examples/05 (hand-drawn) | examples/06 (emergent from subtraction) |
|---|---|---|
| Lip radial reach | 3.25mm (`lip_len`) | 4.75mm (`band_r_clear - neck_r_clear`) |
| How reach was chosen | `rail_inner_x - (neck_d+neck_clear)/2` — deliberately *shrunk* below the full real oversail, adding a `neck_clear=4mm` margin for slide clearance around the neck | Whatever the real band-oversails-neck distance is: `(band_d - neck_d)/2 = (76.5-67)/2 = 4.75mm`, exactly. Uniform 0.5mm clearance was applied to *both* radii, so it cancels in the difference — the emergent number is the true spec geometry, untouched |
| Lip's structural (axial) depth | 4mm (`lip_t`, a separately hand-chosen cantilever thickness) | 15mm (the *entire* real `neck_h`) — this file never draws a "lip block" at all; the whole exposed-neck annulus is solid for the full straight run |

**Honest comparison — which is better, and when:** the subtraction approach is *more* faithful to the real object's own geometry (the lip reach is provably the true band-oversail-neck distance, not a hand-picked number that could silently disagree with the real jar) and produced a structurally beefier lip almost by accident (15mm of axial bearing vs. examples/05's chosen 4mm). But it bought that faithfulness at a real cost: no independent "extra slide clearance around the neck" margin like examples/05's deliberate `neck_clear=4mm` — this design's lip clearance is exactly the uniform 0.5mm applied everywhere, nothing more, so a real jar slightly outside spec has less room to still fit. It also required a much longer part (122.75mm slide run vs. examples/05's 100.5mm total) purely to give a *round* swept channel's inherent capsule-shaped ends enough straight section — a cost examples/05 never paid because its hand-drawn channel had flat, not rounded, ends. **Prefer subtraction when the counterpart's exact real geometry is the load-bearing fact you most need to get right and reuse elsewhere (this project's `counterparts.scad` now backs both this file and its own test suite with the identical numbers); prefer hand-drawing when you need independent control over slide clearance, structural lip depth, or a shorter part, and are willing to own the risk of a hand-picked number quietly drifting from the real spec.**

## Verified

- `verify.sh`: single watertight body, 124,971.0mm³, bounds `[-42.8,0.0,0.0]..[42.8,30.5,122.8]`, **0 support lines** at paranoid threshold, 66.54cm³ filament, ~6h25m.
- `drop_fit_check` (76.5×9.5×76.5mm band-sized box, axis=[0,0,-1], start=[0,19.75,200], search_bound=210mm, required_reach=120mm): reached 125.419mm, approach clear across all 60 samples, resting_center=[0, 19.75, 74.58]mm. PASS.
- `thin_section_check` (lip root, region_a=[38,-5,44,20] wall bulk, region_b=[30,-5,36,20] lip tip, z=90mm within the straight run, min_wall=3.0mm): measured 4.00mm. PASS.
- `keepout_plane_check` (mount face at Y=30.5, the plate's outer/shelf-contact face, normal=[0,-1,0] pointing into the design's own safe side): worst_violation=0.000mm. PASS.

**Not tested**: an actual printed part, a real mason jar/band, or real hanging load over time — same honest scope as examples/05.
