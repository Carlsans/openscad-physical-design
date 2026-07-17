"""
MCP stdio server exposing assembly_motion_check and strength_check --
the two verification tools this project's grid-tile design needed but
didn't have. Both tools take file paths to real STL exports (not raw
in-memory meshes), matching how a Claude session actually has this data
available after `openscad -o part.stl part.scad`.
"""

from typing import Literal, Optional

import trimesh
from mcp.server.fastmcp import FastMCP

from assembly_motion_check import check_assembly_motion
from strength_check import MATERIALS, check_beam_strength

mcp = FastMCP(
    name="physical-design-checks",
    instructions=(
        "Two checks for OpenSCAD/3D-printed physical designs, built to "
        "catch the two failure categories that slipped through mesh "
        "validation and slicer checks in real testing: (1) whether a "
        "multi-part assembly's connectors can actually be moved together "
        "without collision along a candidate axis, and (2) whether a given "
        "wall/connector cross-section is strong enough for a stated load. "
        "Neither replaces a real print test -- both narrow what needs "
        "testing physically."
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
) -> dict:
    """
    Check whether `moving_stl_path` can be moved in a straight line along
    `axis` from `start_offset_mm` to `end_offset_mm` (its final, fully
    seated position, matching the pose it's exported at) without ever
    colliding with `fixed_stl_path`.

    Use this BEFORE printing any multi-part/interlocking design where one
    part is meant to slide, drop, or press into another. A shape with an
    undercut relative to `axis` (something wider further along the axis
    than at its own entrance) will report a collision here -- that motion
    needs either material flex (rarely safe to assume for rigid FDM parts)
    or a different assembly axis where the cross-section doesn't vary.

    axis: a 3-vector, e.g. [1,0,0] for straight-in along X, [0,0,-1] to
        lower straight down in Z. Does not need to be normalized.
    start_offset_mm: how far along axis the moving part starts, in mm,
        relative to its final pose. Should place it fully clear of the
        fixed part at the start of the check (e.g. -10 to approach from
        10mm away along the given axis).
    end_offset_mm: the final resting offset -- almost always 0.0.
    steps: number of samples along the path checked for collision. Higher
        catches thinner undercuts at the cost of more collision checks.
    """
    fixed_mesh = trimesh.load(fixed_stl_path, force="mesh")
    moving_mesh = trimesh.load(moving_stl_path, force="mesh")
    result = check_assembly_motion(
        fixed_mesh, moving_mesh, axis, start_offset_mm, end_offset_mm, steps
    )
    return {
        "clear": result.clear,
        "axis": result.axis,
        "start_offset_mm": result.start_offset,
        "end_offset_mm": result.end_offset,
        "steps_checked": result.steps_checked,
        "first_collision_offset_mm": result.first_collision_offset,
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
    """
    Estimate whether a rectangular cross-section (a bar, wall, or
    connector) survives a stated load without exceeding the material's
    (FDM-derated) flexural strength, using basic beam theory. Use this
    BEFORE assuming a fix that thins a wall (e.g. to avoid double-covering
    material at a seam) is free -- it may not be.

    This is a deliberately approximate, idealized-isotropic-beam model: it
    does not capture FDM-specific weaknesses like layer adhesion, infill
    pattern, or print orientation beyond a conservative flat 0.5x knockdown
    on published flexural strength. It narrows guesswork; it does not
    replace an actual handling test on a real print.

    width_mm: cross-section dimension PERPENDICULAR to the bending
        direction (e.g. the part's extrusion height, if pushed sideways).
    thickness_mm: cross-section dimension PARALLEL to the bending
        direction -- the one that matters most (stiffness scales with its
        cube). E.g. a boundary bar's thickness, if pressed sideways.
    span_mm: unsupported length between the two points holding the beam
        (e.g. distance between two connectors/junctions).
    load_n: the assumed load in newtons (1 kgf ~= 9.81N). State an explicit
        assumption (e.g. "a firm finger press, ~15N" or "a hung tool's
        weight, ~5N") rather than guessing at a universal default.
    support: "simply_supported" (held at both ends, load at center) or
        "cantilever" (fixed at one end, load at the free tip -- more severe
        for the same span/load).
    material: one of "PLA", "PETG", "ABS".
    min_safety_factor: required ratio of allowable stress to actual stress.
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


if __name__ == "__main__":
    mcp.run(transport="stdio")
