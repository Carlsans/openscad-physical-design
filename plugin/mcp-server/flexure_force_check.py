"""
Predicts what a printed compliant spring/flexure actually DOES: the force it
delivers at a given deflection (its spring rate), and whether the peak bending
stress at that deflection stays safely under the material's flexural strength --
the difference between a spring that clamps firmly for years, one that barely
holds, and one that cracks on the first squeeze.

WHY THIS EXISTS: this project has built passive living hinges, where the only
question was "can it flex at all" -- but never an ENERGY-STORING spring, whose
whole purpose is a predictable returning FORCE. strength_check answers the
inverse question (given a load, will a beam survive) but never reports the force
a beam of a given stiffness produces when deflected a known amount, nor the
largest deflection it can take before yielding -- the two numbers that decide
whether a spring is fit for purpose. This packages the cantilever /
simply-supported spring relations so a spring can be sized on paper before
wasting a print on one that is too weak or over-stressed. It shares
strength_check's published material properties so the two tools never disagree
about what PETG is.

WHAT THIS DOES NOT DO: it models an idealized straight prismatic beam
(Euler-Bernoulli), so a curved bow/leaf spring is approximated by its DEVELOPED
(unrolled) length -- fine for sizing, not a substitute for a real squeeze test.
It reports the force of the spring ELEMENT itself; if a mechanism (a clip, a
trigger) applies that force at a different lever arm, multiply by the mechanical
advantage separately. And it says nothing about CYCLIC FATIGUE: a stress under
the one-time yield allowable can still fatigue over thousands of open/close
cycles (this project's own living hinge fatigued in PETG at 0.3mm despite being
statically fine). Static-safe is necessary, not sufficient -- only a real,
repeatedly-flexed print answers durability, the same honest-scope caveat as
every other check here.
"""

from dataclasses import dataclass
from typing import Optional

# Share strength_check's material table and FDM knockdown so the two tools can
# never disagree about a material's published properties.
from strength_check import MATERIALS, FDM_KNOCKDOWN


@dataclass
class FlexureForceResult:
    spring_rate_n_per_mm: float
    force_at_deflection_n: float
    peak_stress_mpa: float
    allowable_stress_mpa: float
    max_safe_deflection_mm: float
    safety_factor_achieved: float
    passed: bool
    material: str
    support: str
    message: str


