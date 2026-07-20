"""
Measures the thinnest surviving connection between two named regions of a
solid, at one or more Z heights, via progressive erosion -- a deterministic
answer to "is feature A solidly connected to feature B, and how thick is
the narrowest point of that connection," which had been hand-rolled in
Shapely twice already on real designs (a grid tile's flimsy half-thickness
boundary bars; a broom holder's funnel/plate junction neck).

Algorithm: cross-section the mesh at a given Z (`mesh.section()`, which
needs `networkx` -- see the project's known trap), convert to 2D shapely
polygons, then progressively erode (`polygon.buffer(-t)`) for increasing
t. The largest t at which some single connected remaining piece still
touches BOTH region boxes is the erosion depth at which the connection is
still intact; eroding from both sides of a wall disconnects it once t
reaches half the wall's true thickness, so thinnest-connection ~= 2*t at
that boundary.

This is a deliberately approximate, 2D-slice model, the same category as
strength_check's beam theory and stability_check's moment balance: it
reports the thinnest cross-section AT THE PROBED Z HEIGHTS ONLY, not a
true 3D minimum over all heights and directions. Probe the Z heights that
actually matter for the feature being checked.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
from shapely.affinity import affine_transform
from shapely.geometry import box as shapely_box
from shapely.ops import unary_union


@dataclass
class ThinSectionResult:
    passed: bool
    min_thickness_mm: Optional[float]
    min_thickness_z: Optional[float]
    min_wall_mm: float
    per_z_thickness_mm: Dict[float, float]
    message: str


def section_regions(mesh, z):
    """Cross-section polygons at height z, in GLOBAL XY (transform applied).
    Public: also used by scripts/checks.py `inspect` to derive probe boxes."""
    section = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if section is None:
        return []
    planar, transform = section.to_2D()
    polys = list(planar.polygons_full)
    if not polys:
        return []
    a, b = transform[0, 0], transform[0, 1]
    d, e = transform[1, 0], transform[1, 1]
    xoff, yoff = transform[0, 3], transform[1, 3]
    return [affine_transform(q, [a, b, d, e, xoff, yoff]) for q in polys]


def _thickness_at_z(mesh, box_a, box_b, z, max_probe_mm, step_mm):
    """Erosion-based thickness estimate of the A-B connection at height z.
    Returns None if the mesh has no cross-section at z at all; 0.0 if the
    cross-section exists but the two boxes aren't even connected before any
    erosion."""
    section = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if section is None:
        return None
    planar, transform = section.to_2D()
    polys = planar.polygons_full
    if not polys:
        return None
    merged = unary_union(list(polys))
    # to_2D() returns polygons in a LOCAL 2D frame, not global XY -- `transform`
    # maps local (x,y,0) back to global (X,Y,z). Region boxes are given in
    # global coordinates, so the merged cross-section must be remapped into
    # global XY before intersecting with them (verified against a
    # deliberately off-center box: local polygon bounds and global mesh
    # bounds disagreed until this transform was applied).
    a, b = transform[0, 0], transform[0, 1]
    d, e = transform[1, 0], transform[1, 1]
    xoff, yoff = transform[0, 3], transform[1, 3]
    merged = affine_transform(merged, [a, b, d, e, xoff, yoff])

    def connected_at(t):
        eroded = merged.buffer(-t) if t > 0 else merged
        if eroded.is_empty:
            return False
        parts = list(eroded.geoms) if eroded.geom_type == "MultiPolygon" else [eroded]
        return any(p.intersects(box_a) and p.intersects(box_b) for p in parts)

    if not connected_at(0.0):
        return 0.0  # not even connected before any erosion

    last_connected_t = 0.0
    t = step_mm
    while t <= max_probe_mm:
        if connected_at(t):
            last_connected_t = t
            t += step_mm
        else:
            break
    return 2.0 * last_connected_t


def check_thin_section(
    mesh,
    region_a_box,
    region_b_box,
    z_heights=None,
    min_wall_mm: float = 3.0,
    max_probe_mm: float = 8.0,
    step_mm: float = 0.25,
) -> ThinSectionResult:
    """
    mesh: trimesh mesh containing both features.
    region_a_box, region_b_box: [minx, miny, maxx, maxy] 2D boxes (mm)
        marking the two features whose connection is being measured (e.g.
        a zone inside the funnel wall, and a zone inside the mounting
        plate). These only need to overlap the actual feature enough to be
        unambiguous -- they don't need to be exact.
    z_heights: list of Z values (mm) to probe. Default: 3 slices at 25%,
        50%, 75% of the mesh's own Z extent.
    min_wall_mm: minimum acceptable thinnest-connection thickness (mm).
    max_probe_mm: largest erosion distance tried per side (mm) -- limits
        the search; raise if a real wall might be thicker than
        2*max_probe_mm.
    step_mm: erosion step size (mm) -- smaller is more precise, slower.
    """
    bounds = mesh.bounds
    zmin, zmax = float(bounds[0][2]), float(bounds[1][2])
    if z_heights is None:
        z_heights = [zmin + f * (zmax - zmin) for f in (0.25, 0.5, 0.75)]

    box_a = shapely_box(*region_a_box)
    box_b = shapely_box(*region_b_box)

    per_z: Dict[float, float] = {}
    for z in z_heights:
        t = _thickness_at_z(mesh, box_a, box_b, z, max_probe_mm, step_mm)
        if t is not None:
            per_z[float(z)] = t

    if not per_z:
        return ThinSectionResult(
            passed=False,
            min_thickness_mm=None,
            min_thickness_z=None,
            min_wall_mm=min_wall_mm,
            per_z_thickness_mm={},
            message=(
                "No cross-section at any probed Z intersected the mesh at all "
                "-- check that z_heights fall within the mesh's Z extent "
                f"({zmin:.2f}..{zmax:.2f}mm)."
            ),
        )

    min_z = min(per_z, key=per_z.get)
    min_t = per_z[min_z]
    passed = min_t >= min_wall_mm

    if min_t == 0.0:
        message = (
            f"DISCONNECTED at z={min_z:.2f}mm: region_a_box and region_b_box "
            "are not even touching before any erosion -- either the boxes "
            "don't mark the intended features, or the features genuinely "
            "aren't connected at this Z."
        )
    elif passed:
        message = (
            f"OK: min ~{min_t:.2f}mm at z={min_z:.2f} (req {min_wall_mm}); "
            f"per-z { {round(k,2): round(v,2) for k,v in per_z.items()} }"
        )
    else:
        message = (
            f"THIN SECTION: thinnest connection ~{min_t:.2f}mm at "
            f"z={min_z:.2f}mm falls below the {min_wall_mm}mm minimum. "
            f"Per-Z thickness: { {round(k,2): round(v,2) for k,v in per_z.items()} }. "
            "This is an erosion-based ESTIMATE bounded by max_probe_mm/step_mm "
            "resolution, not an exact figure -- treat it as a strong signal to "
            "thicken the connecting material, not a precise measurement."
        )

    return ThinSectionResult(
        passed=passed,
        min_thickness_mm=min_t,
        min_thickness_z=min_z,
        min_wall_mm=min_wall_mm,
        per_z_thickness_mm=per_z,
        message=message,
    )
