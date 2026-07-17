"""
Regression tests for drop_fit_check, built from the real cable-clip
geometry: an open funnel that genuinely admits a rigid connector-sized box,
and a closed C-ring (the original, unusable design) that must not.
"""

import os
import sys

import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from drop_fit_check import check_drop_fit
from test_lib_parts import render, needs_openscad

CONNECTOR_EXTENTS = [12, 4.5, 8]


@needs_openscad
def test_open_funnel_admits_rigid_connector(tmp_path):
    m = render(
        tmp_path,
        "linear_extrude(height=8) funnel_channel_2d(6, 16, 10);",
        "funnel_dropfit",
    )
    result = check_drop_fit(
        m,
        object_extents=CONNECTOR_EXTENTS,
        axis=[0, -1, 0],
        start_position=[0, 30, 4],
        search_bound_mm=40,
    )
    leading_face_y = result.resting_center[1] - CONNECTOR_EXTENTS[1] / 2
    # A prior hand-picked demo position (test_lib_parts.py's
    # test_funnel_admits_rigid_connector) used leading face y=5.9 as a
    # deliberately-safe, comfortably-clear resting spot -- not the tightest
    # possible fit. Independently verified via 2D shapely width analysis
    # (not assumed): the cavity's true width equals the connector's 12mm
    # width at y~5.2-5.3, and this tool's default 0.5mm^3 touching-vs-
    # colliding tolerance (the same project-wide convention used by
    # assembly_motion_check) permits it to report a hair deeper still
    # (~4.84mm) as "not a real collision." 4.5 is a real, computed floor,
    # not a loosened guess.
    assert 4.5 <= leading_face_y <= 7.0, result.message
    assert result.approach_clear, result.message


@needs_openscad
def test_closed_c_ring_rejects_rigid_connector(tmp_path):
    """A ring (outer r=6, inner r=3) with a 4.8mm gap cut at the top -- the
    original, unusable cable-clip topology. The connector box is 12mm wide,
    far wider than the 4.8mm gap, so it must never reach the ring's
    interior; it should jam against the ring's OUTER surface instead."""
    body = """
linear_extrude(height=8) difference(){
    circle(r=6);
    circle(r=3);
    translate([-2.4, 0]) square([4.8, 8]);
}
"""
    m = render(tmp_path, body, "cring_dropfit")
    result = check_drop_fit(
        m,
        object_extents=CONNECTOR_EXTENTS,
        axis=[0, -1, 0],
        start_position=[0, 30, 4],
        search_bound_mm=40,
    )
    leading_face_y = result.resting_center[1] - CONNECTOR_EXTENTS[1] / 2
    # The ring's inner channel starts at y=3 (inner radius) going down to
    # y=-3; the outer surface is at y=6. A box far wider than the 4.8mm gap
    # must stop at/above the outer surface -- it must never get anywhere
    # near the inner channel.
    assert leading_face_y > 5.0, (
        f"connector reached y={leading_face_y:.2f}, at or past the ring's "
        f"outer surface (y=6) -- it should have jammed outside. {result.message}"
    )