def check_flexure_force(
    length_mm: float,
    width_mm: float,
    thickness_mm: float,
    deflection_mm: float,
    material: str = "PETG",
    support: str = "cantilever",
    required_force_n: Optional[float] = None,
    min_safety_factor: float = 1.5,
    fdm_knockdown: float = FDM_KNOCKDOWN,
) -> FlexureForceResult:
    """
    length_mm: the FLEXING length of the spring -- the straight, or for a curved
        leaf the developed (unrolled), distance over which it bends. Spring rate
        scales with 1/length^3, so this is the dominant knob.
    width_mm: cross-section dimension PERPENDICULAR to the bending plane (the
        spring's depth out of the flex plane). Rate scales linearly with it, and
        it does not affect stress -- the cheapest way to add force without adding
        stress is to widen the spring.
    thickness_mm: cross-section dimension IN the bending plane -- the dimension
        that actually flexes. Rate scales with thickness^3 and stress with
        1/thickness^2, so a small thickness change swings both hard and in the
        SAME direction (thicker = more force AND more stress): this is the
        central spring-design tension.
    deflection_mm: how far the spring's loaded point moves from its free
        (unloaded) position to the working position -- the spring's OWN
        deflection, not necessarily the jaw opening if a lever is involved.
    material: one of MATERIALS' keys (PLA/PETG/ABS); shares strength_check's
        published flexural properties.
    support: "cantilever" (fixed at one end, deflected at the free tip -- a leaf
        spring) or "simply_supported" (both ends held, deflected at the center --
        a bow spring pressed in the middle). Simply-supported is 16x stiffer than
        a cantilever of the same length and section.
    required_force_n: if given, ALSO require the delivered force to reach this
        value (the spring must be strong ENOUGH, not merely unbroken) -- pass
        then needs both the stress margin and the force target.
    min_safety_factor: required ratio of allowable-to-actual peak stress. 1.5 is
        a lighter default than strength_check's 2.0 because a spring is
        deliberately worked near its limit; raise it for a frequently-cycled
        spring, where fatigue (which this does not model) bites well below the
        one-time yield stress.
    fdm_knockdown: derates published flexural strength for FDM layer adhesion,
        same default as strength_check. A leaf spring flexed IN-plane (bending
        within layers, fold axis in XY) is closer to the isotropic ideal and may
        justify a milder knockdown; one flexed ACROSS layer lines is much worse.
        Orient the print so the flex happens within layers.
    """
    if material not in MATERIALS:
        raise ValueError(f"Unknown material {material!r}; known: {list(MATERIALS)}")
    if support not in ("cantilever", "simply_supported"):
        raise ValueError("support must be 'cantilever' or 'simply_supported'")
    if min(length_mm, width_mm, thickness_mm) <= 0:
        raise ValueError("length_mm, width_mm, thickness_mm must all be > 0")

    props = MATERIALS[material]
    E = props["E_mpa"]
    flexural_strength = props["flexural_strength_mpa"] * fdm_knockdown

    I = width_mm * thickness_mm**3 / 12.0
    c = thickness_mm / 2.0

    if support == "cantilever":
        k = 3.0 * E * I / length_mm**3
        force = k * deflection_mm
        moment = force * length_mm            # max moment at the fixed root
    else:  # simply_supported, load at center
        k = 48.0 * E * I / length_mm**3
        force = k * deflection_mm
        moment = force * length_mm / 4.0      # max moment under the center load

    peak_stress = moment * c / I if I > 0 else float("inf")
    allowable = flexural_strength / min_safety_factor
    safety_factor_achieved = (
        flexural_strength / peak_stress if peak_stress > 0 else float("inf")
    )
    # Peak stress is linear in deflection, so the deflection at which stress just
    # reaches the allowable is a simple scale of the working deflection.
    max_safe_deflection = (
        deflection_mm * allowable / peak_stress if peak_stress > 0 else float("inf")
    )

    stress_ok = peak_stress <= allowable
    force_ok = (required_force_n is None) or (force >= required_force_n)
    passed = stress_ok and force_ok

    rate_txt = (
        f"rate {k:.3f} N/mm -> {force:.2f} N at {deflection_mm:.1f} mm "
        f"({support}, {material})"
    )
    if not stress_ok:
        message = (
            f"OVER-STRESSED: peak {peak_stress:.1f} MPa exceeds the "
            f"{allowable:.1f} MPa allowable ({safety_factor_achieved:.2f}x vs "
            f"{min_safety_factor}x required) -- it will yield or crack. Safe only "
            f"to ~{max_safe_deflection:.1f} mm of this {deflection_mm:.1f} mm "
            f"deflection. Lengthen the spring or thin it (both cut stress, but "
            f"also cut force ~1/length^3 and ~thickness^3) -- or widen it, which "
            f"adds force with no stress cost. [{rate_txt}]"
        )
    elif not force_ok:
        message = (
            f"TOO WEAK: delivers only {force:.2f} N, below the {required_force_n} "
            f"N target, though stress is fine ({peak_stress:.1f}/{allowable:.1f} "
            f"MPa, {safety_factor_achieved:.2f}x). Widen it (force scales linearly "
            f"with width, no stress penalty), thicken it (force ~thickness^3 but "
            f"stress ~thickness^2), or shorten it -- and re-check stress after. "
            f"[{rate_txt}]"
        )
    else:
        tgt = (
            f", meets the {required_force_n} N target"
            if required_force_n is not None
            else ""
        )
        message = (
            f"OK: {rate_txt}{tgt}. Peak stress {peak_stress:.1f}/{allowable:.1f} "
            f"MPa ({safety_factor_achieved:.2f}x, req {min_safety_factor}x); safe "
            f"to ~{max_safe_deflection:.1f} mm before yield. Static only -- cyclic "
            f"fatigue still needs a real repeatedly-flexed print."
        )

    return FlexureForceResult(
        spring_rate_n_per_mm=k,
        force_at_deflection_n=force,
        peak_stress_mpa=peak_stress,
        allowable_stress_mpa=allowable,
        max_safe_deflection_mm=max_safe_deflection,
        safety_factor_achieved=safety_factor_achieved,
        passed=passed,
        material=material,
        support=support,
        message=message,
    )


# Alias, matching the shorter name the MCP wrapper / muscle memory tends to use
# (strength_check learned this lesson the hard way -- see its own alias).
check_flexure = check_flexure_force
