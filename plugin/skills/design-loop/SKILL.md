---
description: A try/study/test/analyse loop for turning a natural-language description of a real-world object into a verified, printable OpenSCAD model. Use whenever asked to design a physical object to be 3D printed.
---


**Token-constrained agent? Read `../../reference/QUICKSTART.md` instead of this file + API.md + the playbook — same rules, ~4x fewer tokens.**
# Design loop: interrogate → try → study → test → analyse

Treat every physical-object request as five stages, in order. Study is cheap and catches what Test would otherwise discover the hard (physical) way — but Interrogate is cheaper still and catches what no geometric check can see at all.

## 0. Interrogate (before any geometry exists)

Fill `../../reference/object-description-template.md` in words before any geometry — maximum real-world content first (purpose, counterpart objects with measured dims, contacts, fasteners, motions, loads, keepouts); each line of the description maps to a runnable check. Then the four questions below, answered concretely (numbers, not adjectives):

1. **Mounting/resting**: what real surface does this attach to or rest on, and which direction does the fastener travel? (This — not the code's extrude axis — is later fed to `mount_orientation_check`.)
2. **Openings**: for every opening/slot/channel, what real object must pass through it — including the largest RIGID feature attached to it (a cable's connector, a tool's handle, a bolt's head)? Measure it; this defines the test body for `assembly_motion_check`. A closed loop sized to the small part of an object is a topology mistake no tolerance tuning fixes.
3. **Loads**: what forces act on it, from which directions, in the LOADED state (not empty)? → `strength_check` / `stability_check` inputs.
4. **Surroundings**: what does it sit against or near that its features must NOT collide with (the wall behind a bracket, the desk above an under-desk clip)?

## 1. Try

- Compose from tested parts before writing new geometry: this plugin's `lib/physical.scad` (`teardrop_hole`, `inner_fillet_2d`, `wall_plate`, `funnel_channel_2d` — each encodes a bug class solved once), and **BOSL2 when installed** (preferred where it overlaps: its `teardrop()` is equivalent-and-verified, and `round2d(ir=)` fillets every interior corner in one call, eliminating manual fillet placement entirely). A BOSL2 rebuild of a real hook was 47 lines vs 117 hand-rolled, with an identical verified result.
- Read `../../reference/printability-and-assembly-principles.md` for the principles; apply them up front.
- Keep file headers SHORT: what it is (1–2 lines) + a `// Tested:` block of real numbers once they exist. Lessons belong in the reference doc, once — not re-narrated per file.

## 2. Study

- Run `scripts/verify.sh <model.scad>` — one command: render, mesh checks (watertight, body count), paranoid-threshold slice, compact report. Don't hand-roll this chain as separate calls.
- Check the geometry against the Interrogate answers, not against the code's own claims: `mount_orientation_check` with the interrogated face normal; `assembly_motion_check` with the interrogated largest-rigid-object as the moving body (its leading edge, not its center, is what jams in a tapering cavity); `strength_check`/`stability_check` with the interrogated loads; `keepout_plane_check` for Interrogate answer #4 (Surroundings — what must NOT be collided with), instead of eyeballing mesh bounds; `drop_fit_check` for Interrogate answer #2 (Openings — does the largest rigid feature actually reach its resting position, and how deep does it really get), instead of hand-computing a resting offset.
- Anything load-bearing that necks down between two features (a funnel/plate junction, a boundary bar): `thin_section_check` measures the thinnest surviving connection directly, instead of hand-rolling a Shapely erosion loop.
- A joint whose mating offset is hard to derive symbolically (an angled slot, a drafted tenon, a keyhole/quick-release lock) but easy to bound roughly by eye: `fit_search_check` grid-searches real intersection volume for the seat instead of hand-deriving rotation/translation chains through the tilt. It only ever finds A collision-free destination, not necessarily the mechanically-intended one when several positions along a channel all read as clear (e.g. anywhere along an open slide-in path) — always confirm the result with `assembly_motion_check` along the real insertion axis afterward.
- Anything that hangs or rotates freely about a round rod/hinge (NOT a wedge or knife-edge, which resists rotation once seated) — a bracket on a pin, a lid on a hinge, a counterweight on an arm: `pivot_equilibrium_check` finds where gravity actually settles it (CG directly below the pivot), and — given the neighboring fixed part — whether that angle is reachable or the mechanism jams against something first. Don't assume a part stays in whatever orientation it was drawn in just because it's attached to something else; check whether the attachment is actually rigid or free to rotate.
- Anything that ROLLS on a curved bottom to indicate a reading — a rocker scale, a tilt/level indicator, a self-righting base: `rolling_scale_check` finds where a curved rocker settles under an added load (CoM on the curve normal at the contact point; gravity cancels, so only mass ratios matter), and reports the read-out linearity, tilt, and whether it tips off its own curve. Use an inflection-free curve (arc/parabola/quartic) — a sine/wave has a dead zone; a radius that grows toward the load linearizes the marks. Absolute calibration is external.
- Anything that stores and returns a FORCE — a spring, a detent, a snap-arm, a clamp (not a passive living hinge, whose only job is to bend): `flexure_force_check` gives the spring rate, the force delivered at a given deflection, and whether peak stress clears yield — and, via the volume law it encodes, tells you early when a spec is physically impossible (a firm clamp over a wide opening is out of reach in PETG; force ~ spring-volume / travel²). Size the spring with it before drawing geometry. It is static-only: the real rate of a folded spring and all cyclic fatigue still need a printed, repeatedly-flexed test.
- Anything orientation-critical (teardrop apex, mirrored text): verify by sampling exported mesh vertices, never by eyeballing a render.
- Never judge a shape from a single render angle: `scripts/render_views.sh <model.scad> <outdir>` gets an iso view plus top/front/side ortho views in one call — a single iso view has misled judgment twice already (a teardrop apex, a funnel/plate junction neck), both times corrected by an orthographic view.
- Token cost matters: prefer `scripts/montage_views.sh` (one composited 2x2 image, measured ~2.56x cheaper than four separate reads) over reading all 4 `render_views.sh` PNGs individually; see `../../reference/token-cost-playbook.md` for the full measured rules.
- **Multi-part design: render the whole thing assembled, not just each part alone.** A part-selector's per-part views (even montaged) never show whether the SYSTEM looks/fits right together. Build one more module — `debug_full_assembly()` or similar — that composes every real part at its own real, checked seated position (reuse each joint's own already-verified `debug_..._seated()` transform from the Study checks above, don't re-derive by eye), then run `montage_views.sh` on THAT module (switch the part-selector to it). This is what actually answers "what does this look like fully assembled" — a question none of the per-part or per-joint checks above answer on their own.

## 3. Test

- `verify.sh` already sliced; when a physical print is possible, ask for it, and ask separately whether it (a) printed clean, (b) assembles/fits, (c) survives handling — three independent facts, none implying the others.

## 4. Analyse

- Compare Study's predictions against Test's findings. If they disagree, fix the generalizable thing (reference doc, lib module, or MCP tool), not just the model.
- Append one line to `experiments.jsonl` (create in the current project if absent):
  ```json
  {"date": "YYYY-MM-DD", "object": "name", "params": {...}, "predicted": {...}, "actual": {...}, "match": true/false, "root_cause_if_mismatch": "..."}
  ```
  A confirmed prediction is data too.

## Honest scope

Study can only check what's been made checkable. Consistency tools verify agreement between stated inputs — they cannot catch two inputs that are wrong together, which is exactly what Interrogate exists to prevent. Touch, flex, friction, and weight only ever arrive through a real print handled by a real person.
