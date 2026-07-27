"""
Regression tests for pivot_equilibrium_check, built from a synthetic
pendulum fixture with a known ground-truth angle (a uniform box offset
from the pivot settles with its center directly below the pivot -- pure
geometry, doesn't need OpenSCAD).
"""

import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pivot_equilibrium_check import check_pivot_equilibrium


def test_free_equilibrium_offset_mass():
    # a box centered at (10,0,0), pivoting about the Y axis through the
    # origin -- gravity (-Z) should settle it at 90deg (CG swings from
    # (10,0,0) to (0,0,-10), directly below the pivot).
    box = trimesh.creation.box(extents=[2, 2, 2])
    box.apply_translation([10, 0, 0])
    result = check_pivot_equilibrium(
        box, pivot_point=[0, 0, 0], pivot_axis=[0, 1, 0],
    )
    assert abs(result.free_equilibrium_deg - 90.0) < 0.5, result.message
    assert result.reachable


def test_cg_on_axis_has_no_equilibrium():
    # a box centered ON the pivot axis -- no rotation changes its CG height
    box = trimesh.creation.box(extents=[2, 2, 20])
    result = check_pivot_equilibrium(
        box, pivot_point=[0, 0, 0], pivot_axis=[0, 0, 1],
    )
    assert result.free_equilibrium_deg == 0.0
    assert "no meaningful gravity equilibrium" in result.message


def test_constrained_by_real_obstacle():
    # same pendulum as above, but a fixed obstacle sits directly in the
    # swing's path near the free-hang (90deg) end -- the mechanism should
    # stop well short of 90deg, at a real, reproducible angle.
    box = trimesh.creation.box(extents=[2, 2, 2])
    box.apply_translation([10, 0, 0])
    obstacle = trimesh.creation.box(extents=[3, 3, 3])
    obstacle.apply_translation([0, 0, -9])

    result = check_pivot_equilibrium(
        box, pivot_point=[0, 0, 0], pivot_axis=[0, 1, 0],
        fixed_mesh=obstacle, steps=361,
    )
    assert not result.reachable, result.message
    assert abs(result.free_equilibrium_deg - 90.0) < 0.5
    # the swinging box (half-extent 1) traces radius 10; it starts
    # touching the obstacle (half-extent 1.5, centered at z=-9, so spanning
    # z=-10.5..-7.5) once its own leading corner reaches that zone --
    # well short of the full 90deg swing, and reproducibly bounded.
    assert 0.0 < result.constrained_equilibrium_deg < 80.0, result.message
    assert result.collision_at_equilibrium_mm3 > 0.5


def test_preexisting_collision_at_zero_is_reported_distinctly():
    # a wide obstacle that overlaps the hanging box BOTH at its starting
    # pose (0deg, still at (10,0,0)) AND at the free-hang equilibrium pose
    # (90deg, swung to (0,0,-10)) -- this should be reported as a
    # pre-existing collision, not silently returned as
    # "constrained_equilibrium_deg=0.0" (which would misleadingly read as a
    # real, clean mechanical stop found partway through a scan).
    box = trimesh.creation.box(extents=[2, 2, 2])
    box.apply_translation([10, 0, 0])
    obstacle = trimesh.creation.box(extents=[25, 4, 25])
    obstacle.apply_translation([0, 0, -2])

    result = check_pivot_equilibrium(
        box, pivot_point=[0, 0, 0], pivot_axis=[0, 1, 0],
        fixed_mesh=obstacle,
    )
    assert not result.reachable
    assert result.constrained_equilibrium_deg == 0.0
    assert "pre-existing collision" in result.message


def test_reachable_free_equilibrium_reports_clean():
    box = trimesh.creation.box(extents=[2, 2, 2])
    box.apply_translation([10, 0, 0])
    # obstacle far away, never actually in the swing path
    obstacle = trimesh.creation.box(extents=[2, 2, 2])
    obstacle.apply_translation([100, 100, 100])

    result = check_pivot_equilibrium(
        box, pivot_point=[0, 0, 0], pivot_axis=[0, 1, 0],
        fixed_mesh=obstacle,
    )
    assert result.reachable
    assert abs(result.constrained_equilibrium_deg - 90.0) < 0.5
    assert result.collision_at_equilibrium_mm3 <= 0.5
