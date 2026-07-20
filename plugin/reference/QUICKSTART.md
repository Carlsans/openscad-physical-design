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

**Checks (python fn / key args / result fields)** — full detail in API.md only if these fail you:
- `check_assembly_motion(fixed_mesh, moving_mesh, axis, start_offset, end_offset=0, steps=50, min_penetration_volume_mm3=0.5)` → `.clear .first_collision_offset .message`
- `check_beam_strength(width_mm, thickness_mm, span_mm, load_n, support="simply_supported"|"cantilever", material="PLA")` → `.passed .safety_factor_achieved` (alias check_strength)
- `check_mount_hole_orientation(mounting_face_normal, hole_axis, angle_tolerance_deg=5)` → `.aligned .angle_deg` (alias check_mount_orientation)
- `check_stability(mass_kg, com_xy, base_polygon_xy, force_n=0, force_height_mm=0, force_direction_xy=(1,0))` → `.stands_at_rest .tips_under_load .safety_factor`
- `check_thin_section(mesh, region_a_box, region_b_box, z_heights=None, min_wall_mm=3)` → `.passed .min_thickness_mm` (boxes = [minx,miny,maxx,maxy], must overlap the real features)
- `check_keepout_plane(mesh, plane_point, plane_normal, tolerance_mm=0.01)` → `.passed .worst_violation_mm` (normal points to ALLOWED side)
- `check_drop_fit(fixed_mesh, object_extents, axis, start_position, search_bound_mm, required_reach_mm=None)` → `.deepest_offset_mm .approach_clear .passed .resting_center`
Meshes are `trimesh.load(stl)`; results are dataclasses (`.field`, not `["field"]`).

**Loop**: Interrogate in words first (purpose+gravity, counterpart objects w/ measured dims, contacts, fasteners+direction, motions incl. largest-rigid-feature, loads loaded-state, keepouts — template: object-description-template.md) → compose from libs, don't derive → verify.sh + the checks that map to your interrogate answers → montage, one read → append predicted-vs-actual line to repo-root experiments.jsonl (copy last line's schema). Headers: 1-2 lines + `// Tested:` real numbers only after running. Batch checks into single python calls. NO git unless told.
