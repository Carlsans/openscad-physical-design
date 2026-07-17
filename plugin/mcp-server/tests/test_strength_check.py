"""
Regression tests built directly from the real cross-sections in this
project's 14_modular_grid_tiles.scad history:

- v3's boundary bar (half of line_w=4.5mm, i.e. 2.25mm thick) was reported
  as flimsy by the user after handling a real print.
- v4's fix (full line_w=4.5mm thick) was the working fix.

Under a moderate assumed handling load (15N, a firm finger press, over the
20mm span between two grid-line junctions), check_beam_strength must flag
the flimsy cross-section and pass the fixed one -- this is known ground
truth, not a guess, since it's exactly what the user reported.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strength_check import check_beam_strength

# Real dimensions from 14_modular_grid_tiles.scad: height=5mm (the
# width_mm here, perpendicular to a sideways handling push), pitch=20mm
# (the span between two grid-line junctions).
HEIGHT_MM = 5.0
SPAN_MM = 20.0
HANDLING_LOAD_N = 15.0  # a firm finger press -- an explicit, stated assumption


def test_v3_flimsy_half_thickness_edge_fails():
    result = check_beam_strength(
        width_mm=HEIGHT_MM,
        thickness_mm=2.25,  # v3: line_w/2
        span_mm=SPAN_MM,
        load_n=HANDLING_LOAD_N,
        support="simply_supported",
        material="PLA",
        min_safety_factor=2.0,
    )
    assert not result.passed, (
        "Expected the v3 half-thickness boundary bar to fail this strength "
        "check (it's the cross-section the user reported as flimsy in real "
        f"life) but it passed: {result.message}"
    )


def test_v4_fixed_full_thickness_edge_passes():
    result = check_beam_strength(
        width_mm=HEIGHT_MM,
        thickness_mm=4.5,  # v4: full line_w
        span_mm=SPAN_MM,
        load_n=HANDLING_LOAD_N,
        support="simply_supported",
        material="PLA",
        min_safety_factor=2.0,
    )
    assert result.passed, (
        "Expected the v4 full-thickness boundary bar to pass (it's the "
        f"fix that resolved the real flimsiness complaint) but it failed: "
        f"{result.message}"
    )


def test_doubling_thickness_gives_roughly_eightfold_strength_margin():
    """Sanity check on the underlying beam-theory math itself: stress
    scales with 1/thickness^2 for a fixed moment (I ~ t^3, stress ~ M*c/I ~
    M*(t/2)/t^3 ~ 1/t^2), so doubling thickness should cut stress by ~4x,
    giving ~4x the safety-factor margin -- not exactly 8x (that's the
    stiffness/deflection scaling, ~1/t^3), a distinction worth keeping
    straight rather than hand-waving "cubes and squares are basically the
    same" when actually recommending a fix."""
    thin = check_beam_strength(width_mm=5.0, thickness_mm=2.0, span_mm=20.0, load_n=10.0)
    thick = check_beam_strength(width_mm=5.0, thickness_mm=4.0, span_mm=20.0, load_n=10.0)
    stress_ratio = thin.max_stress_mpa / thick.max_stress_mpa
    assert 3.5 < stress_ratio < 4.5, f"expected ~4x stress reduction, got {stress_ratio:.2f}x"
