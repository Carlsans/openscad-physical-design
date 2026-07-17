"""
Checks whether one rigid part can be moved along a candidate straight-line
axis into its final assembled position relative to a second, fixed part,
without ever colliding with it.

This is a deterministic answer to the question this project's grid-tile
design got wrong twice by hand: "does this connector's undercut resist the
axis I'm trying to assemble it along?" A shape with an undercut relative to
axis A (something wider further along A than at its own entrance) will
always collide partway through a straight-line approach along A. The same
shape, if it doesn't vary at all along a DIFFERENT axis B, can be approached
along B with zero collisions and zero required material flex.

`moving_mesh` must be given in its FINAL, fully-seated pose (offset=0 along
`axis`). The check samples offsets from `start_offset` down to `end_offset`
(usually 0) and reports the first offset, if any, at which the translated
moving_mesh collides with the stationary fixed_mesh with more than
`min_penetration_volume_mm3` of actual overlap.

WHY THE VOLUME THRESHOLD EXISTS (found on a real design, not added
speculatively): a whole-tile check on a modular tile with boundary walls
DESIGNED to touch a neighboring tile flush, with zero gap, reported a
"collision" right up until the final seated position -- trimesh/FCL's
binary in_collision check flags ANY overlap, including exact zero-volume
surface contact, the same as genuine interpenetration. Directly computing
the boolean intersection volume at that flagged offset came back as
0.0 (confirmed at several sample offsets along the path, including the
final position) -- the parts were only ever touching, never actually
occupying the same space. A binary collision flag alone cannot tell those
two situations apart; checking actual volume can.
"""

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import trimesh
import trimesh.collision


@dataclass
class AssemblyMotionResult:
    clear: bool
    axis: list
    start_offset: float
    end_offset: float
    steps_checked: int
    first_collision_offset: Optional[float]
    first_collision_volume_mm3: Optional[float]
    message: str


def check_assembly_motion(
    fixed_mesh: trimesh.Trimesh,
    moving_mesh: trimesh.Trimesh,
    axis,
    start_offset: float,
    end_offset: float = 0.0,
    steps: int = 50,
    min_penetration_volume_mm3: float = 0.5,
) -> AssemblyMotionResult:
    """
    fixed_mesh: the stationary part.
    moving_mesh: the part being moved, given already at its offset=0 (fully
        seated) pose -- the function translates a COPY of it by t * axis for
        t sampled between start_offset and end_offset.
    axis: any 3-vector; normalized internally. The direction moving_mesh
        travels as its offset decreases toward end_offset.
    start_offset: how far along `axis`, in the same units as the meshes
        (normally mm), moving_mesh starts from its final pose. Should place
        moving_mesh fully clear of fixed_mesh at the start of the check.
    end_offset: the final resting offset -- 0.0 means "moving_mesh's given
        pose is the fully-assembled position."
    steps: number of samples along the path. Higher catches thinner
        undercuts at the cost of more collision checks.
    min_penetration_volume_mm3: a binary collision flag at a sampled offset
        is only treated as a REAL problem if the actual intersection volume
        at that offset is at least this large. Below it, the flag is
        treated as touching contact (e.g. two tiles' boundary walls meeting
        flush by design) and the scan continues past it. Set to 0.0 to
        restore pure binary behavior if that's genuinely what's wanted.
    """
    axis_arr = np.asarray(axis, dtype=float)
    norm = np.linalg.norm(axis_arr)
    if norm == 0:
        raise ValueError("axis must be a nonzero vector")
    axis_arr = axis_arr / norm

    manager = trimesh.collision.CollisionManager()
    manager.add_object("fixed", fixed_mesh)

    offsets = np.linspace(start_offset, end_offset, steps)
    first_collision = None
    first_collision_volume = None
    for t in offsets:
        moved = moving_mesh.copy()
        moved.apply_translation(axis_arr * t)
        in_collision = manager.in_collision_single(moved)
        if not in_collision:
            continue
        volume = _intersection_volume(fixed_mesh, moved)
        if volume >= min_penetration_volume_mm3:
            first_collision = float(t)
            first_collision_volume = volume
            break
        # else: flagged by the binary check but negligible/zero actual
        # overlap -- touching contact, not a real collision; keep scanning.

    clear = first_collision is None
    if clear:
        message = (
            f"Path is clear across all {steps} sampled offsets from "
            f"{start_offset} to {end_offset} along axis {axis_arr.tolist()} "
            f"(any binary-collision flags seen along the way had less than "
            f"{min_penetration_volume_mm3}mm^3 of actual overlap -- treated "
            f"as touching contact, not a real collision)."
        )
    else:
        message = (
            f"Collision at offset={first_collision:.4f} along axis "
            f"{axis_arr.tolist()} -- {first_collision_volume:.3f}mm^3 of "
            f"actual overlap, above the {min_penetration_volume_mm3}mm^3 "
            f"threshold, so this is real interpenetration, not just "
            f"touching. This motion requires material flex or is not "
            f"assemblable along this axis. If genuine retention is wanted "
            f"here, keep the undercut, but assemble along a DIFFERENT axis "
            f"where the cross-section doesn't vary."
        )

    return AssemblyMotionResult(
        clear=clear,
        axis=axis_arr.tolist(),
        start_offset=start_offset,
        end_offset=end_offset,
        steps_checked=steps,
        first_collision_offset=first_collision,
        first_collision_volume_mm3=first_collision_volume,
        message=message,
    )


def _intersection_volume(mesh_a: trimesh.Trimesh, mesh_b: trimesh.Trimesh) -> float:
    """Actual overlap volume between two meshes, 0.0 if none/degenerate."""
    try:
        inter = trimesh.boolean.intersection([mesh_a, mesh_b])
    except Exception:
        return float("inf")  # boolean engine unavailable -- fail conservative, treat as a real collision
    if inter is None or len(inter.vertices) == 0:
        return 0.0
    vol = float(inter.volume)
    return vol if np.isfinite(vol) and vol > 0 else 0.0


def extrude_2d_to_mesh(polygon, height: float, z0: float = 0.0) -> trimesh.Trimesh:
    """Extrude a shapely Polygon straight up by `height`, base at z0."""
    mesh = trimesh.creation.extrude_polygon(polygon, height=height)
    if z0 != 0.0:
        mesh.apply_translation([0, 0, z0])
    return mesh
