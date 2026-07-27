"""
Predicts what a single-part ROLLING ROCKER SCALE actually does: where its
contact point (the read-out mark) lands for each applied weight, how evenly the
marks space (linearity), how far it tilts, and whether it stays put or tips off
its own curve. A rocker with a curved bottom rests with its center of mass
directly above the contact point; add a weight on one end and it rolls to a new
contact point -- that displacement IS the measurement.

WHY THIS EXISTS: this project built a two-pan knife-edge balance (35) that reads
by null-balancing; a rolling scale is the opposite -- self-indicating, one part,
no fulcrum, reads a POSITION. Getting one to read 10-30 g over a sane, even,
non-tipping range is a real design problem: too light or too long an arm and 10 g
flips it; the wrong curve gives a bunched or non-monotonic scale. None of the
existing checks answer "where does a rolling body settle under an added load, and
is that reading linear and stable." This packages the rolling-equilibrium math
(gravity CANCELS -- it's pure torque balance, so only mass RATIOS matter) so a
curve can be sized on paper before a print.

THE PHYSICS: a body rolling on a flat table is in equilibrium when its combined
(body + load) center of mass lies on the inward normal to the bottom curve at the
contact point -- equivalently, the CoM is vertically above the contact once the
body has rolled to bring that point's tangent horizontal. In the body's own
authored frame, with bottom curve z=f(x), the condition at contact x* is
    (Xg - x*) + f'(x*)*(Zg - f(x*)) = 0
where (Xg,Zg) is the combined CoM. Stability (it settles rather than runs away):
the CoM must sit BELOW the local center of curvature, i.e. its height above the
contact must be less than the radius of curvature there -- which is exactly
dg/dx < 0 at the root. A curve with an inflection (a sine or damping wave) has a
zero-curvature point where that fails: a flat/unstable dead zone. Use an
inflection-free valley (circular arc, parabola).

WHAT THIS DOES NOT DO: it's a 2D rigid-body statics model of a uniform-density,
uniform-thickness extruded silhouette (CoM = area centroid) -- real infill,
rolling friction (which provides the only damping), table flatness, and the
finite width of the contact line are outside it. And absolute calibration is NOT
its job: a real rolling scale is calibrated with known weights by hand (the marks
get their gram labels empirically) -- this tool sizes the curve so the response
is linear, ranged, and stable enough to be worth calibrating, the same
honest-scope split as every other check here.
"""

from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

PETG_DENSITY_G_MM3 = 1.27e-3  # solid PETG; scale by infill fraction for a sparse print


@dataclass
class RollingScaleResult:
    passed: bool
    mass_g: float
    volume_cm3: float
    weights_g: List[float]
    contact_x_mm: List[float]
    mark_s_mm: List[float]           # arc-length of the mark from the zero-load contact
    tilt_deg: List[float]
    stable: List[bool]
    linearity_r2: float
    mark_spacing_mm_per_g: float     # slope of the best-fit mark(s) vs weight line
    span_mm: float                   # total mark travel across the weight range
    tips: bool                       # any load leaves the curve / exceeds max tilt / unstable
    message: str


def _area_centroid(poly: np.ndarray):
    """Signed area and centroid of a closed polygon (shoelace)."""
    x, z = poly[:, 0], poly[:, 1]
    xn, zn = np.roll(x, -1), np.roll(z, -1)
    cross = x * zn - xn * z
    A = cross.sum() / 2.0
    cx = ((x + xn) * cross).sum() / (6.0 * A)
    cz = ((z + zn) * cross).sum() / (6.0 * A)
    return abs(A), np.array([cx, cz])


