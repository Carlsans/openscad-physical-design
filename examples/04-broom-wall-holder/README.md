# Broom / Tool Wall Holder

The first example built through the **reformed** loop (interrogate → compose-from-lib → one-command verify), and the validation run for whether that reform actually cut iteration cost. An open funnel collar on a wall plate with ear tabs: the handle pushes in horizontally, the broom hangs by its head resting on the collar's top face.

## Interrogate (answered before any geometry existed)

- **Mounting**: vertical wall; screws travel horizontally → hole axis = wall normal, teardrop profile.
- **Openings**: the handle is Ø25mm, but the *largest rigid feature* is a ~30mm hanging end cap → `mouth_w = 34`, sized to the cap, not the handle. (The exact question whose absence once shipped a cable clip that couldn't admit a USB plug.)
- **Loads**: ~15N broom weight + 20N racking shove, cantilevered from the wall plate.
- **Surroundings**: nothing may project behind the mounting plane (verified: mesh bounds stop exactly at the plate back).

## Try

~50 lines: `funnel_channel_2d` + a plate rectangle + `teardrop_hole` from `lib/physical.scad`, BOSL2 `round2d(ir=3)` for every junction fillet. No geometry was derived from scratch.

## Study

- `verify.sh`: PASS first try — single watertight body, **0 support lines** at the paranoid threshold, 11.67cm³, ~1h12m.
- `mount_orientation_check` vs the *interrogated* normal: 0.0° off. Teardrop apex vertex-verified (r√2 above center).
- `assembly_motion_check`: Ø25 handle cylinder pushed horizontally to its seat — clear across all 80 sampled offsets.
- One real investigation: the funnel-wall/plate junction looked dangerously thin in an iso render. A top-down ortho view + Shapely erosion measurement bounded the neck at **3.5–4.0mm conservative** (the render's perspective was misleading — again). `strength_check` at the measured root, per wall: 8.57 MPa vs 16.25 allowable, 3.8x safety factor. Resolved by measurement, not redesign.

## Analyse — the honest cost tally

**14 tool round-trips** from first geometry write to fully verified (write, verify+render, MCP batch ×2 — one lost to calling `check_strength` instead of `check_beam_strength`, render views ×2, neck measurement ×2 — one lost to a missing venv dep, strength-at-measured-root + logging). The pre-reform objects took roughly 3–5× that, with the same checks spread over dozens of calls and several needing user-caught fixes afterward.

Against the stated ≤10 target: **missed by 4**, and worth saying plainly — the overrun came from a genuine investigation (the neck), one API-name slip, and one environment gap, not from re-deriving geometry. The library and battery did exactly what they were built for; the residual cost is thinking and verifying, which is the part that should cost something.

**Not tested**: a real print, a real broom, real racking abuse. See `experiments.jsonl` entry `25_broom_wall_holder` for the predicted-vs-actual record (the log's first entry).
