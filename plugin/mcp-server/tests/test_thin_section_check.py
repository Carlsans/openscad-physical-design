"""
Regression tests for thin_section_check -- the erosion-based "how thick is
the thinnest point of this connection" measurement that had previously been
hand-rolled in Shapely twice on real designs (a grid tile's flimsy
half-thickness boundary bars; a broom holder's funnel/plate junction neck).
"""

import os
import sys

import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from thin_section_check import check_thin_section
from test_lib_parts import render, needs_openscad


# ---------------------------------------------------------------------------
# Synthetic: two 10x10 squares joined by a narrow web.
# ---------------------------------------------------------------------------
@needs_openscad
def test_synthetic_narrow_web_measures_thin_and_fails(tmp_path):
    body = """
linear_extrude(height=5) union(){
    translate([-15, -5]) square([10, 10]);   // region A square
    translate([5, -5]) square([10, 10]);     // region B square
    translate([-5, -0.6]) square([10, 1.2]); // 1.2mm-wide, 10mm-long web joining them
}
"""
    m = render(tmp_path, body, "web_fixture")
    region_a_box = [-15, -5, -5, 5]
    region_b_box = [5, -5, 15, 5]
    result = check_thin_section(
        m, region_a_box, region_b_box, z_heights=[2.5], min_wall_mm=3.0
    )
    assert result.min_thickness_mm is not None
    assert 1.0 <= result.min_thickness_mm <= 1.5, result.message
    assert result.passed is False


@needs_openscad
def test_synthetic_thick_web_passes(tmp_path):
    """Same shape, but the web is a full 10mm wide (i.e. the two squares are
    really just one solid block) -- must clearly pass a 3mm requirement."""
    body = """
linear_extrude(height=5) union(){
    translate([-15, -5]) square([10, 10]);
    translate([5, -5]) square([10, 10]);
    translate([-5, -5]) square([10, 10]);   // full-width web: solid block
}
"""
    m = render(tmp_path, body, "web_thick_fixture")
    region_a_box = [-15, -5, -5, 5]
    region_b_box = [5, -5, 15, 5]
    result = check_thin_section(
        m, region_a_box, region_b_box, z_heights=[2.5], min_wall_mm=3.0
    )
    assert result.passed is True, result.message


# ---------------------------------------------------------------------------
# Real fixture: the broom wall holder's funnel/plate junction neck.
# ---------------------------------------------------------------------------
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BROOM_SCAD = os.path.join(REPO_ROOT, "examples", "04-broom-wall-holder", "broom_wall_holder.scad")


@needs_openscad
@pytest.mark.skipif(not os.path.exists(BROOM_SCAD), reason="broom_wall_holder.scad example not found")
def test_broom_holder_funnel_plate_neck(tmp_path):
    import subprocess

    stl = tmp_path / "broom.stl"
    subprocess.run(
        ["openscad", "-o", str(stl), BROOM_SCAD],
        check=True, capture_output=True, text=True,
    )
    m = trimesh.load(stl)
    region_a_box = [10, -5, 25, 15]     # funnel wall zone
    region_b_box = [-40, -24, 40, -18]  # plate zone
    result = check_thin_section(
        m, region_a_box, region_b_box, z_heights=[10], min_wall_mm=3.0
    )
    assert result.min_thickness_mm is not None
    assert 3.0 <= result.min_thickness_mm <= 6.0, result.message
    assert result.passed is True, result.message
