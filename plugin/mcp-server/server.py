"""MCP stdio server: seven physical-design checks for 3D-printable parts.

Docstrings here are deliberately terse -- they are injected into every
session as tool schema. Full rationale, failure-history, and usage guidance
live in ../reference/ (see printability-and-assembly-principles.md and
QUICKSTART.md); don't move that content back here.
"""

from typing import Literal, Optional

import trimesh
from mcp.server.fastmcp import FastMCP

from assembly_motion_check import check_assembly_motion
from strength_check import MATERIALS, check_beam_strength
from mount_orientation_check import check_mount_hole_orientation
from stability_check import check_stability
from thin_section_check import check_thin_section
from keepout_plane_check import check_keepout_plane
from drop_fit_check import check_drop_fit

mcp = FastMCP(
    name="physical-design-checks",
    instructions=(
        "Pre-print checks for physical designs: assembly motion, beam "
        "strength, mount-hole orientation, tip-over stability, thin "
        "sections, keep-out planes, drop-in fit. STL tools take file paths "
        "(openscad -o part.stl part.scad). None replace a real print test."
    ),
)


@mcp.tool()
def assembly_motion_check(
    fixed_stl_path: str,
    moving_stl_path: str,
    axis: list[float],
    start_offset_mm: float,
    end_offset_mm: float = 0.0,
    steps: int = 50,
    min_penetration_volume_mm3: float = 0.5,
) -> dict:
    """Can the moving part travel along axis from start to end offset (0 =
    its exported pose) without truly colliding with the fixed part?
    Overlaps below min_penetration_volume_mm3 count as intended flush
    contact, not collision. start_offset_mm must place it fully clear.
    """
    fixed_mesh = trimesh.load(fixed_stl_path, force="mesh")
    moving_mesh = trimesh.load(moving_stl_path, force="mesh")
    result = check_assembly_motion(
        fixed_mesh, moving_mesh, axis, start_offset_mm, end_offset_mm, steps,
        min_penetration_volume_mm3,
    )
    return {
        "clear": result.clear,
        "axis": result.axis,
        "start_offset_mm": result.start_offset,
        "end_offset_mm": result.end_offset,
        "steps_checked": result.steps_checked,
        "first_collision_offset_mm": result.first_collision_offset,
        "first_collision_volume_mm3": result.first_collision_volume_mm3,
        "message": result.message,
    }


@mcp.tool()
def strength_check(
    width_mm: float,
    thickness_mm: float,
    span_mm: float,
    load_n: float,
    support: Literal["simply_supported", "cantilever"] = "simply_supported",
    material: Literal["PLA", "PETG", "ABS"] = "PLA",
    min_safety_factor: float = 2.0,
) -> dict:
    """Beam-theory strength estimate for a rectangular section under a
    stated load (idealized isotropic model, flat FDM knockdown; not a
    print test). thickness_mm is the dimension parallel to bending (its
    cube sets stiffness); width_mm is perpendicular. State load_n as an
    explicit assumption in N (1 kgf ~ 9.81 N).
    """
    result = check_beam_strength(
        width_mm, thickness_mm, span_mm, load_n, support, material, min_safety_factor
    )
    return {
        "passed": result.passed,
        "max_deflection_mm": result.max_deflection_mm,
        "max_stress_mpa": result.max_stress_mpa,
        "allowable_stress_mpa": result.allowable_stress_mpa,
        "safety_factor_achieved": result.safety_factor_achieved,
        "material": result.material,
        "support": result.support,
        "message": result.message,
    }


@mcp.tool()
def mount_orientation_check(
    mounting_face_normal: list[float],
    hole_axis: list[float],
    angle_tolerance_deg: float = 5.0,
) -> dict:
    """Is a mounting hole's axis parallel (sign-insensitive) to the
    mounting face's outward normal? Both inputs are STATED design intent
    -- derive the face normal from the real-world use case, never from the
    code's own construction, or two wrong-together inputs will pass.
    """
    result = check_mount_hole_orientation(mounting_face_normal, hole_axis, angle_tolerance_deg)
    return {
        "aligned": result.aligned,
        "angle_deg": result.angle_deg,
        "angle_tolerance_deg": result.angle_tolerance_deg,
        "mounting_face_normal": result.mounting_face_normal,
        "hole_axis": result.hole_axis,
        "message": result.message,
    }


