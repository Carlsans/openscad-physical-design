"""
Estimates whether a rectangular cross-section (a bar, wall, or connector)
will survive a stated load without excessive deflection or exceeding the
material's flexural strength -- the check this project's grid-tile design
had no equivalent for when a half-thickness "boundary bar" turned out to be
flimsy under ordinary handling. A thin-but-valid wall is not a geometry
defect (no mesh check or slicer will ever flag it) -- it's a mechanics
question, answerable from the cross-section and material alone, before ever
printing anything.

Uses basic Euler-Bernoulli beam theory on an idealized rectangular
cross-section. This is a deliberately approximate model:
- Real FDM prints are anisotropic (weaker across layer lines than within
  one), which an isotropic beam formula does not capture.
- Infill pattern/density, wall count, and print orientation all affect real
  strength beyond what a solid-cross-section estimate assumes.
A conservative FDM knockdown factor is applied to the material's published
flexural strength by default (see FDM_KNOCKDOWN below) specifically to
account for this gap, but this check narrows the guesswork -- it does not
replace a real handling test.
"""

from dataclasses import dataclass
from typing import Optional

# Published approximate flexural properties for common FDM materials.
# E_mpa: flexural modulus. flexural_strength_mpa: flexural strength at yield/break.
# These are typical literature values for well-printed, isotropic-idealized
# material -- treat as a starting point, not a precise figure for any given
# printer/settings/orientation.
MATERIALS = {
    "PLA": {"E_mpa": 3500.0, "flexural_strength_mpa": 65.0},
    "PETG": {"E_mpa": 2100.0, "flexural_strength_mpa": 55.0},
    "ABS": {"E_mpa": 2300.0, "flexural_strength_mpa": 60.0},
}

# Derates the published (best-case, isotropic) flexural strength to account
# for real FDM layer adhesion being weaker than in-plane strength. 0.5 is a
# deliberately conservative default in the absence of print-orientation
# information -- if the load is known to act ACROSS layer lines rather than
# along them, derate further.
FDM_KNOCKDOWN = 0.5


@dataclass
class StrengthCheckResult:
    passed: bool
    max_deflection_mm: float
    max_stress_mpa: float
    allowable_stress_mpa: float
    safety_factor_achieved: float
    material: str
    support: str
    message: str


def check_beam_strength(
    width_mm: float,
    thickness_mm: float,
    span_mm: float,
    load_n: float,
    support: str = "simply_supported",
    material: str = "PLA",
    min_safety_factor: float = 2.0,
    fdm_knockdown: float = FDM_KNOCKDOWN,
) -> StrengthCheckResult:
    """
    width_mm: cross-section dimension PERPENDICULAR to the bending direction
        (e.g. a tile's extrusion height, if the load pushes sideways).
    thickness_mm: cross-section dimension PARALLEL to the bending direction
        (e.g. a boundary bar's thickness, if pressed sideways) -- this is
        the dimension that matters most, since bending stiffness scales
        with thickness cubed.
    span_mm: unsupported length between the two points holding the beam
        (e.g. the distance between two connectors/junctions).
    load_n: the assumed load, in newtons (1 kgf ~= 9.81 N). There is no
        universally correct default -- state the assumption explicitly
        (e.g. "a moderate handling poke, ~15N" or "the weight of a hung
        tool, ~5N") rather than silently picking one.
    support: "simply_supported" (both ends held, load at center) or
        "cantilever" (one end fixed, load at the free tip) -- cantilever is
        the more conservative/severe case for the same span and load.
    material: one of MATERIALS' keys.
    min_safety_factor: required ratio of allowable stress to actual stress.
    fdm_knockdown: multiplier applied to the material's published flexural
        strength to approximate real FDM layer-adhesion weakness.
    """
    if material not in MATERIALS:
        raise ValueError(f"Unknown material {material!r}; known: {list(MATERIALS)}")
    if support not in ("simply_supported", "cantilever"):
        raise ValueError("support must be 'simply_supported' or 'cantilever'")

    props = MATERIALS[material]
    E = props["E_mpa"]
    flexural_strength = props["flexural_strength_mpa"] * fdm_knockdown

    I = width_mm * thickness_mm**3 / 12.0
    c = thickness_mm / 2.0

    if support == "simply_supported":
        deflection = load_n * span_mm**3 / (48.0 * E * I)
        moment = load_n * span_mm / 4.0
    else:  # cantilever
        deflection = load_n * span_mm**3 / (3.0 * E * I)
        moment = load_n * span_mm

    stress = moment * c / I
    allowable = flexural_strength / min_safety_factor
    safety_factor_achieved = flexural_strength / stress if stress > 0 else float("inf")
    passed = stress <= allowable

    if passed:
        message = (
            f"OK: {stress:.2f} MPa vs {allowable:.2f} MPa allowable "
            f"(safety factor {safety_factor_achieved:.1f}x, {min_safety_factor}x required). "
            f"Deflection under load: {deflection:.3f}mm over a {span_mm}mm span."
        )
    else:
        message = (
            f"UNDER-STRENGTH: {stress:.2f} MPa exceeds the {allowable:.2f} MPa allowable "
            f"(only {safety_factor_achieved:.1f}x safety factor, {min_safety_factor}x required). "
            f"Increase thickness_mm (stiffness scales with thickness cubed -- "
            f"doubling thickness gives 8x the strength margin) or reduce span_mm."
        )

    return StrengthCheckResult(
        passed=passed,
        max_deflection_mm=deflection,
        max_stress_mpa=stress,
        allowable_stress_mpa=allowable,
        safety_factor_achieved=safety_factor_achieved,
        material=material,
        support=support,
        message=message,
    )


# Alias -- the MCP tool wrapper in server.py is named check_strength in
# muscle memory more often than not (a real round-trip was lost this
# project to calling check_strength when only check_beam_strength existed).
check_strength = check_beam_strength
