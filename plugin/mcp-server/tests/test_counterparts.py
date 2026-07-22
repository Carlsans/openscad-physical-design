"""Regression tests for plugin/lib/counterparts.scad.

Each real-world counterpart is checked for two independent facts: (1) its
exported mesh bounds match the STATED real dimensions within 0.1mm (so a
design and its own fit test can never silently disagree about how big the
real thing is), and (2) it is a single watertight body (a counterpart used
as a subtraction tool or drop_fit_check test body must be a clean solid).

Reuses the render()/needs_openscad pattern from test_lib_parts.py, pointed
at counterparts.scad instead of physical.scad.
"""
import shutil
import subprocess
from pathlib import Path

import pytest
import trimesh

LIB = Path(__file__).resolve().parents[2] / "lib" / "counterparts.scad"

needs_openscad = pytest.mark.skipif(
    shutil.which("openscad") is None, reason="openscad binary not available"
)

TOL = 0.1  # mm


def render(tmp_path, body, name="fixture"):
    scad = tmp_path / f"{name}.scad"
    stl = tmp_path / f"{name}.stl"
    scad.write_text(f"use <{LIB}>\n$fn=64;\n{body}\n")
    subprocess.run(
        ["openscad", "-o", str(stl), str(scad)],
        check=True, capture_output=True, text=True,
    )
    return trimesh.load(stl)


def assert_watertight_single_body(m):
    assert m.is_watertight, "mesh not watertight"
    assert len(m.split(only_watertight=False)) == 1, "mesh split into multiple bodies"


# ---------------------------------------------------------------------------
# mason_jar_regular: default body_h ~120mm pint jar. Widest diameter is the
# glass body (86mm); overall height must equal body_h exactly (base to top
# of band).
# ---------------------------------------------------------------------------
@needs_openscad
def test_mason_jar_regular_default_dims(tmp_path):
    m = render(tmp_path, "mason_jar_regular();", "jar_default")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][0] - b[0][0]) - 86) < TOL, "body OD should be 86mm"
    assert abs((b[1][1] - b[0][1]) - 86) < TOL, "body OD should be 86mm (Y)"
    assert abs((b[1][2] - b[0][2]) - 120) < TOL, "default body_h should be 120mm"


@needs_openscad
def test_mason_jar_regular_custom_body_h(tmp_path):
    m = render(tmp_path, "mason_jar_regular(body_h=60);", "jar_60")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][2] - b[0][2]) - 60) < TOL


@needs_openscad
def test_mason_jar_regular_minimum_body_h(tmp_path):
    # 44.6mm = shoulder_h(20) + neck_h(15) + band_h(9.5) + a 0.1mm body stub
    # -- the practical minimum used by examples/06's local swept cutter.
    m = render(tmp_path, "mason_jar_regular(body_h=44.6);", "jar_min")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][2] - b[0][2]) - 44.6) < TOL


@needs_openscad
def test_mason_jar_regular_band_undercut_present(tmp_path):
    # The band cross-section (top 9.5mm) must be wider than the neck cross-
    # section directly below it -- this IS the undercut a hanger design
    # relies on. Slice the mesh near the top (band) and just below the band
    # (neck) and compare diameters.
    m = render(tmp_path, "mason_jar_regular(body_h=44.6);", "jar_undercut")
    band_slice = m.section(plane_origin=[0, 0, 40], plane_normal=[0, 0, 1])
    neck_slice = m.section(plane_origin=[0, 0, 25], plane_normal=[0, 0, 1])
    band_extent = band_slice.vertices[:, 0].max() - band_slice.vertices[:, 0].min()
    neck_extent = neck_slice.vertices[:, 0].max() - neck_slice.vertices[:, 0].min()
    assert abs(band_extent - 76.5) < TOL, f"band diameter at z=40 should be 76.5mm, got {band_extent}"
    assert abs(neck_extent - 67) < TOL, f"neck diameter at z=25 should be 67mm, got {neck_extent}"
    assert band_extent - neck_extent > 5, "band must genuinely oversail the neck (the real undercut)"


@needs_openscad
def test_mason_jar_regular_too_short_asserts(tmp_path):
    with pytest.raises(subprocess.CalledProcessError):
        render(tmp_path, "mason_jar_regular(body_h=10);", "jar_toosmall")


# ---------------------------------------------------------------------------
# usb_a_plug: overall envelope = overmold width (16, widest), shell+overmold
# length (12+18=30), overmold thickness (8, tallest).
# ---------------------------------------------------------------------------
@needs_openscad
def test_usb_a_plug_dims(tmp_path):
    m = render(tmp_path, "usb_a_plug();", "usb")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][0] - b[0][0]) - 16) < TOL, "overall width should be 16mm (overmold)"
    assert abs((b[1][1] - b[0][1]) - 30) < TOL, "overall length should be 30mm (12 shell + 18 overmold)"
    assert abs((b[1][2] - b[0][2]) - 8) < TOL, "overall height should be 8mm (overmold)"


# ---------------------------------------------------------------------------
# wood_screw_no8: overall length = l (tip to top of head); diameter = 8.4mm
# head (widest).
# ---------------------------------------------------------------------------
@needs_openscad
def test_wood_screw_no8_dims(tmp_path):
    m = render(tmp_path, "wood_screw_no8(l=25);", "screw")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][2] - b[0][2]) - 25) < TOL, "overall length should equal l=25mm"
    assert abs((b[1][0] - b[0][0]) - 8.4) < TOL, "head diameter should be 8.4mm"
    assert abs((b[1][1] - b[0][1]) - 8.4) < TOL, "head diameter should be 8.4mm (Y)"


# ---------------------------------------------------------------------------
# broom_handle: overall length = l; diameter = 30mm cap (widest).
# ---------------------------------------------------------------------------
@needs_openscad
def test_broom_handle_dims(tmp_path):
    m = render(tmp_path, "broom_handle(l=120);", "broom")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][2] - b[0][2]) - 120) < TOL, "overall length should equal l=120mm"
    assert abs((b[1][0] - b[0][0]) - 30) < TOL, "cap diameter should be 30mm"
    assert abs((b[1][1] - b[0][1]) - 30) < TOL, "cap diameter should be 30mm (Y)"


# ---------------------------------------------------------------------------
# us_dime: Ø17.91mm x 1.35mm thick flat cylinder (examples/35 espresso
# balance calibration weights use this as both the cavity-cutting tool and
# the drop_fit_check test body for a coin stack).
# ---------------------------------------------------------------------------
@needs_openscad
def test_us_dime_dims(tmp_path):
    m = render(tmp_path, "us_dime();", "dime")
    assert_watertight_single_body(m)
    b = m.bounds
    assert abs((b[1][0] - b[0][0]) - 17.91) < TOL, "dime diameter should be 17.91mm"
    assert abs((b[1][1] - b[0][1]) - 17.91) < TOL, "dime diameter should be 17.91mm (Y)"
    assert abs((b[1][2] - b[0][2]) - 1.35) < TOL, "dime thickness should be 1.35mm"
