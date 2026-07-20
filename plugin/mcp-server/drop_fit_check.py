"""
Orchestrates the "can the real object's largest rigid feature actually get
in" question end-to-end -- the cable-clip bug class (a closed loop sized to
the bare cable that could never admit the cable's rigid connector) made
into one automated check, instead of a hand-computed resting position (the
leading-edge-vs-center trap: what matters is where the box's LEADING face
ends up, not its center, and that's been mis-reasoned-about by hand once
already).

Algorithm: build the moving body as a box (`trimesh.creation.box`), placed
at `start_position` -- a pose known to be fully clear of `fixed_mesh` -- and
scan displacements along `axis` (0 up to `search_bound_mm`) for the FIRST
one at which the box's boolean intersection volume with `fixed_mesh` rises
above `min_penetration_volume_mm3`, then binary-search between the last
clear sample and that first colliding one to refine the jam point.

A pure "search the whole range for the deepest still-clear point" design
was tried first and is wrong: collision along a real cavity's approach
axis is NOT globally monotonic -- a box pushed far enough past a funnel's
own solid body eventually clears it again on the far side (there's no more
material there at all), which a naive bisection over the full range
reports as "never collides, fits all the way," exactly backwards. Only the
FIRST clear-to-colliding transition, scanned in order from start_position,
is physically meaningful (the object cannot pass through solid material to
reach clear space beyond it) -- this was caught by testing against the
real funnel geometry, not assumed from the funnel's own "monotonic width"
docstring claim, which describes the cavity's WIDTH, not whether the
region below/past the whole part is also clear.

Then confirms the approach path from `start_position` to that jam point is
genuinely collision-free by calling `check_assembly_motion` -- reusing it
directly rather than duplicating collision code, exactly as it reuses
`assembly_motion_check._intersection_volume` for the scan itself.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import trimesh
import trimesh.collision

from assembly_motion_check import check_assembly_motion, _intersection_volume


@dataclass
class DropFitResult:
    deepest_offset_mm: float
    approach_clear: bool
    required_reach_mm: Optional[float]
    passed: Optional[bool]
    resting_center: list
    search_bound_reached: bool
    message: str


def _is_clear(manager, fixed_mesh, box, threshold):
    if not manager.in_collision_single(box):
        return True
    volume = _intersection_volume(fixed_mesh, box)
    return volume < threshold


def check_drop_fit(
    fixed_mesh: trimesh.Trimesh,
    object_extents,
    axis,
    start_position,
    search_bound_mm: float,
    required_reach_mm: Optional[float] = None,
    steps: int = 60,
    min_penetration_volume_mm3: float = 0.5,
    bisection_iters: int = 40,
) -> DropFitResult:
    """
    fixed_mesh: the stationary cavity/body mesh.
    object_extents: [x, y, z] box size (mm) -- the largest RIGID feature
        that must pass through the opening (measure the real connector,
        end cap, or fastener head -- not the cable/handle/bolt shaft it's
        attached to; a closed loop sized to the smaller part is a topology
        mistake, not a tolerance problem).
    axis: 3-vector, the direction of travel as the object descends/enters
        (need not be normalized).
    start_position: [x, y, z] -- the box's center position at the START of
        its travel, fully clear of fixed_mesh. The search only ever moves
        it FURTHER along `axis` from here.
    search_bound_mm: an upper bound (mm) on how far along `axis` to search
        for the deepest collision-free position -- must be far enough to
        reach past the object's true resting depth; a generous overshoot
        is fine and does not affect the found answer, only search cost.
    required_reach_mm: if given, the minimum displacement (mm along axis
        from start_position) the object must be able to reach for `passed`
        to be True. None means "just report the deepest reach, no target."
    steps: sample count for the final check_assembly_motion confirmation of
        the approach path (see that function for what it catches).
    min_penetration_volume_mm3: passed straight through to the
        intersection-volume collision check -- see check_assembly_motion
        for the touching-vs-colliding rationale.
    bisection_iters: number of bisection steps used to refine the deepest
        reach; 40 narrows any reasonable search_bound_mm to sub-micron
        precision.
    """
    axis_arr = np.asarray(axis, dtype=float)
    norm = np.linalg.norm(axis_arr)
    if norm == 0:
        raise ValueError("axis must be a nonzero vector")
    axis_arr = axis_arr / norm

    start_pos = np.asarray(start_position, dtype=float)
    box_template = trimesh.creation.box(extents=object_extents)

    def box_at(d):
        b = box_template.copy()
        b.apply_translation(start_pos + axis_arr * d)
        return b

    manager = trimesh.collision.CollisionManager()
    manager.add_object("fixed", fixed_mesh)

    if not _is_clear(manager, fixed_mesh, box_at(0.0), min_penetration_volume_mm3):
        # start_position itself isn't actually clear -- nowhere to search from.
        return DropFitResult(
            deepest_offset_mm=0.0,
            approach_clear=False,
            required_reach_mm=required_reach_mm,
            passed=False,
            resting_center=box_at(0.0).centroid.tolist(),
            search_bound_reached=False,
            message=(
                "start_position is not actually clear of fixed_mesh -- "
                "no valid search origin. Move start_position further along "
                "the approach direction before calling this."
            ),
        )

    # Linear scan, IN ORDER from start_position, for the first sample that
    # collides -- not a bisection over the whole range (see module
    # docstring for why that's wrong: collision is not globally monotonic).
    samples = np.linspace(0.0, float(search_bound_mm), max(steps, 2))
    last_clear = 0.0
    first_collision = None
    for d in samples[1:]:
        if _is_clear(manager, fixed_mesh, box_at(d), min_penetration_volume_mm3):
            last_clear = float(d)
        else:
            first_collision = float(d)
            break

    search_bound_reached = first_collision is None

    if search_bound_reached:
        deepest = float(search_bound_mm)
    else:
        # Bisect between the last confirmed-clear sample and the first
        # colliding one to refine the jam point.
        lo, hi = last_clear, first_collision
        for _ in range(bisection_iters):
            mid = (lo + hi) / 2.0
            if _is_clear(manager, fixed_mesh, box_at(mid), min_penetration_volume_mm3):
                lo = mid
            else:
                hi = mid
        deepest = lo

    resting_box = box_at(deepest)

    # Confirm the approach path is genuinely clear by reusing
    # check_assembly_motion directly: treat resting_box as moving_mesh at
    # ITS OWN offset=0 pose, translated by axis_arr * t for t sweeping from
    # -deepest (== start_position) up to 0 (== resting_box's own pose).
    motion = check_assembly_motion(
        fixed_mesh,
        resting_box,
        axis=axis_arr.tolist(),
        start_offset=-deepest,
        end_offset=0.0,
        steps=steps,
        min_penetration_volume_mm3=min_penetration_volume_mm3,
    )
    approach_clear = motion.clear

    passed = None
    if required_reach_mm is not None:
        passed = approach_clear and (deepest >= required_reach_mm)

    if search_bound_reached:
        note = (
            f"never collided within the {search_bound_mm}mm search bound -- "
            "raise search_bound_mm if a deeper reach matters, or this may "
            "simply mean the object fits all the way."
        )
    else:
        note = f"jammed at displacement {deepest:.3f}mm along axis."

    if passed is None:
        target_note = "no required_reach_mm given."
    elif passed:
        target_note = f"meets the required {required_reach_mm}mm reach."
    else:
        target_note = f"falls short of the required {required_reach_mm}mm reach."

    if approach_clear and passed is not False:
        # terse on the good path; keep the embedded motion detail for failures
        message = (
            f"reach {deepest:.3f}mm along {axis_arr.tolist()} ({note}); "
            f"approach clear; {target_note}"
        )
    else:
        message = (
            f"Deepest collision-free reach: {deepest:.3f}mm along axis "
            f"{axis_arr.tolist()} from start_position ({note}). Approach path "
            f"{'is' if approach_clear else 'is NOT'} clear "
            f"({motion.message}). {target_note}"
        )

    return DropFitResult(
        deepest_offset_mm=float(deepest),
        approach_clear=approach_clear,
        required_reach_mm=required_reach_mm,
        passed=passed,
        resting_center=resting_box.centroid.tolist(),
        search_bound_reached=search_bound_reached,
        message=message,
    )
