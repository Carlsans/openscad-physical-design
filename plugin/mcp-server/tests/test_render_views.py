"""
Regression test for plugin/scripts/render_views.sh -- the 4-view (iso +
top/front/side ortho) render script. Two real misjudgments came from
single iso-view renders (a teardrop apex, a funnel/plate junction neck);
this collapses "always also get an ortho view" into one round-trip.
"""

import os
import subprocess

import pytest

from test_lib_parts import needs_openscad

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(REPO_ROOT, "plugin", "scripts", "render_views.sh")
BROOM_SCAD = os.path.join(REPO_ROOT, "examples", "04-broom-wall-holder", "broom_wall_holder.scad")


@needs_openscad
@pytest.mark.skipif(not os.path.exists(BROOM_SCAD), reason="broom_wall_holder.scad example not found")
def test_render_views_produces_four_nonempty_pngs(tmp_path):
    subprocess.run(
        ["bash", SCRIPT, BROOM_SCAD, str(tmp_path)],
        check=True, capture_output=True, text=True,
    )
    for name in ("iso.png", "top.png", "front.png", "side.png"):
        p = tmp_path / name
        assert p.exists(), f"{name} was not produced"
        assert p.stat().st_size > 500, f"{name} looks empty/near-empty ({p.stat().st_size} bytes)"
