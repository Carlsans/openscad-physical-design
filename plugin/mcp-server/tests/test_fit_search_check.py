"""
Regression tests for fit_search_check, built from a synthetic pocket+peg
fixture with a known ground-truth seat (not from OpenSCAD -- this check only
ever translates meshes, so plain trimesh primitives are enough and keep the
test fast/binary-independent).
"""

import os
import sys

import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fit_search_check import check_fit_search


def _plate_with_pocket():
    # 40x40x10 plate spanning x:[0,40] y:[0,40] z:[0,10], with a 10x10x6
    # pocket recessed into the top face, pocket occupying x:[12,22] y:[12,22]
    # z:[4,10] (i.e. 6mm deep from the top, centered at (17,17)).
    plate = trimesh.creation.box(extents=[40, 40, 10])
    plate.apply_translation([20, 20, 5])
    cutter = trimesh.creation.box(extents=[10, 10, 6.5])
    cutter.apply_translation([17, 17, 10 - 6.5 / 2 + 0.25])
    return trimesh.boolean.difference([plate, cutter])


def test_finds_known_pocket_seat():
    fixed = _plate_with_pocket()
    # an 8x8x4 peg, centered at its own local origin -- true seat translates
    # it to (17,17,z) with its floor resting on the pocket floor (z=4), so
    # its own center lands at z=6 (4 + half its own 4mm height).
    peg = trimesh.creation.box(extents=[8, 8, 4])
    true_offset = (17.0, 17.0, 6.0)

    # bounds deliberately NOT centered on the true answer, matching how this
    # is actually used (a rough eyeballed box, not the answer already known)
    result = check_fit_search(
        fixed, peg,
        bounds=[(8, 26), (8, 26), (2, 9)],
        steps=5, refine_passes=3, max_volume_mm3=0.5,
    )
    assert result.passed, result.message
    for actual, expected in zip(result.best_offset_mm, true_offset):
        assert abs(actual - expected) <= 1.5, result.message


def test_reports_failure_when_no_offset_fits():
    fixed = _plate_with_pocket()
    # a peg too big to ever fit the 10x10x6 pocket without residual overlap
    oversized_peg = trimesh.creation.box(extents=[16, 16, 4])
    result = check_fit_search(
        fixed, oversized_peg,
        bounds=[(8, 26), (8, 26), (2, 9)],
        steps=5, refine_passes=2, max_volume_mm3=0.5,
    )
    assert not result.passed
    assert result.best_volume_mm3 > 0.5
