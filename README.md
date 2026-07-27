# OpenSCAD Physical Design

A Claude Code plugin for designing real-world, 3D-printable objects in OpenSCAD. It packages a repeatable **try → study → test → analyse** iteration loop, plus nine MCP tools that catch failure classes no mesh check or slicer support-count ever will:

- **`assembly_motion_check`** — for multi-part/interlocking designs, checks whether one part can actually be moved into its mated position along a candidate straight-line axis without colliding with the other. Catches undercut-vs-assembly-axis mismatches (a connector that needs to flex to assemble) before you ever print it.
- **`strength_check`** — estimates whether a given wall/connector cross-section survives a stated load, using basic beam theory with an FDM-appropriate safety knockdown. Catches "geometrically valid but too thin to survive handling" before you ever print it.
- **`mount_orientation_check`** — checks whether a mounting hole's axis actually points the direction a real fastener needs to travel. Catches "the holes are drilled through the wrong face entirely" — a real bracket had its mounting holes 90 degrees off, through the part's depth instead of its mounting plate's thickness, and no other check here would ever have flagged it.
- **`stability_check`** — checks whether a freestanding object (a stand, a riser, anything not bolted down) stays upright at rest and under a stated push, using moment-balance. Catches "this looks stable but tips over the moment it's actually carrying its real load" — a phone stand and a monitor riser both looked fine by eye and both failed this check on the first sizing attempt.
- **`thin_section_check`** — measures the thinnest surviving connection between two named features (e.g. a funnel wall and the plate it joins) via progressive erosion of a cross-section. Replaces a Shapely erosion loop that had been hand-rolled twice on real designs.
- **`keepout_plane_check`** — checks whether any part of a mesh crosses a stated keep-out plane (e.g. "nothing may project behind the wall-mounting plane"). Replaces manually reading mesh bounds.
- **`drop_fit_check`** — checks whether the largest RIGID feature that must pass through an opening (a connector, an end cap — not the cable/handle it's attached to) can actually drop/slide into its resting position, and how deep it really gets. Automates the cable-clip bug class (a closed loop sized to the bare cable that could never admit its rigid connector) instead of a hand-computed resting position.
- **`fit_search_check`** — grid-searches the translation offset that seats one part against another when that offset is too hard to derive by hand (an angled slot, a drafted tenon, a keyhole/quick-release lock) but easy to bound roughly by eye. Built after manually deriving a mating transform through a sloped mortise took several attempts on a real design — only finds a collision-free destination, not whether a clear path leads to it, so always pair it with `assembly_motion_check` afterward.
- **`pivot_equilibrium_check`** — for anything free to rotate about a round rod/hinge (not a wedge/knife-edge, which resists rotation once seated): finds the gravity equilibrium angle (where the hanging body's own center of gravity settles directly below the pivot), and, given the neighboring fixed part, whether that angle is actually reachable or where the mechanism jams against something first instead. Built after a bracket hanging from a free-rotating tenon rod needed its real hanging angle worked out by hand more than once.

All nine tools exist because real designs hit these exact failure modes in real testing, and nothing in the existing mesh-validation/slicing toolchain caught any of them. See `plugin/mcp-server/tests/` for all nine tools' regression tests, built directly from that real geometry — including cases (the wall bracket, the monitor riser) where the tool caught a genuine design mistake before it was ever presented as finished. See `plugin/mcp-server/API.md` for exact python function signatures and result-dataclass field names alongside each MCP tool name — they don't always match, and guessing has cost real round-trips.

## What's in here

```
plugin/
  skills/design-loop/SKILL.md     # the interrogate/try/study/test/analyse workflow
  reference/printability-and-assembly-principles.md   # portable design principles
  lib/physical.scad               # tested parametric parts (teardrop holes, fillets, plates, funnels)
  scripts/verify.sh               # one-command render + mesh-check + slice battery
  scripts/render_views.sh         # one-command 4-view render (iso + top/front/side ortho)
  mcp-server/                     # the nine check tools, as an MCP server, plus API.md
examples/                         # 4 real designs built with this loop
```

Two cost-cutting pieces exist because token-expensive per-object iteration was a real, measured problem (59% of one batch of design files was prose narration, and the same teardrop-hole geometry had been hand-derived three separate times):

- **`lib/physical.scad`** — parametric modules extracted from real, slice-tested designs, each encoding a bug class solved exactly once (teardrop apex orientation, inner-fillet disconnected slivers, mounting-plate hole axis, closed-loop-vs-funnel topology). Compose these; don't re-derive them. Regression-tested in `mcp-server/tests/test_lib_parts.py`, including a slice test proving the teardrop version needs 0 support lines where the plain-circle version does not.
- **`scripts/verify.sh <model.scad>`** — collapses the whole verification chain (OpenSCAD render → trimesh watertight/body-count → paranoid-threshold PrusaSlicer slice) into one command emitting a ~7-line report, instead of ~10 separate round-trips per iteration.
- **`scripts/render_views.sh <model.scad> <outdir>`** — one command, four PNGs: an iso (perspective) view plus top/front/side orthographic views. Single iso-view renders have misled judgment twice on real designs (a teardrop apex, a funnel/plate junction neck) — both times an orthographic view corrected it.
- **[BOSL2](https://github.com/BelfrySCAD/BOSL2) is the recommended foundation where it overlaps** (its `teardrop()` was vertex-verified equivalent to this library's, and `round2d(ir=)` fillets every interior corner in one call). `lib/physical.scad` deliberately has no dependencies, so the plugin still works without BOSL2 installed.

## Requirements

- [OpenSCAD](https://openscad.org/) CLI
- [PrusaSlicer](https://www.prusa3d.com/prusaslicer/) CLI (or another slicer) for the Test stage
- Python 3.10+ for the MCP server
- Recommended companion: [PrusaMCP](https://github.com/Noosbai/PrusaMCP) for mesh analysis, printability checks, and slicing as MCP tools. This plugin does not duplicate that functionality — install it separately if you want those tools available too. Its `submit_feedback`/`export_feedback` tools share data into a community pool; read what they transmit before opting in to using them.

## Setup

```bash
git clone <this repo>
cd openscad-physical-design/plugin/mcp-server
pip install -r requirements.txt
python3 -m pytest tests/   # confirms both tools reproduce this project's known real bugs
```

## Install as a Claude Code plugin

```
/plugin marketplace add <github-user>/openscad-physical-design
/plugin install openscad-physical-design@openscad-physical-design
```

Or locally, before publishing:

```
/plugin marketplace add ./openscad-physical-design
/plugin install openscad-physical-design@openscad-physical-design
```

## Honest scope

`strength_check` uses an idealized isotropic-beam model with a flat FDM knockdown factor — it does not capture layer adhesion, infill pattern, or print-orientation-specific weakness. `assembly_motion_check` confirms a straight-line motion is geometrically collision-free — it says nothing about friction, tolerance snugness, or how comfortable the motion is for a human hand. Neither tool replaces a real print and a real physical test; both exist to narrow what needs testing physically, and to make the "did we already think about this" question a runnable check instead of something easy to forget.

## License

MIT
