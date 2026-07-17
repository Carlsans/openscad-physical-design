"""
Regression tests built directly from the real geometry in this project's
14_modular_grid_tiles.scad history:

- v1 (bulb-on-a-neck "puzzle tab"): physically failed to assemble when
  pressed straight in (X). check_assembly_motion must report a collision.
- v3 (trapezoid dovetail, Z-invariant extrusion): assembles by lowering
  straight down (Z). check_assembly_motion must report the path is clear.

If either of these ever flips, the tool itself is broken -- these are known
ground truth, not guesses.
"""

import numpy as np
import shapely.geometry
import trimesh
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assembly_motion_check import check_assembly_motion, extrude_2d_to_mesh

TOL = 0.15
HEIGHT = 5.0


def _block_with_cavity(cavity_polygon, block_w=20.0, block_h=20.0, height=HEIGHT):
    """A rectangular block with `cavity_polygon` subtracted -- the female tile."""
    block = shapely.geometry.box(-block_w / 2, -block_h / 2, block_w / 2, block_h / 2)
    female_2d = block.difference(cavity_polygon)
    return extrude_2d_to_mesh(female_2d, height)


def test_v1_bulb_undercut_collides_on_straight_x_push():
    """v1's bulb-on-a-neck tab: real print confirmed this could not be
    pressed together. The bulb (wider than the neck) is an undercut
    relative to X -- straight insertion must collide before reaching the
    seated position."""
    neck_w, tab_len, bulb_d = 1.4, 2.6, 2.6

    def bulb_tab_polygon():
        neck = shapely.geometry.box(0, -neck_w / 2, tab_len, neck_w / 2)
        bulb = shapely.geometry.Point(tab_len, 0).buffer(bulb_d / 2, resolution=32)
        return neck.union(bulb)

    male_2d = bulb_tab_polygon()
    female_cavity_2d = male_2d.buffer(TOL, resolution=32, join_style=1)

    fixed_mesh = _block_with_cavity(female_cavity_2d)
    moving_mesh = extrude_2d_to_mesh(male_2d, HEIGHT)

    result = check_assembly_motion(
        fixed_mesh, moving_mesh, axis=[1, 0, 0], start_offset=-10.0, end_offset=0.0, steps=80
    )

    assert not result.clear, (
        "Expected a collision (this is the geometry that failed to assemble "
        "in real life) but check_assembly_motion reported the path clear -- "
        "the tool itself is wrong."
    )


def test_v3_trapezoid_dovetail_clear_on_straight_z_drop():
    """v3's trapezoid tenon: same category of undercut as v1 (narrow at the
    seam, wide at the tip), but extruded with zero variation along Z --
    lowering straight down must be collision-free."""
    tab_len, tab_w_base, tab_w_tip = 4.5, 1.6, 3.0

    def trapezoid_polygon():
        return shapely.geometry.Polygon([
            (0, -tab_w_base / 2),
            (0, tab_w_base / 2),
            (tab_len, tab_w_tip / 2),
            (tab_len, -tab_w_tip / 2),
        ])

    male_2d = trapezoid_polygon()
    female_cavity_2d = male_2d.buffer(TOL, resolution=32, join_style=1)

    # Through-hole: cavity cut through the block's full height (Z-invariant).
    fixed_mesh = _block_with_cavity(female_cavity_2d)
    moving_mesh = extrude_2d_to_mesh(male_2d, HEIGHT)

    # Start well above the block (clear in Z), drop straight down to seated (offset=0).
    result = check_assembly_motion(
        fixed_mesh, moving_mesh, axis=[0, 0, -1], start_offset=-30.0, end_offset=0.0, steps=80
    )

    assert result.clear, (
        "Expected a clear Z-drop path (this is the geometry that DID "
        f"assemble in real life) but check_assembly_motion reported a "
        f"collision: {result.message}"
    )


def test_v3_trapezoid_dovetail_collides_on_straight_x_push():
    """Sanity check on the test fixtures themselves: the SAME v3 trapezoid,
    if pushed straight in along X instead of dropped along Z, should still
    collide -- confirming the earlier v1-style failure mode is still there
    for this shape, and it's specifically the Z-axis choice that avoids it."""
    tab_len, tab_w_base, tab_w_tip = 4.5, 1.6, 3.0

    def trapezoid_polygon():
        return shapely.geometry.Polygon([
            (0, -tab_w_base / 2),
            (0, tab_w_base / 2),
            (tab_len, tab_w_tip / 2),
            (tab_len, -tab_w_tip / 2),
        ])

    male_2d = trapezoid_polygon()
    female_cavity_2d = male_2d.buffer(TOL, resolution=32, join_style=1)

    fixed_mesh = _block_with_cavity(female_cavity_2d)
    moving_mesh = extrude_2d_to_mesh(male_2d, HEIGHT)

    result = check_assembly_motion(
        fixed_mesh, moving_mesh, axis=[1, 0, 0], start_offset=-10.0, end_offset=0.0, steps=80
    )

    assert not result.clear, (
        "The trapezoid is an undercut relative to X by construction -- a "
        "straight X push should collide regardless of the Z-axis result."
    )


def test_flush_touching_contact_is_not_a_real_collision():
    """Regression for a real false positive found on a whole-tile check (a
    drawer-organizer example with boundary walls DESIGNED to touch a
    neighboring tile flush, zero gap): two boxes sharing an exact face,
    lowered together in Z, register a binary collision the whole way down
    (they're touching in X the entire time) but have ZERO actual overlap
    volume -- confirmed here and on the real design by direct boolean
    intersection. With the volume threshold, this must report clear; with
    the threshold disabled (min_penetration_volume_mm3=0.0), it must
    report the old pure-binary collision, showing the two behaviors really
    are different, not just a default that happens not to matter."""
    box_a = trimesh.creation.box(extents=[10, 10, 10])
    box_a.apply_translation([0, 0, 5])  # occupies z=[0,10], x=[-5,5]

    box_b = trimesh.creation.box(extents=[10, 10, 10])
    box_b.apply_translation([10, 0, 5])  # touches box_a's face at x=5, exactly, zero gap

    # Z-drop: lower box_b from above down onto its final position (already
    # touching box_a in X the whole time, only Z changes)
    result_with_threshold = check_assembly_motion(
        box_a, box_b, axis=[0, 0, -1], start_offset=-20.0, end_offset=0.0, steps=40,
        min_penetration_volume_mm3=0.5,
    )
    assert result_with_threshold.clear, (
        "Two boxes touching at an exact shared face (zero actual overlap) "
        f"should report clear with the volume threshold: {result_with_threshold.message}"
    )

    result_pure_binary = check_assembly_motion(
        box_a, box_b, axis=[0, 0, -1], start_offset=-20.0, end_offset=0.0, steps=40,
        min_penetration_volume_mm3=0.0,
    )
    assert not result_pure_binary.clear, (
        "With the threshold disabled, the same touching contact should "
        "still flag as a binary collision -- confirming the threshold is "
        "what changed the outcome, not something else."
    )
