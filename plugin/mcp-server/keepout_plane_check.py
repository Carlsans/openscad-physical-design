"""
Checks whether any part of a mesh crosses a stated keep-out plane -- e.g.
"no feature may project behind the wall-mounting plane" or "above the desk
surface." This is Interrogate answer #4 (Surroundings: what must this NOT
collide with) made into a runnable check; it had previously been verified
by manually reading mesh bounds, which doesn't catch a single offending
vertex the way an explicit signed-distance check does.

Plain numpy, no mesh sectioning or networkx needed: a vertex is on the
disallowed side of the plane if its signed distance from the plane (along
the plane's normal) is negative beyond `tolerance_mm`.
"""

from dataclasses import dataclass
from typing import List, Optional

import numpy as np


@dataclass
class KeepoutPlaneResult:
    passed: bool
    worst_violation_mm: float
    worst_vertex: Optional[List[float]]
    plane_point: List[float]
    plane_normal: List[float]
    message: str


def check_keepout_plane(mesh, plane_point, plane_normal, tolerance_mm: float = 0.01) -> KeepoutPlaneResult:
    """
    mesh: trimesh mesh to check.
    plane_point: [x, y, z] (mm) -- any point on the keep-out plane.
    plane_normal: [x, y, z] -- the ALLOWED side of the plane is the side
        plane_normal points toward. Anything on the opposite side by more
        than tolerance_mm fails.
    tolerance_mm: how far past the plane, on the disallowed side, counts as
        a real violation rather than floating-point/meshing noise.
    """
    p0 = np.asarray(plane_point, dtype=float)
    n = np.asarray(plane_normal, dtype=float)
    norm = np.linalg.norm(n)
    if norm == 0:
        raise ValueError("plane_normal must be a nonzero vector")
    n = n / norm

    verts = mesh.vertices
    signed_dist = (verts - p0) @ n

    min_dist = float(signed_dist.min())
    worst_idx = int(signed_dist.argmin())

    passed = min_dist >= -tolerance_mm
    worst_violation = max(0.0, -min_dist)

    if passed:
        message = (
            f"OK: worst vertex is {min_dist:.3f}mm on the allowed side of the "
            f"keep-out plane (tolerance {tolerance_mm}mm)."
        )
    else:
        message = (
            f"KEEPOUT VIOLATION: worst vertex is {worst_violation:.3f}mm past "
            f"the keep-out plane, on the disallowed side (tolerance "
            f"{tolerance_mm}mm). Pull the offending feature back behind "
            f"plane_point={p0.tolist()} along plane_normal={n.tolist()}."
        )

    return KeepoutPlaneResult(
        passed=passed,
        worst_violation_mm=worst_violation,
        worst_vertex=verts[worst_idx].tolist(),
        plane_point=p0.tolist(),
        plane_normal=n.tolist(),
        message=message,
    )
