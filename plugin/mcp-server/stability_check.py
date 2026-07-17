"""
Checks whether a free-standing object stays upright: both at rest (does its
own center of mass fall within its base footprint at all) and under a
stated horizontal push (does it tip over a base edge before the push force
gets large enough to matter). This is a different "common sense" category
from everything else in this toolkit -- mesh validity, printability,
assembly motion, and wall strength all say nothing about whether a
freestanding object (a phone stand, a riser, anything not bolted down)
simply falls over the first time it's touched or loaded off-center.

Uses a standard moment-balance approximation: an object pushed horizontally
tips about whichever base edge is "downstream" of the push once the
overturning moment (force x height of application) exceeds the restoring
moment (weight x horizontal distance from the center of mass to that edge).
This is the same category of idealized, approximate model as
strength_check's beam theory -- it doesn't replace actually standing the
real object up and pushing on it, but it catches an object that's
obviously going to fall over before it's ever printed.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
from shapely.geometry import Point, Polygon, LineString

GRAVITY_MM_S2 = 9810.0  # 9.81 m/s^2, expressed in mm/s^2 for unit consistency with mm-based geometry


@dataclass
class StabilityResult:
    stands_at_rest: bool
    tips_under_load: Optional[bool]
    safety_factor: Optional[float]
    com_xy: list
    tipping_edge: Optional[list]
    distance_to_tipping_edge_mm: Optional[float]
    message: str


def _tipping_edge(base_polygon: Polygon, force_dir_xy):
    """The base-polygon edge whose outward normal is most aligned with the
    push direction -- the edge the object rotates over when pushed that way."""
    coords = list(base_polygon.exterior.coords)[:-1]  # drop the repeated closing point
    centroid = np.array(base_polygon.centroid.coords[0])
    fd = np.asarray(force_dir_xy, dtype=float)
    fd = fd / np.linalg.norm(fd)

    best_edge = None
    best_score = -np.inf
    for i in range(len(coords)):
        p1 = np.array(coords[i])
        p2 = np.array(coords[(i + 1) % len(coords)])
        edge_vec = p2 - p1
        # outward normal: rotate edge vector -90deg, then check it points away from centroid
        normal = np.array([edge_vec[1], -edge_vec[0]])
        normal = normal / np.linalg.norm(normal)
        mid = (p1 + p2) / 2
        if np.dot(normal, mid - centroid) < 0:
            normal = -normal
        score = np.dot(normal, fd)
        if score > best_score:
            best_score = score
            best_edge = (p1.tolist(), p2.tolist())
    return best_edge


def check_stability(
    mass_kg: float,
    com_xy,
    base_polygon_xy,
    force_n: float = 0.0,
    force_height_mm: float = 0.0,
    force_direction_xy=(1.0, 0.0),
    min_safety_factor: float = 1.5,
) -> StabilityResult:
    """
    mass_kg: total mass of the object (compute from mesh volume x material
        density, or state directly).
    com_xy: (x, y) -- the object's center of mass, projected onto the
        ground plane (mm). For a uniform-density part this is
        mesh.center_mass[:2]; for a part with a known added load (e.g. a
        phone resting in a stand) combine COMs by mass-weighted average
        before calling this.
    base_polygon_xy: list of (x, y) points -- the convex hull of the
        object's ground-contact points (mm). This IS the support base; a
        COM outside this polygon means the object falls over with no
        force needed at all.
    force_n: an applied horizontal force (N), e.g. a hand pushing the
        object, or a phone/tablet leaning against a stand's cradle. 0 means
        "just check it stands on its own."
    force_height_mm: height above the ground the force is applied (mm).
    force_direction_xy: horizontal direction of the applied force.
    min_safety_factor: required ratio of restoring to overturning moment.
    """
    base_polygon = Polygon(base_polygon_xy)
    com_point = Point(com_xy)
    stands_at_rest = base_polygon.contains(com_point) or base_polygon.touches(com_point)

    if not stands_at_rest:
        return StabilityResult(
            stands_at_rest=False,
            tips_under_load=None,
            safety_factor=None,
            com_xy=list(com_xy),
            tipping_edge=None,
            distance_to_tipping_edge_mm=None,
            message=(
                "FALLS OVER AT REST: the center of mass does not even project "
                "within the base footprint -- this object tips over on its own, "
                "before any applied force. Widen the base or lower/recenter the "
                "center of mass."
            ),
        )

    if force_n <= 0:
        return StabilityResult(
            stands_at_rest=True,
            tips_under_load=False,
            safety_factor=None,
            com_xy=list(com_xy),
            tipping_edge=None,
            distance_to_tipping_edge_mm=None,
            message="Stands on its own (center of mass within the base footprint). No load was checked.",
        )

    edge = _tipping_edge(base_polygon, force_direction_xy)
    edge_line = LineString(edge)
    d_mm = edge_line.distance(com_point)

    weight_n = mass_kg * GRAVITY_MM_S2 / 1000.0  # mass_kg * (mm/s^2) -> convert to N: F=ma, mass in kg, accel in mm/s^2 gives mN; /1000 -> N
    restoring_moment = weight_n * d_mm
    overturning_moment = force_n * force_height_mm
    safety_factor = restoring_moment / overturning_moment if overturning_moment > 0 else float("inf")
    tips = safety_factor < min_safety_factor

    if not tips:
        message = (
            f"OK: restoring moment {restoring_moment:.0f} N*mm vs overturning "
            f"{overturning_moment:.0f} N*mm (safety factor {safety_factor:.2f}x, "
            f"{min_safety_factor}x required)."
        )
    else:
        message = (
            f"TIPS OVER: restoring moment {restoring_moment:.0f} N*mm is not enough "
            f"against overturning moment {overturning_moment:.0f} N*mm (only "
            f"{safety_factor:.2f}x, {min_safety_factor}x required). Widen the base "
            f"in the push direction, lower the center of mass, or reduce the "
            f"height/magnitude the load can be applied at."
        )

    return StabilityResult(
        stands_at_rest=True,
        tips_under_load=tips,
        safety_factor=safety_factor,
        com_xy=list(com_xy),
        tipping_edge=edge,
        distance_to_tipping_edge_mm=d_mm,
        message=message,
    )
