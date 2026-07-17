"""
Regression tests for stability_check using hand-verifiable numbers, plus a
case built to match a genuinely common "obviously wrong" real object: a
narrow-footprint, top-heavy stand whose center of mass sits outside its own
base -- something that falls over before any force is ever applied to it.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stability_check import check_stability

# A 100x100mm square base centered on the origin.
SQUARE_BASE = [(-50, -50), (50, -50), (50, 50), (-50, 50)]


def test_centered_com_no_load_stands():
    result = check_stability(mass_kg=1.0, com_xy=(0, 0), base_polygon_xy=SQUARE_BASE, force_n=0)
    assert result.stands_at_rest
    assert result.tips_under_load is False


def test_com_outside_base_falls_at_rest():
    """A narrow-footprint, top-heavy object -- the center of mass projects
    well outside the tiny base. This is the 'obviously going to fall over'
    case a real object (e.g. a phone stand with too small a foot and too
    much weight up top) needs to be checked against before printing."""
    tiny_base = [(-5, -5), (5, -5), (5, 5), (-5, 5)]
    result = check_stability(mass_kg=0.2, com_xy=(20, 20), base_polygon_xy=tiny_base, force_n=0)
    assert not result.stands_at_rest
    assert "FALLS OVER AT REST" in result.message


def test_moment_balance_matches_hand_calculation():
    """1kg mass, COM centered in a 100x100mm base -> 50mm to the tipping
    edge. Weight = 1 * 9.81 = 9.81N. Restoring moment = 9.81 * 50 =
    490.5 N*mm. A 2N push at 100mm height gives overturning = 200 N*mm,
    safety factor = 490.5/200 = 2.4525 -- passes a 1.5x requirement."""
    result = check_stability(
        mass_kg=1.0, com_xy=(0, 0), base_polygon_xy=SQUARE_BASE,
        force_n=2.0, force_height_mm=100.0, force_direction_xy=(1, 0),
        min_safety_factor=1.5,
    )
    assert result.stands_at_rest
    assert result.tips_under_load is False
    assert abs(result.safety_factor - 2.4525) < 0.01
    assert abs(result.distance_to_tipping_edge_mm - 50.0) < 0.01


def test_stronger_push_tips_the_same_object():
    """Same object as above, but a 10N push at 100mm height: overturning =
    1000 N*mm vs restoring 490.5 N*mm -- safety factor 0.49, well under 1.0,
    genuinely tips."""
    result = check_stability(
        mass_kg=1.0, com_xy=(0, 0), base_polygon_xy=SQUARE_BASE,
        force_n=10.0, force_height_mm=100.0, force_direction_xy=(1, 0),
        min_safety_factor=1.5,
    )
    assert result.tips_under_load is True
    assert result.safety_factor < 1.0
