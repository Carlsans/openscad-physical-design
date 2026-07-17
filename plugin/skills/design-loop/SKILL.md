---
description: A try/study/test/analyse loop for turning a natural-language description of a real-world object into a verified, printable OpenSCAD model. Use whenever asked to design a physical object to be 3D printed.
---

# Design loop: try → study → test → analyse

This is not a one-shot "write the code" task. Treat every physical-object request as four distinct stages, in order. Do not skip Study to get to Test faster — the whole point of this loop is that Study is cheap and catches things Test would otherwise have to discover the hard (physical) way.

## 1. Try
Before writing any OpenSCAD code:
- Read `../../reference/printability-and-assembly-principles.md` and apply it up front — orientation, overhang strategy, and (if this is a multi-part design) which axis retention will resist vs. which axis assembly will move along.
- Build the first parametric model with that reasoning already baked in, not bolted on after a failure.

## 2. Study
Before ever touching a printer, run every analytical check that applies:
- **Mesh validity**: watertight, single connected body (or a deliberate, explained exception — e.g. a legitimate sealed internal cavity, distinguishable by volume sign, not just "more than one body").
- **If multi-part/interlocking**: run this plugin's `assembly_motion_check` MCP tool — give it the two mating shapes and the candidate assembly motion, and confirm it reports a clear path, not a collision.
- **If a wall/connector will bear handling or working load**: run this plugin's `strength_check` MCP tool on its cross-section before assuming a fix (e.g. thinning a bar to avoid double-covering material at a seam) is free.
- **If PrusaMCP is available** (companion MCP server, github.com/Noosbai/PrusaMCP): use `analyze_mesh` and `check_printability` for a second, independently-implemented opinion before slicing.
- **Tolerance-critical fits**: verify any offset-generated clearance is actually uniform (not just "should be" by construction) — sample points along the male boundary and check distance to the female boundary.

## 3. Test
- Run a real slice (PrusaMCP's `slice_prusaslicer`, or the local PrusaSlicer CLI directly) — support-line count, filament, print time.
- When a physical print is possible, ask for it, and ask specifically whether it (a) printed clean, (b) assembles/fits as intended, (c) survives normal handling. Don't assume "no supports needed" and "assembles fine" are the same finding — they're independent facts, discovered independently, exactly as this project's own grid-tile design needed a slice-clean pass AND separately failed assembly AND separately failed strength, three different failures none of which implied the others.

## 4. Analyse
- Compare what Study predicted against what Test actually found.
- Append one line to `experiments.jsonl` (create it in the current project if it doesn't exist) with this shape:
  ```json
  {"date": "YYYY-MM-DD", "object": "name", "params": {...}, "predicted": {...}, "actual": {...}, "match": true/false, "root_cause_if_mismatch": "..."}
  ```
- This log is the actual mechanism for improving over time — not a vague notion of "learning," a growing, structured dataset that this plugin's own tools (`strength_check`'s safety margins, `assembly_motion_check`'s tolerance assumptions) can eventually be recalibrated against, once there's enough of it. Don't skip logging a match just because nothing went wrong — a confirmed prediction is data too.
- If Test contradicted Study, don't just fix the model — update the reference doc or the relevant MCP tool if the miss reveals a generalizable gap (the way this plugin's own `assembly_motion_check` exists specifically because two design failures shared one root cause that no existing check caught).

## Honest scope
Study can only check what's been made checkable. It has no access to touch, flex, friction, or weight — those facts only ever arrive through Test, reported by an actual person. Treat every Study pass as narrowing the search space, never as a substitute for Test.
