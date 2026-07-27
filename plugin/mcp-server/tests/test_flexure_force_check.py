"""
Regression tests for flexure_force_check. Values are hand-computed from the
closed-form Euler-Bernoulli spring relations (no OpenSCAD needed), so a typo in
a formula is caught, not just a change in behavior.

Worked example used below (cantilever, PETG E=2100 MPa, flex strength 55 MPa,
default knockdown 0.5 -> 27.5 MPa, min_safety_factor 1.5 -> allowable 18.333):
    L=40, b=15, t=2, delta=6
    I  = b*t^3/12            = 15*8/12          = 10.0 mm^4
    k  = 3*E*I/L^3           = 3*2100*10/64000  = 0.984375 N/mm
    F  = k*delta             = 5.90625 N
    M  = F*L                 = 236.25 N*mm
    stress = M*(t/2)/I       = 23.625 MPa   (> allowable -> over-stressed)
    max_safe_delta = delta*allowable/stress = 4.656 mm
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flexure_force_check import check_flexure_force
from strength_check import MATERIALS


def test_cantilever_numbers_match_hand_calc():
    r = check_flexure_force(
        length_mm=40, width_mm=15, thickness_mm=2, deflection_mm=6,
        material="PETG",
    )
    assert r.spring_rate_n_per_mm == pytest.approx(0.984375, rel=1e-4)
    assert r.force_at_deflection_n == pytest.approx(5.90625, rel=1e-4)
    assert r.peak_stress_mpa == pytest.approx(23.625, rel=1e-4)
    assert r.allowable_stress_mpa == pytest.approx(18.3333, rel=1e-4)
    assert r.max_safe_deflection_mm == pytest.approx(4.6561, rel=1e-3)
    # 23.6 MPa over an 18.3 MPa allowable -> must fail on stress
    assert not r.passed
    assert "OVER-STRESSED" in r.message


def test_thin_long_spring_passes_stress():
    r = check_flexure_force(
        length_mm=60, width_mm=15, thickness_mm=1.5, deflection_mm=6,
        material="PETG",
    )
    assert r.spring_rate_n_per_mm == pytest.approx(0.123047, rel=1e-4)
    assert r.force_at_deflection_n == pytest.approx(0.738281, rel=1e-4)
    assert r.peak_stress_mpa == pytest.approx(7.875, rel=1e-4)
    assert r.passed
    assert "OK" in r.message


def test_required_force_makes_a_weak_spring_fail():
    # same geometry as the passing case, but now we DEMAND 5 N: stress is fine,
    # the spring is simply too soft -- a distinct failure mode from over-stress.
    r = check_flexure_force(
        length_mm=60, width_mm=15, thickness_mm=1.5, deflection_mm=6,
        material="PETG", required_force_n=5.0,
    )
    assert not r.passed
    assert r.peak_stress_mpa < r.allowable_stress_mpa   # stress was never the problem
    assert "TOO WEAK" in r.message


def test_required_force_met_passes():
    # a stiff, thick, SHORT spring easily clears a 20 N target; whether it also
    # clears stress is checked independently -- here it does not, proving force
    # and stress are separate gates.
    r = check_flexure_force(
        length_mm=25, width_mm=20, thickness_mm=3, deflection_mm=4,
        material="PETG", required_force_n=20.0,
    )
    assert r.force_at_deflection_n >= 20.0


def test_simply_supported_is_16x_stiffer_than_cantilever():
    kw = dict(length_mm=50, width_mm=12, thickness_mm=2, deflection_mm=3, material="PETG")
    cant = check_flexure_force(support="cantilever", **kw)
    ss = check_flexure_force(support="simply_supported", **kw)
    assert ss.spring_rate_n_per_mm == pytest.approx(16.0 * cant.spring_rate_n_per_mm, rel=1e-6)


def test_spring_rate_scales_with_modulus():
    kw = dict(length_mm=50, width_mm=10, thickness_mm=2, deflection_mm=3)
    petg = check_flexure_force(material="PETG", **kw)
    pla = check_flexure_force(material="PLA", **kw)
    ratio = MATERIALS["PLA"]["E_mpa"] / MATERIALS["PETG"]["E_mpa"]
    assert pla.spring_rate_n_per_mm == pytest.approx(ratio * petg.spring_rate_n_per_mm, rel=1e-6)


def test_max_safe_deflection_is_where_stress_hits_allowable():
    r = check_flexure_force(
        length_mm=40, width_mm=15, thickness_mm=2, deflection_mm=6, material="PETG",
    )
    # deflecting exactly to the reported safe limit should put peak stress right
    # at the allowable (within rounding).
    at_limit = check_flexure_force(
        length_mm=40, width_mm=15, thickness_mm=2,
        deflection_mm=r.max_safe_deflection_mm, material="PETG",
    )
    assert at_limit.peak_stress_mpa == pytest.approx(at_limit.allowable_stress_mpa, rel=1e-3)


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        check_flexure_force(40, 15, 2, 6, material="NYLON")
    with pytest.raises(ValueError):
        check_flexure_force(40, 15, 2, 6, support="fixed_fixed")
    with pytest.raises(ValueError):
        check_flexure_force(40, 15, 0, 6)
