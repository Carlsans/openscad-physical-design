"""
MCP stdio server exposing seven verification tools this project needed but
didn't have, each built after a real design mistake (or a real measurement
gap) exposed something no other check caught: whether a multi-part assembly
can physically be moved together (assembly_motion_check), whether a
cross-section is strong enough for a stated load (strength_check), whether
a mounting hole's axis actually points where a fastener needs to go
(mount_orientation_check), whether a freestanding object tips over
(stability_check), how thick the narrowest surviving connection between two
features is (thin_section_check), whether any feature crosses a stated
keep-out plane (keepout_plane_check), and whether a rigid feature can
actually drop/slide into its resting position (drop_fit_check). STL-
consuming tools take file paths (matching how a Claude session actually has
this data available after `openscad -o part.stl part.scad`); tools whose
inputs are design intent rather than mesh geometry take plain numeric/
vector parameters instead.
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
        "Seven checks for OpenSCAD/3D-printed physical designs, each built "
        "after a real design mistake or a real measurement gap exposed "
        "something no other check caught: "
        "(1) whether a multi-part assembly's connectors can actually be "
        "moved together without collision along a candidate axis, (2) "
        "whether a given wall/connector cross-section is strong enough for "
        "a stated load, (3) whether a mounting hole's axis actually points "
        "where a fastener needs to travel (a real bracket had holes drilled "
        "90 degrees off, through the wrong face entirely), (4) whether "
        "a freestanding object tips over at rest or under a stated push, "
        "(5) how thick the narrowest surviving connection between two named "
        "features is (previously hand-rolled in Shapely twice), (6) whether "
        "any part of a mesh crosses a stated keep-out plane (previously "
        "verified by eyeballing mesh bounds), and (7) whether a rigid "
        "feature can actually drop/slide into its resting position without "
        "jamming, and how deep it really gets (previously a hand-computed "
        "resting position, once gotten wrong via the leading-edge-vs-center "
        "trap). None of these replace a real print test -- all seven narrow "
        "what needs testing physically."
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

    NOTE on touching contact: a binary collision flag alone can't tell
    "genuinely overlapping" apart from "two parts meant to touch flush,
    zero gap" (e.g. two tiles' boundary walls by design). This tool checks
    the actual intersection VOLUME at any flagged offset and only reports
    a real collision if it exceeds `min_penetration_volume_mm3` -- found
    necessary on a real design where a whole-tile check otherwise flagged
    a false positive at exactly the flush-touching seam.

    axis: a 3-vector, e.g. [1,0,0] for straight-in along X, [0,0,-1] to
        lower straight down in Z. Does not need to be normalized.
    start_offset_mm: how far along axis the moving part starts, in mm,
        relative to its final pose. Should place it fully clear of the
        fixed part at the start of the check (e.g. -10 to approach from
        10mm away along the given axis).
    end_offset_mm: the final resting offset -- almost always 0.0.
    steps: number of samples along the path checked for collision. Higher
        catches thinner undercuts at the cost of more collision checks.
    min_penetration_volume_mm3: minimum actual overlap volume to count a
        flagged offset as a real collision rather than touching contact.
        Set to 0.0 to restore pure binary collision behavior.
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


@mcp.tool()
def mount_orientation_check(
    mounting_face_normal: list[float],
    hole_axis: list[float],
    angle_tolerance_deg: float = 5.0,
) -> dict:
    """
    Check whether a mounting hole's axis actually runs through the
    thickness of the face it's meant to attach through -- catches a real
    mistake found in this project's own wall-bracket design, where the
    mounting holes were drilled through the bracket's DEPTH instead of
    through the mounting PLATE'S THICKNESS. A fastener through a hole
    oriented that way exits the side of the part and never reaches
    whatever the face is supposed to attach to (a wall, a drawer front, a
    panel) -- invisible to mesh validity, slicing, strength, and assembly
    motion checks alike, since none of them know what a hole is FOR.

    There is no way to infer "this is the mounting face" from geometry
    alone -- state the intent explicitly (which face contacts what, which
    direction the hole is drawn) and this checks the geometry actually
    matches it.

    mounting_face_normal: 3-vector, the outward normal of the face that
        contacts whatever the part attaches to.
    hole_axis: 3-vector, the direction the hole was actually drawn along
        (e.g. the axis given to `cylinder()`/the extrusion direction used
        to cut it) -- state this explicitly from the design, not something
        recovered by inspecting the mesh.
    angle_tolerance_deg: how far from parallel (or anti-parallel -- sign
        doesn't matter) the hole axis may be and still count as correct.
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
    """
    Check whether a freestanding object stays upright: first, whether its
    own center of mass even projects within its base footprint (does it
    stand on its own at all), and then, if a horizontal force is given,
    whether it tips over a base edge under that push (moment-balance
    approximation: overturning = force x height, restoring = weight x
    distance from center of mass to the tipping edge).

    Use this for anything not bolted down -- a stand, a riser, a box on
    feet -- BEFORE printing it, the same category of "obviously going to
    fail in a way no mesh/slicer check would catch" as mount_orientation_check.

    mass_kg: total mass (mesh volume x material density, or stated
        directly).
    com_xy: (x, y) center of mass projected to the ground plane (mm). For
        an added load (e.g. a phone resting in a stand), use the
        mass-weighted combined center of mass, not the empty stand's own.
    base_polygon_xy: convex hull of the ground-contact points (mm) -- the
        actual support base, which may be smaller than the object's full
        footprint (e.g. just the feet, not the whole underside).
    force_n: an applied horizontal force in newtons. 0 means "just check it
        stands on its own with no load."
    force_height_mm: height above the ground the force acts at (mm).
    force_direction_xy: horizontal direction of the push.
    min_safety_factor: required ratio of restoring to overturning moment.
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
    """
    Measure the thinnest surviving connection between two named regions of
    a solid (e.g. a funnel wall and the mounting plate it joins), at one or
    more Z heights, via progressive erosion. Use this instead of hand-
    rolling a Shapely erosion loop -- this exact measurement has been done
    by hand twice already on real designs (a grid tile's flimsy half-
    thickness boundary bars; a broom holder's funnel/plate junction neck).

    This is a 2D-slice estimate at the Z heights you probe, not a true 3D
    minimum over every height and direction -- probe the Z heights that
    actually matter for the feature in question.

    stl_path: path to the exported mesh (`openscad -o part.stl part.scad`).
    region_a_box, region_b_box: [minx, miny, maxx, maxy] (mm) marking the
        two features whose connection is being measured -- these only need
        to unambiguously overlap the real feature, not be pixel-exact.
    z_heights: Z values (mm) to probe. Default: 3 slices at 25/50/75% of
        the mesh's own Z extent.
    min_wall_mm: minimum acceptable thinnest-connection thickness (mm).
    max_probe_mm: largest erosion distance tried per side (mm) -- raise if
        a real wall might be thicker than 2*max_probe_mm.
    step_mm: erosion step size (mm) -- smaller is more precise, slower.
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
    """
    Check whether any part of a mesh crosses a stated keep-out plane -- e.g.
    "no feature may project behind the wall-mounting plane" or "above the
    desk surface." This is Interrogate answer #4 (Surroundings: what must
    this NOT collide with) made into a runnable check, instead of manually
    reading mesh bounds (which can miss a single offending vertex).

    stl_path: path to the exported mesh.
    plane_point: [x, y, z] (mm) -- any point on the keep-out plane.
    plane_normal: [x, y, z] -- the ALLOWED side of the plane is the side
        plane_normal points toward. Anything on the opposite side by more
        than tolerance_mm fails.
    tolerance_mm: how far past the plane, on the disallowed side, counts as
        a real violation rather than floating-point/meshing noise.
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
    """
    Check whether the largest RIGID feature that must pass through an
    opening (a connector, an end cap, a fastener head -- not the cable/
    handle/bolt shaft it's attached to) can actually drop/slide into its
    resting position without jamming, and report how deep it really gets.
    This is the cable-clip bug class (a closed loop sized to the bare cable
    that could never admit the cable's rigid connector) made into one
    automated check, instead of a hand-computed resting position -- a trap
    that's been gotten wrong by hand once already (using the object's
    CENTER instead of its LEADING FACE to judge whether it fits).

    Orchestrates existing checks rather than duplicating collision code:
    scans along `axis` for the first real collision (boolean intersection
    volume above `min_penetration_volume_mm3`), refines that jam point by
    bisection, then confirms the approach path is genuinely clear via
    assembly_motion_check.

    fixed_stl_path: path to the stationary cavity/body mesh.
    object_extents: [x, y, z] box size (mm) of the rigid feature to test.
    axis: 3-vector, direction of travel as the object descends/enters
        (need not be normalized).
    start_position: [x, y, z] -- the box's center position at the START of
        its travel, fully clear of the fixed mesh. The search only ever
        moves it FURTHER along `axis` from here.
    search_bound_mm: an upper bound (mm) on how far along `axis` to search
        -- must be far enough to reach past the object's true resting
        depth; a generous overshoot is fine and doesn't change the answer,
        only the search cost.
    required_reach_mm: if given, the minimum displacement (mm from
        start_position) the object must reach for `passed` to be True.
        None means "just report the deepest reach, no target."
    steps: sample count for the initial scan and the final approach-path
        confirmation.
    min_penetration_volume_mm3: minimum actual overlap volume to count a
        sampled position as a real collision rather than touching contact
        -- same convention and default as assembly_motion_check.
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
