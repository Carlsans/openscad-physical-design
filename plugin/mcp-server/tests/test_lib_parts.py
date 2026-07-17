"""Regression tests for plugin/lib/physical.scad.

Each test pins a property that was once a real, hard-found bug in the designs
this library was extracted from -- these are integration tests (they need the
`openscad` binary, and the slice test needs `prusa-slicer`); they skip
cleanly where those tools are absent.
"""
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import trimesh

LIB = Path(__file__).resolve().parents[2] / "lib" / "physical.scad"

needs_openscad = pytest.mark.skipif(
    shutil.which("openscad") is None, reason="openscad binary not available"
)
needs_slicer = pytest.mark.skipif(
    shutil.which("prusa-slicer") is None, reason="prusa-slicer binary not available"
)


def render(tmp_path, body, name="fixture"):
    scad = tmp_path / f"{name}.scad"
    stl = tmp_path / f"{name}.stl"
    scad.write_text(f"use <{LIB}>\n$fn=64;\n{body}\n")
    subprocess.run(
        ["openscad", "-o", str(stl), str(scad)],
        check=True, capture_output=True, text=True,
    )
    return trimesh.load(stl)


def slice_support_lines(tmp_path, stl_path):
    gcode = tmp_path / (Path(stl_path).stem + ".gcode")
    subprocess.run(
        ["prusa-slicer", "--layer-height", "0.2",
         "--support-material", "--support-material-auto",
         "--support-material-threshold", "0",
         "--export-gcode", "-o", str(gcode), str(stl_path)],
        check=True, capture_output=True, text=True,
    )
    return gcode.read_text().count("Support material")


# ---------------------------------------------------------------------------
# teardrop_hole: apex must point at global +Z for horizontal axes.
# Bug class: a drawer pull's teardrop orientation was once only "verified"
# by a camera render whose roll made apex-down look apex-up; vertex
# sampling is the only check this suite trusts.
# ---------------------------------------------------------------------------
@needs_openscad
@pytest.mark.parametrize("axis,bore_col", [("x", 0), ("y", 1)])
def test_teardrop_hole_apex_up(tmp_path, axis, bore_col):
    m = render(tmp_path, f'teardrop_hole(4, 10, axis="{axis}");', f"td_{axis}")
    v = m.vertices
    r = 2.0
    assert abs(v[:, 2].max() - r * np.sqrt(2)) < 0.05, "apex not at r*sqrt(2) above center"
    assert abs(v[:, 2].min() + r) < 0.05, "bottom not at plain radius below center"
    assert abs(v[:, bore_col].min()) < 0.01 and abs(v[:, bore_col].max() - 10) < 0.01, \
        f"bore does not span 0..len along {axis}"


@needs_openscad
def test_teardrop_hole_z_is_plain_circle(tmp_path):
    m = render(tmp_path, 'teardrop_hole(4, 10, axis="z");', "td_z")
    v = m.vertices
    # a vertical hole needs no teardrop: symmetric +-r in both X and Y
    for col in (0, 1):
        assert abs(v[:, col].max() - 2.0) < 0.05
        assert abs(v[:, col].min() + 2.0) < 0.05


# ---------------------------------------------------------------------------
# inner_fillet_2d: must produce material CONNECTED at the corner.
# Bug class: subtraction circle centered at the notch corner (instead of
# diagonally opposite) left tiny disconnected slivers -- a 3-body mesh on
# a real drawer pull, invisible at normal render zoom.
# ---------------------------------------------------------------------------
@needs_openscad
def test_inner_fillet_connects_leg_and_bar(tmp_path):
    body = """
linear_extrude(height=5) union(){
    square([10, 30]);                       // leg
    translate([0, 30]) square([50, 10]);    // bar
    translate([10, 30 - 6]) inner_fillet_2d(6, orient=0);
}
"""
    m = render(tmp_path, body, "fillet_junction")
    assert m.is_watertight
    assert len(m.split(only_watertight=False)) == 1, \
        "fillet left disconnected fragments (the 3-body drawer-pull bug class)"


# ---------------------------------------------------------------------------
# wall_plate: watertight single body, and the teardrop holes must earn
# their keep -- the same plate with plain circular holes needs supports at
# the paranoid threshold (75-76 lines on the original bracket), the
# teardrop version must need zero.
# ---------------------------------------------------------------------------
@needs_openscad
def test_wall_plate_mesh(tmp_path):
    m = render(tmp_path, "wall_plate(50, 8, 12, 4.5, 8);", "plate")
    assert m.is_watertight
    assert len(m.split(only_watertight=False)) == 1


@needs_openscad
@needs_slicer
def test_wall_plate_teardrop_beats_plain_circle(tmp_path):
    render(tmp_path, "wall_plate(50, 8, 12, 4.5, 8);", "plate_td")
    plain = """
difference(){
    cube([8, 50, 12]);
    for (y = [8, 42])
        translate([-1, y, 6]) rotate([0, 90, 0])
            linear_extrude(height=10) circle(d=4.5);
}
"""
    render(tmp_path, plain, "plate_plain")
    td_lines = slice_support_lines(tmp_path, tmp_path / "plate_td.stl")
    plain_lines = slice_support_lines(tmp_path, tmp_path / "plate_plain.stl")
    assert td_lines == 0, f"teardrop wall_plate needed {td_lines} support lines"
    assert plain_lines > 0, \
        "plain-circle plate sliced support-free -- the teardrop regression baseline is broken"


# ---------------------------------------------------------------------------
# funnel_channel_2d: a rigid connector-sized box must drop in clear.
# Bug class: a closed-ring clip sized to the bare cable could never admit
# the cable's rigid connector -- wrong topology, not wrong size.
# ---------------------------------------------------------------------------
@needs_openscad
def test_funnel_admits_rigid_connector(tmp_path):
    from assembly_motion_check import check_assembly_motion

    m = render(
        tmp_path,
        "linear_extrude(height=8) funnel_channel_2d(6, 16, 10);",
        "funnel",
    )
    connector = trimesh.creation.box(extents=[12, 4.5, 8])
    # leading edge rests where the cavity narrows to the connector's own
    # width; center sits half the connector's thickness above that
    connector.apply_translation([0, 5.9 + 4.5 / 2, 4.0])
    result = check_assembly_motion(
        m, connector, axis=[0, -1, 0], start_offset=-20.0, end_offset=0.0, steps=60
    )
    assert result.clear, result.message
