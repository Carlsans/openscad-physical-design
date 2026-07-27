# QUICKSTART — condensed agent brief (read this INSTEAD of SKILL.md+API.md+playbook when token-constrained)

ROOT = ~/Projects/openscad-physical-design/plugin

**Env**: python = `ROOT/mcp-server/.venv/bin/python` (never system python3), `sys.path.insert(0, "ROOT/mcp-server")` for checks. Battery: `ROOT/scripts/verify.sh f.scad` (render+mesh+slice, want: PASS, 0 supports; 2-body FAIL is expected for deliberate multi-part prints — check each body watertight instead). Views: `ROOT/scripts/montage_views.sh f.scad outdir` → ONE composite image; never read 4 separate renders. Libs: `use <ROOT/lib/physical.scad>` (teardrop_hole(d,len,axis) apex-up, inner_fillet_2d, wall_plate, funnel_channel_2d), `use <ROOT/lib/counterparts.scad>` (mason_jar_regular, usb_a_plug, wood_screw_no8, broom_handle — subtraction tools AND fit-test bodies), `include <BOSL2/std.scad>` (round2d(ir=) for all interior fillets).

**Hard traps (each shipped a real bug once)**:
- `use <"path">` with QUOTES silently imports nothing → always confirm render warnings == 0.
- A 0-support slice on wrong geometry passes trivially → sanity-check volume + run fit checks.
- Derive check coordinates fresh from the CURRENT file's `echo()` output; never hand-carry across revisions.
- Never accept a thin_section measurement exactly at min_wall — size up for real margin.
- Mounting face normal comes from the real-world use case, never from the code's own construction; a profile-edge mount face (horizontal hole in print) needs teardrop, an extruded-end-face mount (vertical hole) needs plain — derive per design.
- For openings: test the LARGEST rigid feature (plug overmold, band, end cap), its LEADING FACE, at its natural resting position.

**Checks — use the one-line CLI, don't author python heredocs** (`PY = ROOT/mcp-server/.venv/bin/python`, chain with `&&` in one bash call; exit 0 = pass):
```
PY ROOT/scripts/checks.py inspect   --stl f.stl [--z 10,50]   # bounds + per-z material extents -- ALWAYS derive probe boxes/coords from this, never guess
PY ROOT/scripts/checks.py motion    --fixed a.stl --moving b.stl --axis 0,0,-1 --start -40
PY ROOT/scripts/checks.py strength  --width 20 --thick 8 --span 40 --load 35 --support cantilever
PY ROOT/scripts/checks.py mount     --normal 0,1,0 --hole 0,1,0
PY ROOT/scripts/checks.py stability --mass 0.5 --com 10,0 --base x1,y1,x2,y2,... --force 15 --height 80
PY ROOT/scripts/checks.py thin      --stl f.stl --a minx,miny,maxx,maxy --b ... [--z 2.5,10] [--min 3]
PY ROOT/scripts/checks.py keepout   --stl f.stl --point 0,0,0 --normal 0,1,0
PY ROOT/scripts/checks.py dropfit   --stl f.stl --extents 16,8,18 --axis 0,0,-1 --start x,y,z --bound 70 [--need 40]
PY ROOT/scripts/checks.py fitsearch --fixed a.stl --moving b.stl --bounds dx1,dx2,dy1,dy2,dz1,dz2 [--steps 5] [--refine 2] [--maxvol 0.5]
  # finds the offset that seats `moving` against `fixed` when it's easier to bound roughly (by eye)
  # than derive by hand (angled slots, drafted tenons, keyhole locks). Still confirm with `motion`
  # along the real insertion axis afterward -- this only finds A destination, not the approach path.
PY ROOT/scripts/checks.py pivot --hanging h.stl --point 0,0,0 --axis 0,1,0 [--gravity 0,0,-1] [--fixed f.stl]
  # for anything free to rotate about a pivot (round rod/hinge, NOT a wedge/knife-edge -- those
  # resist rotation once seated): finds the gravity equilibrium angle (CG settles below the pivot),
  # and with --fixed, whether that's reachable or where the real mechanical stop is instead.
```
Direct python (custom bodies, e.g. a torus test ring) only when the CLI can't express it — signatures in API.md.

**Lib signatures (do NOT read the lib source to learn these)**:
- physical.scad: `teardrop_hole(d, len, axis="x"|"y"|"z")` bore from origin along +axis, apex +Z, z=plain circle; `inner_fillet_2d(r, orient=0|90|180|270)` corner at origin; `wall_plate(h, t, depth, hole_d, hole_margin)` wall face x=0, X-axis teardrops; `funnel_channel_2d(cable_d, mouth_w, funnel_h, wall_t=2.5, clearance=0.5)` cradle at origin, mouth +Y.
- counterparts.scad (jar axis +Z up, all solids): `mason_jar_regular(body_h=120)` body Ø86/shoulder/neck Ø67/band Ø76.5 skirt 9.5 w/ real undercut, plus `mason_jar_regular_2d(h)` radial half-profile for rotate_extrude; `usb_a_plug()` 12x4.5x12 shell + 16x8x18 overmold; `wood_screw_no8(l=25)` 4.2 shaft, 8.4 head, 82° countersink; `broom_handle(l=120)` Ø25 + Ø30x8 cap.

**Loop**: Interrogate in words first (purpose+gravity, counterpart objects w/ measured dims, contacts, fasteners+direction, motions incl. largest-rigid-feature, loads loaded-state, keepouts — template: object-description-template.md) → compose from libs, don't derive → verify.sh + the checks that map to your interrogate answers → montage, one read → append predicted-vs-actual line to repo-root experiments.jsonl (copy last line's schema). Headers: 1-2 lines + `// Tested:` real numbers only after running. Batch checks into single python calls. NO git unless told.

**Multi-part assembled view**: per-part montages never show whether the SYSTEM fits together. Add one more part-selector case -- `debug_full_assembly()` -- that composes every real part at its own checked seated position (reuse each joint's already-verified seating transform, don't re-derive by eye), then montage THAT. This is the only thing that actually answers "what does this look like fully assembled."
