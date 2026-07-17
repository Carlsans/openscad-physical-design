"""
Regression tests for keepout_plane_check against the real broom wall
holder STL -- previously verified only by manually reading mesh bounds.
"""

import os
import subprocess
import sys

import pytest
import trimesh

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from keepout_plane_check import check_keepout_plane
from test_lib_parts import needs_openscad

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BROOM_SCAD = os.path.join(REPO_ROOT, "examples", "04-broom-wall-holder", "broom_wall_holder.scad")


@pytest.fixture(scope="module")
def broom_mesh(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("keepout")
    stl = tmp_path / "broom.stl"
    subprocess.run(
        ["openscad", "-o", str(stl), BROOM_SCAD],
        check=True, capture_output=True, text=True,
    )
    return trimesh.load(stl)


@needs_openscad
@pytest.mark.skipif(not os.path.exists(BROOM_SCAD), reason="broom_wall_holder.scad example not found")
def test_wall_plane_at_true_wall_passes(broom_mesh):
    result = check_keepout_plane(broom_mesh, plane_point=[0, -24.5, 0], plane_normal=[0, 1, 0])
    assert result.passed, result.message


@needs_openscad
@pytest.mark.skipif(not os.path.exists(BROOM_SCAD), reason="broom_wall_holder.scad example not found")
def test_wall_plane_moved_forward_fails(broom_mesh):
    result = check_keepout_plane(broom_mesh, plane_point=[0, -20, 0], plane_normal=[0, 1, 0])
    assert not result.passed
    assert abs(result.worst_violation_mm - 4.5) < 0.2, result.message