@mcp.tool()
def stability_check(
    mass_kg: float,
    com_xy: list[float],
    base_polygon_xy: list[list[float]],
    force_n: float = 0.0,
    force_height_mm: float = 0.0,
    force_direction_xy: list[float] = [1.0, 0.0],
    min_safety_factor: float = 1.5,
) -> dict:
    """Does a freestanding object stand (COM inside base polygon) and
    resist tipping under a horizontal push at a height (moment balance)?
    Use the LOADED center of mass, not the empty part's; base polygon =
    actual ground-contact hull (feet, not full footprint), mm.
    """
    result = check_stability(
        mass_kg, tuple(com_xy), [tuple(p) for p in base_polygon_xy],
        force_n, force_height_mm, tuple(force_direction_xy), min_safety_factor,
    )
    return {
        "stands_at_rest": result.stands_at_rest,
        "tips_under_load": result.tips_under_load,
        "safety_factor": result.safety_factor,
        "com_xy": result.com_xy,
        "tipping_edge": result.tipping_edge,
        "distance_to_tipping_edge_mm": result.distance_to_tipping_edge_mm,
        "message": result.message,
    }


@mcp.tool()
def thin_section_check(
    stl_path: str,
    region_a_box: list[float],
    region_b_box: list[float],
    z_heights: Optional[list[float]] = None,
    min_wall_mm: float = 3.0,
    max_probe_mm: float = 8.0,
    step_mm: float = 0.25,
) -> dict:
    """Thinnest surviving connection between two regions of a solid, via
    progressive 2D erosion at the probed z_heights (default 25/50/75% of
    Z extent). Region boxes are [minx,miny,maxx,maxy] mm and need only
    overlap the intended features. Not a full-3D minimum -- probe the Z
    that matters.
    """
    mesh = trimesh.load(stl_path, force="mesh")
    result = check_thin_section(
        mesh, region_a_box, region_b_box, z_heights, min_wall_mm, max_probe_mm, step_mm
    )
    return {
        "passed": result.passed,
        "min_thickness_mm": result.min_thickness_mm,
        "min_thickness_z": result.min_thickness_z,
        "min_wall_mm": result.min_wall_mm,
        "per_z_thickness_mm": result.per_z_thickness_mm,
        "message": result.message,
    }


@mcp.tool()
def keepout_plane_check(
    stl_path: str,
    plane_point: list[float],
    plane_normal: list[float],
    tolerance_mm: float = 0.01,
) -> dict:
    """Does any vertex cross a keep-out plane (e.g. behind the wall-mount
    face)? plane_normal points toward the ALLOWED side; violations beyond
    tolerance_mm fail, with worst vertex reported.
    """
    mesh = trimesh.load(stl_path, force="mesh")
    result = check_keepout_plane(mesh, plane_point, plane_normal, tolerance_mm)
    return {
        "passed": result.passed,
        "worst_violation_mm": result.worst_violation_mm,
        "worst_vertex": result.worst_vertex,
        "plane_point": result.plane_point,
        "plane_normal": result.plane_normal,
        "message": result.message,
    }


@mcp.tool()
def drop_fit_check(
    fixed_stl_path: str,
    object_extents: list[float],
    axis: list[float],
    start_position: list[float],
    search_bound_mm: float,
    required_reach_mm: Optional[float] = None,
    steps: int = 60,
    min_penetration_volume_mm3: float = 0.5,
) -> dict:
    """How deep can a rigid box (object_extents, mm -- size it to the
    LARGEST rigid feature that must enter, e.g. a plug's overmold, not the
    cable) travel along axis into a cavity before jamming, and is the
    approach clear? start_position = box center, fully clear; search up to
    search_bound_mm; passes if reach >= required_reach_mm (when given).
    """
    fixed_mesh = trimesh.load(fixed_stl_path, force="mesh")
    result = check_drop_fit(
        fixed_mesh, object_extents, axis, start_position, search_bound_mm,
        required_reach_mm, steps, min_penetration_volume_mm3,
    )
    return {
        "deepest_offset_mm": result.deepest_offset_mm,
        "approach_clear": result.approach_clear,
        "required_reach_mm": result.required_reach_mm,
        "passed": result.passed,
        "resting_center": result.resting_center,
        "search_bound_reached": result.search_bound_reached,
        "message": result.message,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