def check_rolling_scale(
    silhouette_xy: List[List[float]],
    bottom_xy: List[List[float]],
    thickness_mm: float,
    pan_xy: List[float],
    weights_g: Optional[List[float]] = None,
    density_g_mm3: float = PETG_DENSITY_G_MM3,
    infill_fraction: float = 1.0,
    max_tilt_deg: float = 40.0,
    contact_margin_mm: float = 5.0,
    max_volume_cm3: float = 60.0,
    min_linearity_r2: float = 0.99,
) -> RollingScaleResult:
    """
    silhouette_xy: the full side-view outline polygon [[x,z],...] (closed or not;
        closed internally). Sets the beam's area -> mass, and its centroid -> CoM.
    bottom_xy: the rolling curve as a DENSE, x-increasing sample [[x,z],...]
        (>= ~100 points; f' and f'' are taken by finite difference, so density
        matters). Must be the single-valued valley the rocker rolls on.
    thickness_mm: extruded width (the rolling contact-line length / track width).
    pan_xy: [x,z] where the measured weight sits (top of the load pan/notch).
    weights_g: loads to evaluate (default 10..30 step 5).
    density_g_mm3, infill_fraction: effective solid density * infill -> beam mass.
        Mass ratio W/m_b sets the tilt, so this matters; absolute calibration is
        still external.
    max_tilt_deg, contact_margin_mm: tip guards -- a load that tilts past
        max_tilt, or whose contact reaches within contact_margin of a curve end,
        counts as tipping.
    max_volume_cm3: build-volume budget (fails if exceeded).
    min_linearity_r2: pass threshold for an "even" scale.
    """
    if weights_g is None:
        weights_g = [10.0, 15.0, 20.0, 25.0, 30.0]
    weights_g = [float(w) for w in weights_g]

    sil = np.asarray(silhouette_xy, dtype=float)
    if not np.allclose(sil[0], sil[-1]):
        sil = np.vstack([sil, sil[0]])
    A, com = _area_centroid(sil)
    volume_mm3 = A * thickness_mm
    volume_cm3 = volume_mm3 / 1000.0
    m_b = volume_mm3 * density_g_mm3 * infill_fraction

    bot = np.asarray(bottom_xy, dtype=float)
    order = np.argsort(bot[:, 0])
    bx, bz = bot[order, 0], bot[order, 1]
    fp = np.gradient(bz, bx)          # f'(x)
    x_lo, x_hi = bx.min() + contact_margin_mm, bx.max() - contact_margin_mm

    def f(x):
        return np.interp(x, bx, bz)

    def fprime(x):
        return np.interp(x, bx, fp)

    def solve_contact(W):
        # combined CoM of beam + point load
        M = m_b + W
        Xg = (m_b * com[0] + W * pan_xy[0]) / M
        Zg = (m_b * com[1] + W * pan_xy[1]) / M
        g = (Xg - bx) + fp * (Zg - bz)          # equilibrium residual along the curve
        # find a sign change with the STABLE slope (g decreasing through zero)
        sign = np.sign(g)
        roots = []
        for i in range(len(bx) - 1):
            if sign[i] == 0.0:
                roots.append((bx[i], g[i + 1] - g[i]))
            elif sign[i] * sign[i + 1] < 0:
                # linear-interpolate the crossing
                x0, x1 = bx[i], bx[i + 1]
                xr = x0 - g[i] * (x1 - x0) / (g[i + 1] - g[i])
                roots.append((xr, g[i + 1] - g[i]))
        stable_roots = [xr for xr, slope in roots if slope < 0]
        if not stable_roots:
            return None, False
        # if several, take the one nearest the previous/zero contact (handled by caller)
        return stable_roots, True

    # zero-load contact defines the mark origin
    zero_roots, ok0 = solve_contact(0.0)
    x_origin = min(zero_roots, key=lambda xr: abs(xr)) if ok0 else 0.0

    # cumulative arc length s(x) along the curve, measured from x_origin
    ds = np.sqrt(1.0 + fp**2)
    s_cum = np.concatenate([[0.0], np.cumsum((ds[:-1] + ds[1:]) / 2.0 * np.diff(bx))])
    s_at_origin = np.interp(x_origin, bx, s_cum)

    contact_x, mark_s, tilt, stable = [], [], [], []
    prev = x_origin
    tips = False
    for W in weights_g:
        roots, ok = solve_contact(W)
        if not ok:
            contact_x.append(float("nan")); mark_s.append(float("nan"))
            tilt.append(float("nan")); stable.append(False); tips = True
            prev = prev
            continue
        xr = min(roots, key=lambda r: abs(r - prev))   # continuity with previous load
        prev = xr
        s = np.interp(xr, bx, s_cum) - s_at_origin
        th = -np.degrees(np.arctan(fprime(xr)))
        in_range = (x_lo <= xr <= x_hi) and (abs(th) <= max_tilt_deg)
        contact_x.append(float(xr)); mark_s.append(float(s))
        tilt.append(float(th)); stable.append(bool(in_range))
        if not in_range:
            tips = True

    # linearity of mark vs weight (only over the readable/stable points)
    good = [i for i in range(len(weights_g)) if np.isfinite(mark_s[i])]
    if len(good) >= 2:
        w = np.array([weights_g[i] for i in good])
        s = np.array([mark_s[i] for i in good])
        slope, intercept = np.polyfit(w, s, 1)
        pred = slope * w + intercept
        ss_res = float(np.sum((s - pred) ** 2))
        ss_tot = float(np.sum((s - s.mean()) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
        span = float(abs(s[-1] - s[0]))
        spacing = float(slope)
    else:
        r2, span, spacing = 0.0, 0.0, 0.0

    vol_ok = volume_cm3 <= max_volume_cm3
    passed = (not tips) and (r2 >= min_linearity_r2) and vol_ok

    bits = [
        f"mass {m_b:.1f} g, vol {volume_cm3:.1f} cm^3",
        f"linearity R^2={r2:.4f}",
        f"{spacing:.2f} mm/g over {span:.1f} mm",
        f"tilt {min(t for t in tilt if np.isfinite(t)):.1f}..{max(t for t in tilt if np.isfinite(t)):.1f} deg"
        if any(np.isfinite(t) for t in tilt) else "tilt n/a",
    ]
    if tips:
        bits.append("TIPS/leaves curve on some load")
    if not vol_ok:
        bits.append(f"OVER VOLUME ({volume_cm3:.1f}>{max_volume_cm3} cm^3)")
    verdict = "OK" if passed else "CHECK"
    message = f"{verdict}: " + "; ".join(bits) + "."

    return RollingScaleResult(
        passed=passed, mass_g=m_b, volume_cm3=volume_cm3, weights_g=weights_g,
        contact_x_mm=contact_x, mark_s_mm=mark_s, tilt_deg=tilt, stable=stable,
        linearity_r2=r2, mark_spacing_mm_per_g=spacing, span_mm=span, tips=tips,
        message=message,
    )


check_rolling = check_rolling_scale  # short alias, matching the other checks' habit
