"""
Regression test built directly from a real mistake in this project's
15_leverage_wall_bracket.scad: the mounting plate's wall-contact face has
its normal along X (the plate's thickness direction), but the mounting
holes were drilled via `linear_extrude` along Z (the bracket's out-of-plane
depth) -- 90 degrees off, meaning a screw through them would exit the side
of the bracket and never reach the wall. The fixed version drills holes
along X instead, matching the wall-contact face's normal.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mount_orientation_check import check_mount_hole_orientation

# The mounting plate's wall-contact face is at x=0, facing -X -- its normal
# (up to sign, which the check ignores) is the X axis.
WALL_CONTACT_NORMAL = [1, 0, 0]


def test_v1_bracket_holes_drilled_through_the_wrong_axis_fails():
    """v1: holes cut via linear_extrude along Z (the bracket's depth) --
    90 degrees off the wall-contact face's X-axis normal."""
    result = check_mount_hole_orientation(
        mounting_face_normal=WALL_CONTACT_NORMAL,
        hole_axis=[0, 0, 1],  # as-drawn: extruded along Z
    )
    assert not result.aligned, (
        "Expected the v1 hole orientation to fail (this is the real mistake "
        f"found in the actual bracket) but it passed: {result.message}"
    )
    assert abs(result.angle_deg - 90.0) < 0.01


def test_v2_bracket_holes_drilled_through_the_correct_axis_passes():
    """v2 (fixed): holes drilled along X, matching the wall-contact face's
    own normal -- a fastener through them travels through the plate's
    thickness into the wall, as intended."""
    result = check_mount_hole_orientation(
        mounting_face_normal=WALL_CONTACT_NORMAL,
        hole_axis=[1, 0, 0],
    )
    assert result.aligned, f"Expected the fixed orientation to pass: {result.message}"
    assert result.angle_deg < 0.01


def test_anti_parallel_axis_still_counts_as_aligned():
    """Direction sign shouldn't matter -- a hole axis of [-1,0,0] runs
    through the exact same line as [1,0,0], just labeled the other way."""
    result = check_mount_hole_orientation(
        mounting_face_normal=WALL_CONTACT_NORMAL,
        hole_axis=[-1, 0, 0],
    )
    assert result.aligned, f"Anti-parallel axis should still be aligned: {result.message}"


def test_small_angle_within_tolerance_passes():
    result = check_mount_hole_orientation(
        mounting_face_normal=[1, 0, 0],
        hole_axis=[0.996, 0.09, 0],  # ~5.16 deg off... check boundary carefully below
        angle_tolerance_deg=6.0,
    )
    assert result.aligned
