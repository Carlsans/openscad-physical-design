"""
Finds the translation offset that best seats one part against another, when
that offset is too hard to derive symbolically to hand to assembly_motion_check
directly.

WHY THIS EXISTS: a real espresso-scale redesign added a keyhole/quick-release
joint (a T-head tenon sliding into a pocket cut at a 5-degree slope, in a beam
positioned by a print-orientation flip relative to a separate stand). Deriving
the exact mating offset by hand (rotation matrices through the slope, tracking
which local axis maps to which global one after the flip) took several manual
attempts and was still only an approximation -- the real answer came from
gridding candidate offsets and checking which one actually minimized real
intersection volume against the two REAL rendered meshes. That grid-search
was reusable rather than one-off: any joint whose transform is easier to
BOUND roughly (by eye, from the two parts' own dimensions) than to derive in
closed form -- a drafted taper, an angled slot, a snap-fit rib -- has the same
shape of problem. This packages that search instead of re-writing it ad hoc
each time.

NOT a substitute for assembly_motion_check: once you have a seated offset
(from here, or derived by hand), still run assembly_motion_check along the
real insertion axis to confirm the PATH there is collision-free, not just the
final pose -- a search here can find a pose that's only reachable by
clipping through material (see the espresso-scale joint: the blocking-bar
shelf that RETAINS the seated tenon also means a coordinate descent seeded
on the wrong side of it would report the pre-slide-in pose as "best" even
though sliding there from outside requires going around, not through, the
shelf -- use bounds that reflect the real physical approach, and sanity
check the result with a real motion check afterward).
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import trimesh

from assembly_motion_check import _intersection_volume


@dataclass
class FitSearchResult:
    best_offset_mm: list
    best_volume_mm3: float
    passed: bool
    evaluations: int
    message: str


def check_fit_search(
    fixed_mesh: trimesh.Trimesh,
    moving_mesh: trimesh.Trimesh,
    bounds,
    steps: int = 5,
    refine_passes: int = 2,
    max_volume_mm3: float = 0.5,
) -> FitSearchResult:
    """
    fixed_mesh: the stationary part.
    moving_mesh: the part being searched for a seat, given at offset (0,0,0)
        in whatever local frame its own bounds already share with fixed_mesh
        (render both from the same file/origin convention, same as any other
        check here -- this function only ever applies a translation, never a
        rotation, on top of that shared starting frame).
    bounds: [(dx_min,dx_max), (dy_min,dy_max), (dz_min,dz_max)] -- a coarse
        box you expect the real seat to fall inside, judged by eye from the
        two parts' own dimensions (doesn't need to be tight).
    steps: samples per axis per pass (steps^3 mesh-boolean evaluations per
        pass -- keep this small, it's the expensive part).
    refine_passes: after each pass, bounds shrink to +-1 grid cell around
        the best point found so far, then re-sample at the same steps
        density -- cheap coarse-to-fine, not a claim of global optimality.
    max_volume_mm3: best_volume_mm3 at or below this counts as passed
        (genuine flush/clear fit, same threshold spirit as
        assembly_motion_check's min_penetration_volume_mm3).
    """
    b = [list(axis) for axis in bounds]
    if len(b) != 3:
        raise ValueError("bounds must have exactly 3 (min,max) pairs, one per axis")

    best_offset = None
    best_volume = float("inf")
    evaluations = 0

    for _pass in range(max(1, refine_passes + 1)):
        xs = np.linspace(b[0][0], b[0][1], steps)
        ys = np.linspace(b[1][0], b[1][1], steps)
        zs = np.linspace(b[2][0], b[2][1], steps)
        pass_best_offset = None
        pass_best_volume = float("inf")
        for x in xs:
            for y in ys:
                for z in zs:
                    moved = moving_mesh.copy()
                    moved.apply_translation([x, y, z])
                    v = _intersection_volume(fixed_mesh, moved)
                    evaluations += 1
                    if v < pass_best_volume:
                        pass_best_volume = v
                        pass_best_offset = (float(x), float(y), float(z))
                    if v <= 0.0:
                        break
                if pass_best_volume <= 0.0:
                    break
            if pass_best_volume <= 0.0:
                break

        if pass_best_volume < best_volume:
            best_volume = pass_best_volume
            best_offset = pass_best_offset

        # narrow bounds to one grid cell around the best point for the next pass
        step_x = (b[0][1] - b[0][0]) / max(steps - 1, 1)
        step_y = (b[1][1] - b[1][0]) / max(steps - 1, 1)
        step_z = (b[2][1] - b[2][0]) / max(steps - 1, 1)
        bx, by, bz = pass_best_offset
        b = [
            [bx - step_x, bx + step_x],
            [by - step_y, by + step_y],
            [bz - step_z, bz + step_z],
        ]

    passed = best_volume <= max_volume_mm3
    if passed:
        message = (
            f"best fit at offset={list(round(c, 3) for c in best_offset)}mm, "
            f"{best_volume:.3f}mm^3 residual ({evaluations} evaluations) -- "
            f"at/below the {max_volume_mm3}mm^3 threshold, treat as a genuine "
            f"seat. Still confirm the APPROACH to this pose with a real "
            f"assembly_motion_check along the actual insertion axis -- this "
            f"search only ever found the destination, not whether a clear "
            f"path leads to it."
        )
    else:
        message = (
            f"best offset found={list(round(c, 3) for c in best_offset)}mm still "
            f"leaves {best_volume:.3f}mm^3 of real overlap ({evaluations} "
            f"evaluations), above the {max_volume_mm3}mm^3 threshold -- no "
            f"translation-only offset inside the given bounds seats these two "
            f"parts cleanly. Either the bounds don't contain the real seat, or "
            f"a rotation is also needed (this search never rotates), or the "
            f"two parts genuinely don't fit as drawn."
        )

    return FitSearchResult(
        best_offset_mm=list(best_offset),
        best_volume_mm3=best_volume,
        passed=passed,
        evaluations=evaluations,
        message=message,
    )
