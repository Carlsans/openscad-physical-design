# API cheat sheet

Two real round-trips were lost this project guessing a python function's
name from its MCP tool name (or vice versa) -- they don't always match.
This is the one place to check both, plus each result dataclass's actual
field names, before writing a call.

| MCP tool name (server.py) | Python function (module) | Signature | Result dataclass + key fields |
|---|---|---|---|
| `assembly_motion_check` | `check_assembly_motion` (`assembly_motion_check.py`) | `(fixed_mesh, moving_mesh, axis, start_offset, end_offset=0.0, steps=50, min_penetration_volume_mm3=0.5)` | `AssemblyMotionResult`: `.clear` (NOT `.collision`), `.axis`, `.start_offset`, `.end_offset`, `.steps_checked`, `.first_collision_offset`, `.first_collision_volume_mm3`, `.message` |
| `strength_check` | `check_beam_strength` (`strength_check.py`) — alias `check_strength` also works | `(width_mm, thickness_mm, span_mm, load_n, support="simply_supported", material="PLA", min_safety_factor=2.0, fdm_knockdown=0.5)` | `StrengthCheckResult`: `.passed`, `.max_deflection_mm`, `.max_stress_mpa`, `.allowable_stress_mpa`, `.safety_factor_achieved`, `.material`, `.support`, `.message` |
| `mount_orientation_check` | `check_mount_hole_orientation` (`mount_orientation_check.py`) — alias `check_mount_orientation` also works | `(mounting_face_normal, hole_axis, angle_tolerance_deg=5.0)` | `MountOrientationResult`: `.aligned`, `.angle_deg`, `.angle_tolerance_deg`, `.mounting_face_normal`, `.hole_axis`, `.message` |
| `stability_check` | `check_stability` (`stability_check.py`) | `(mass_kg, com_xy, base_polygon_xy, force_n=0.0, force_height_mm=0.0, force_direction_xy=(1.0,0.0), min_safety_factor=1.5)` | `StabilityResult`: `.stands_at_rest`, `.tips_under_load`, `.safety_factor`, `.com_xy`, `.tipping_edge`, `.distance_to_tipping_edge_mm`, `.message` |
| `thin_section_check` | `check_thin_section` (`thin_section_check.py`) | `(mesh, region_a_box, region_b_box, z_heights=None, min_wall_mm=3.0, max_probe_mm=8.0, step_mm=0.25)` | `ThinSectionResult`: `.passed`, `.min_thickness_mm`, `.min_thickness_z`, `.min_wall_mm`, `.per_z_thickness_mm`, `.message` |
| `keepout_plane_check` | `check_keepout_plane` (`keepout_plane_check.py`) | `(mesh, plane_point, plane_normal, tolerance_mm=0.01)` | `KeepoutPlaneResult`: `.passed`, `.worst_violation_mm`, `.worst_vertex`, `.plane_point`, `.plane_normal`, `.message` |
| `drop_fit_check` | `check_drop_fit` (`drop_fit_check.py`) | `(fixed_mesh, object_extents, axis, start_position, search_bound_mm, required_reach_mm=None, steps=60, min_penetration_volume_mm3=0.5, bisection_iters=40)` | `DropFitResult`: `.deepest_offset_mm`, `.approach_clear`, `.required_reach_mm`, `.passed`, `.resting_center`, `.search_bound_reached`, `.message` |

Notes:

- STL-consuming python functions (`check_thin_section`, `check_keepout_plane`, `check_drop_fit`'s `fixed_mesh`) take an already-loaded `trimesh.Trimesh`, matching the module pattern; the MCP tool wrappers in `server.py` take file paths instead (`stl_path` / `fixed_stl_path`) and load them internally, exactly like the four original tools.
- `check_assembly_motion` and `check_drop_fit` both use `start_offset`/`start_position` (mm), never `start_offset_mm` at the python-function level — the `_mm` suffix only exists on some MCP tool parameter names (e.g. `assembly_motion_check`'s `start_offset_mm`), not the underlying functions.
- `assembly_motion_check.py` also exports `_intersection_volume` (private, but imported directly by `drop_fit_check.py` — don't duplicate it) and `extrude_2d_to_mesh` (public helper).
- Every result is a `@dataclass`, not a dict — access fields with `.field_name`, not `["field_name"]`, when calling the python functions directly (the MCP tool wrappers convert to dicts at the boundary).
