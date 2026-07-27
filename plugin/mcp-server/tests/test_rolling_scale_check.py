"""
Regression tests for rolling_scale_check.

The core physics test checks the numeric root-finder against a CLOSED FORM: for a
circular-arc bottom of radius R centered at (0,R), the rolling-equilibrium contact
point has an exact solution,
    x* = R * sin( atan( Xg / (R - Zg) ) ),
where (Xg,Zg) is the combined center of mass. We build a real silhouette, let the
tool compute mass and CoM from it, then compare its numeric contact points to that
analytic formula evaluated on the same mass/CoM -- an independent check of the
solver, not a restatement of it.
"""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rolling_scale_check import (
    check_rolling_scale, _area_centroid, PETG_DENSITY_G_MM3,
)

R = 120.0
HALF = 80.0
TOP = 40.0


def _arc_bottom(n=321):
    x = np.linspace(-HALF, HALF, n)
    z = R - np.sqrt(R**2 - x**2)
    return np.column_stack([x, z])


def _silhouette(bottom):
    # region between the arc and a flat top at z=TOP; symmetric -> centroid x=0
    top = np.array([[HALF, TOP], [-HALF, TOP]])
    return np.vstack([bottom, top])


def test_contact_matches_closed_form_circle():
    bottom = _arc_bottom()
    sil = _silhouette(bottom)
    thickness, pan = 10.0, [60.0, TOP]
    weights = [10.0, 20.0, 30.0]
    r = check_rolling_scale(sil, bottom.tolist(), thickness, pan, weights_g=weights)

    # recompute mass + CoM exactly as the tool does, to feed the closed form
    A, com = _area_centroid(np.vstack([sil, sil[0]]))
    m_b = A * thickness * PETG_DENSITY_G_MM3
    assert r.mass_g == pytest.approx(m_b, rel=1e-9)

    for W, x_num in zip(weights, r.contact_x_mm):
        M = m_b + W
        Xg = (m_b * com[0] + W * pan[0]) / M
        Zg = (m_b * com[1] + W * pan[1]) / M
        x_analytic = R * np.sin(np.arctan(Xg / (R - Zg)))
        assert x_num == pytest.approx(x_analytic, abs=0.5), (W, x_num, x_analytic)


def test_heavier_load_rolls_toward_the_weight_monotonically():
    bottom = _arc_bottom()
    sil = _silhouette(bottom)
    r = check_rolling_scale(sil, bottom.tolist(), 10.0, [60.0, TOP],
                            weights_g=[10, 15, 20, 25, 30])
    xs = r.contact_x_mm
    # pan is at +x, so contact must move monotonically toward +x as load grows
    assert all(xs[i] < xs[i + 1] for i in range(len(xs) - 1)), xs
    assert all(r.stable)


def test_circle_scale_is_reasonably_linear():
    bottom = _arc_bottom()
    sil = _silhouette(bottom)
    r = check_rolling_scale(sil, bottom.tolist(), 10.0, [60.0, TOP])
    # a circular arc gives a near-linear mark-vs-weight response
    assert r.linearity_r2 > 0.99
    assert r.mark_spacing_mm_per_g > 0
    assert r.span_mm > 5.0


def test_too_light_and_long_arm_tips():
    # a shallow, large-radius curve + a far pan + a very light beam: 30 g should
    # drive the contact off the end of the curve (tips).
    n = 321
    x = np.linspace(-HALF, HALF, n)
    Rbig = 600.0
    z = Rbig - np.sqrt(Rbig**2 - x**2)   # very shallow, easily overrun
    bottom = np.column_stack([x, z])
    sil = _silhouette(bottom)
    # force a very light beam via a tiny infill fraction
    r = check_rolling_scale(sil, bottom.tolist(), 4.0, [78.0, TOP],
                            weights_g=[10, 20, 30], infill_fraction=0.05)
    assert r.tips
    assert not r.passed


def test_over_volume_budget_fails():
    bottom = _arc_bottom()
    sil = _silhouette(bottom)
    # thick extrusion blows the 60 cm^3 budget
    r = check_rolling_scale(sil, bottom.tolist(), 30.0, [60.0, TOP], max_volume_cm3=60.0)
    assert r.volume_cm3 > 60.0
    assert not r.passed
    assert "OVER VOLUME" in r.message


def test_symmetric_beam_zero_load_rests_near_center():
    bottom = _arc_bottom()
    sil = _silhouette(bottom)
    # with a symmetric silhouette and the weight range starting at 10 g, the
    # zero-load origin is ~center, so the lightest mark is a small positive arc
    r = check_rolling_scale(sil, bottom.tolist(), 10.0, [60.0, TOP],
                            weights_g=[10, 20, 30])
    assert r.mark_s_mm[0] > 0
    # marks increase with load
    assert r.mark_s_mm[0] < r.mark_s_mm[1] < r.mark_s_mm[2]
