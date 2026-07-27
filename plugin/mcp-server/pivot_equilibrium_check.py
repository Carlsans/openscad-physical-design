"""
Given a rigid body that hangs from a pivot (a point + an axis it's free to
rotate about -- a round rod in a loose socket, a hinge, a knife-edge that's
already seated), finds the rotation angle where gravity brings the body's
own center of gravity to rest directly "below" the pivot -- and, if a fixed
neighboring part is given, how much of that rotation is actually reachable
before the body collides with it.

WHY THIS EXISTS: a real espresso-scale redesign added a joint whose tenon
is a plain round rod inside a rectangular pocket -- nothing in that
mechanism constrains rotation about the rod's own axis, so the bracket
hanging from it is free to swing under gravity, independent of whatever
orientation the rigid part it's plugged into (a beam) happens to sit in.
Finding the real hanging angle took several rounds of hand-rolled
Rodrigues-rotation math and ad hoc collision sweeps against a specific
beam mesh; this packages that into a reusable check. It also generalizes
past this one project: any hinge/pivot connection (a lid on a piano hinge,
a flap on a living hinge, a counterweight on an arm) has the same shape of
question -- where does gravity settle it, and is that position physically
reachable given whatever else is nearby.

WHAT THIS DOES NOT DO: it only ever rotates about ONE given axis (it does
not discover pivot axes on its own -- the caller supplies pivot_point and
pivot_axis, e.g. from a known hinge/rod feature's own geometry) and it
treats the hanging body as uniform-density (mesh.center_mass, matching
every other mass/CG computation already used throughout this project's
own checks and design files). If the real assembly has an obstacle the
caller doesn't pass in as fixed_mesh, this cannot know about it -- same
honest-scope caveat as every other check here.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import trimesh

from assembly_motion_check import _intersection_volume


@dataclass
class PivotEquilibriumResult:
    free_equilibrium_deg: float
    reachable: bool
    collision_at_equilibrium_mm3: Optional[float]
    constrained_equilibrium_deg: float
    message: str


def _rotation_matrix_about(pivot_point, axis_unit, angle_deg):
    return trimesh.transformations.rotation_matrix(
        np.radians(angle_deg), axis_unit, point=pivot_point
    )


def check_pivot_equilibrium(
    hanging_mesh: trimesh.Trimesh,
    pivot_point,
    pivot_axis,
    gravity_dir=(0.0, 0.0, -1.0),
    fixed_mesh: Optional[trimesh.Trimesh] = None,
    steps: int = 181,
    min_penetration_volume_mm3: float = 0.5,
) -> PivotEquilibriumResult:
    """
    hanging_mesh: the rigid body that pivots, given at its CURRENT (rotation
        = 0deg) pose -- e.g. however it's rigidly attached to the mating
        part right now, before considering gravity.
    pivot_point, pivot_axis: a point on the pivot's rotation axis, and the
        axis direction (any nonzero vector; normalized internally). For a
        round rod/hinge, this is the rod's own centerline.
    gravity_dir: unit-ish vector pointing the way gravity pulls (default
        -Z, i.e. Z-up world convention -- pass a different vector if the
        model's own Z isn't gravity-aligned in its exported frame).
    fixed_mesh: an optional neighboring part to check the swing against.
        If given, the free equilibrium angle is tested for collision, and
        if it collides, the swing is scanned from 0 toward that angle to
        find the last collision-free angle (a real mechanical stop, not a
        force balance).
    steps: samples used when scanning for a mechanical stop (only spent if
        the free equilibrium angle collides).
    min_penetration_volume_mm3: same touching-vs-colliding threshold used
        throughout this project's other checks (assembly_motion_check,
        drop_fit_check) -- below this, contact counts as flush touching,
        not a real block.
    """
    pivot_point = np.asarray(pivot_point, dtype=float)
    axis = np.asarray(pivot_axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    g = np.asarray(gravity_dir, dtype=float)
    g = g / np.linalg.norm(g)

    cg = np.asarray(hanging_mesh.center_mass, dtype=float)
    offset = cg - pivot_point
    offset_perp = offset - np.dot(offset, axis) * axis
    g_perp = g - np.dot(g, axis) * axis

    if np.linalg.norm(offset_perp) < 1e-9 or np.linalg.norm(g_perp) < 1e-9:
        return PivotEquilibriumResult(
            free_equilibrium_deg=0.0,
            reachable=True,
            collision_at_equilibrium_mm3=None,
            constrained_equilibrium_deg=0.0,
            message=(
                "CG lies on the pivot axis, or gravity is parallel to it -- "
                "no rotation about this axis changes the CG's height, so "
                "there is no meaningful gravity equilibrium to find here."
            ),
        )

    offset_perp_unit = offset_perp / np.linalg.norm(offset_perp)
    g_perp_unit = g_perp / np.linalg.norm(g_perp)
    cos_a = float(np.clip(np.dot(offset_perp_unit, g_perp_unit), -1.0, 1.0))
    sin_a = float(np.dot(np.cross(offset_perp_unit, g_perp_unit), axis))
    angle_deg = float(np.degrees(np.arctan2(sin_a, cos_a)))

    if fixed_mesh is None:
        return PivotEquilibriumResult(
            free_equilibrium_deg=angle_deg,
            reachable=True,
            collision_at_equilibrium_mm3=None,
            constrained_equilibrium_deg=angle_deg,
            message=(
                f"free-hang equilibrium at {angle_deg:.2f}deg about the given "
                f"pivot axis (no fixed_mesh given, so collision wasn't checked "
                f"-- this angle isn't confirmed reachable)."
            ),
        )

    def moved(a):
        M = _rotation_matrix_about(pivot_point, axis, a)
        m = hanging_mesh.copy()
        m.apply_transform(M)
        return m

    collision_at_free = _intersection_volume(fixed_mesh, moved(angle_deg))
    if collision_at_free <= min_penetration_volume_mm3:
        return PivotEquilibriumResult(
            free_equilibrium_deg=angle_deg,
            reachable=True,
            collision_at_equilibrium_mm3=collision_at_free,
            constrained_equilibrium_deg=angle_deg,
            message=(
                f"free-hang equilibrium at {angle_deg:.2f}deg is reachable -- "
                f"{collision_at_free:.3f}mm^3 at that pose, at/below the "
                f"{min_penetration_volume_mm3}mm^3 threshold."
            ),
        )

    ts = np.linspace(0.0, angle_deg, steps)
    last_clear = None
    for t in ts:
        v = _intersection_volume(fixed_mesh, moved(t))
        if v <= min_penetration_volume_mm3:
            last_clear = float(t)
        else:
            break

    if last_clear is None:
        # not even the STARTING pose (0deg, before any pivot rotation) is
        # clear of fixed_mesh -- this isn't a mechanical stop reached partway
        # through the swing, it's a pre-existing collision independent of
        # the pivot question entirely (e.g. two parts that already overlap
        # at the given input pose, for an unrelated reason).
        collision_at_zero = _intersection_volume(fixed_mesh, moved(0.0))
        return PivotEquilibriumResult(
            free_equilibrium_deg=angle_deg,
            reachable=False,
            collision_at_equilibrium_mm3=collision_at_free,
            constrained_equilibrium_deg=0.0,
            message=(
                f"free-hang equilibrium ({angle_deg:.2f}deg) is NOT reachable, "
                f"AND the starting pose (0deg, before any pivot rotation is "
                f"even applied) already collides with fixed_mesh by "
                f"{collision_at_zero:.3f}mm^3 -- this isn't a mechanical stop "
                f"reached partway through the swing, it's a pre-existing "
                f"collision unrelated to this pivot question. Fix whatever "
                f"positions hanging_mesh and fixed_mesh relative to each "
                f"other before asking where gravity settles the swing."
            ),
        )

    return PivotEquilibriumResult(
        free_equilibrium_deg=angle_deg,
        reachable=False,
        collision_at_equilibrium_mm3=collision_at_free,
        constrained_equilibrium_deg=last_clear,
        message=(
            f"free-hang equilibrium ({angle_deg:.2f}deg) is NOT reachable -- "
            f"{collision_at_free:.3f}mm^3 collision with fixed_mesh there. "
            f"Scanned 0..{angle_deg:.2f}deg and found a real mechanical stop "
            f"at ~{last_clear:.2f}deg -- this is where the mechanism actually "
            f"comes to rest (jammed against fixed_mesh), not the pure force "
            f"balance. If a real print/photo shows it swinging further than "
            f"this, the geometry being tested here likely differs from what "
            f"was actually printed (stale STL export, different iteration) --"
            f" that gap is worth chasing down, not overridden by eye."
        ),
    )
