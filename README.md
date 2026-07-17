# OpenSCAD Physical Design

A Claude Code plugin for designing real-world, 3D-printable objects in OpenSCAD. It packages a repeatable **try → study → test → analyse** iteration loop, plus two MCP tools that catch failure classes no mesh check or slicer support-count ever will:

- **`assembly_motion_check`** — for multi-part/interlocking designs, checks whether one part can actually be moved into its mated position along a candidate straight-line axis without colliding with the other. Catches undercut-vs-assembly-axis mismatches (a connector that needs to flex to assemble) before you ever print it.
- **`strength_check`** — estimates whether a given wall/connector cross-section survives a stated load, using basic beam theory with an FDM-appropriate safety knockdown. Catches "geometrically valid but too thin to survive handling" before you ever print it.

Both tools exist because a real modular-tile OpenSCAD design (a separate, unpublished personal project) hit exactly these two failure modes in real testing — an undercut tab that couldn't physically be clipped together, and a boundary bar that was flimsy in real handling — and nothing in the existing mesh-validation/slicing toolchain caught either one. See `plugin/mcp-server/tests/` for both tools' regression tests, built directly from that real geometry.

## What's in here

```
plugin/
  skills/design-loop/SKILL.md     # the try/study/test/analyse workflow
  reference/printability-and-assembly-principles.md   # portable design principles
  mcp-server/                     # assembly_motion_check + strength_check, as an MCP server
examples/                         # 3 real designs built with this loop
```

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
