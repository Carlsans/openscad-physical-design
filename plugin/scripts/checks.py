#!/usr/bin/env python
"""One-line CLI for the ten checks -- exists to cut agent-authored
python-heredoc boilerplate (measured ~1.5k output tokens per check batch).

Usage (vectors/boxes are comma-separated):
  checks.py motion    --fixed a.stl --moving b.stl --axis 0,0,-1 --start -40 [--end 0] [--steps 50]
  checks.py strength  --width 20 --thick 8 --span 40 --load 35 [--support cantilever] [--material PLA]
  checks.py mount     --normal 0,1,0 --hole 0,1,0 [--tol 5]
  checks.py stability --mass 0.5 --com 10,0 --base 0,0,100,0,100,60,0,60 --force 15 --height 80 [--dir 1,0]
  checks.py thin      --stl f.stl --a 26,10,34,18 --b 0,0,26,28 [--z 2.5,10] [--min 3]
  checks.py keepout   --stl f.stl --point 0,0,0 --normal 0,1,0 [--tol 0.01]
  checks.py dropfit   --stl f.stl --extents 16,8,18 --axis 0,0,-1 --start 45,14,80 --bound 70 [--need 40] [--steps 60]
  checks.py fitsearch --fixed a.stl --moving b.stl --bounds 8,26,8,26,2,9 [--steps 5] [--refine 2] [--maxvol 0.5]
    -- finds the translation offset that seats `moving` against `fixed` when
    it's easier to bound roughly (by eye) than derive by hand (angled slots,
    drafted tenons, keyhole locks). bounds = dx_min,dx_max,dy_min,dy_max,dz_min,dz_max.
    Still confirm the result with `motion` along the real insertion axis --
    this only finds the destination, not whether a clear path leads to it.
  checks.py pivot     --hanging h.stl --point 0,0,0 --axis 0,1,0 [--gravity 0,0,-1] [--fixed f.stl] [--steps 181] [--minvol 0.5]
    -- for a body free to rotate about a pivot (round rod/hinge -- point +
    axis, body given at its current rotation=0 pose): finds the gravity
    equilibrium angle (CG settles directly below the pivot); if --fixed is
    given, checks whether that's reachable or finds the real mechanical
    stop angle instead.
  checks.py flexure   --len 40 --width 15 --thick 2 --defl 6 [--support cantilever] [--material PETG] [--need 20] [--sf 1.5]
    -- for a printed SPRING/flexure: force it delivers at a deflection
    (spring rate) + whether peak stress stays under yield. --len is the
    flexing length (rate ~1/len^3), --thick the bending dimension (rate
    ~thick^3, stress ~1/thick^2), --width adds force with no stress cost;
    --defl is the spring's own travel. --need sets a minimum force target.
Multiple invocations can be chained in one bash call with &&.
Exit code 0 = check passed/clear, 1 = failed, 2 = usage error.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))


def vec(s):
    return [float(x) for x in s.split(",")]


def main():
    p = argparse.ArgumentParser(add_help=True)
    sub = p.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("motion")
    m.add_argument("--fixed", required=True)
    m.add_argument("--moving", required=True)
    m.add_argument("--axis", required=True, type=vec)
    m.add_argument("--start", required=True, type=float)
    m.add_argument("--end", type=float, default=0.0)
    m.add_argument("--steps", type=int, default=50)
    m.add_argument("--minvol", type=float, default=0.5)

    s = sub.add_parser("strength")
    s.add_argument("--width", required=True, type=float)
    s.add_argument("--thick", required=True, type=float)
    s.add_argument("--span", required=True, type=float)
    s.add_argument("--load", required=True, type=float)
    s.add_argument("--support", default="simply_supported")
    s.add_argument("--material", default="PLA")
    s.add_argument("--sf", type=float, default=2.0)

    mo = sub.add_parser("mount")
    mo.add_argument("--normal", required=True, type=vec)
    mo.add_argument("--hole", required=True, type=vec)
    mo.add_argument("--tol", type=float, default=5.0)

    st = sub.add_parser("stability")
    st.add_argument("--mass", required=True, type=float)
    st.add_argument("--com", required=True, type=vec)
    st.add_argument("--base", required=True, type=vec)  # flat x1,y1,x2,y2,...
    st.add_argument("--force", type=float, default=0.0)
    st.add_argument("--height", type=float, default=0.0)
    st.add_argument("--dir", type=vec, default=[1.0, 0.0])
    st.add_argument("--sf", type=float, default=1.5)

    t = sub.add_parser("thin")
    t.add_argument("--stl", required=True)
    t.add_argument("--a", required=True, type=vec)
    t.add_argument("--b", required=True, type=vec)
    t.add_argument("--z", type=vec, default=None)
    t.add_argument("--min", type=float, default=3.0)

    k = sub.add_parser("keepout")
    k.add_argument("--stl", required=True)
    k.add_argument("--point", required=True, type=vec)
    k.add_argument("--normal", required=True, type=vec)
    k.add_argument("--tol", type=float, default=0.01)

    i = sub.add_parser("inspect")
    i.add_argument("--stl", required=True)
    i.add_argument("--z", type=vec, default=None)

    d = sub.add_parser("dropfit")
    d.add_argument("--stl", required=True)
    d.add_argument("--extents", required=True, type=vec)
    d.add_argument("--axis", required=True, type=vec)
    d.add_argument("--start", required=True, type=vec)
    d.add_argument("--bound", required=True, type=float)
    d.add_argument("--need", type=float, default=None)
    d.add_argument("--steps", type=int, default=60)

    fs = sub.add_parser("fitsearch")
    fs.add_argument("--fixed", required=True)
    fs.add_argument("--moving", required=True)
    fs.add_argument("--bounds", required=True, type=vec)  # flat dx1,dx2,dy1,dy2,dz1,dz2
    fs.add_argument("--steps", type=int, default=5)
    fs.add_argument("--refine", type=int, default=2)
    fs.add_argument("--maxvol", type=float, default=0.5)

    pv = sub.add_parser("pivot")
    pv.add_argument("--hanging", required=True)
    pv.add_argument("--point", required=True, type=vec)
    pv.add_argument("--axis", required=True, type=vec)
    pv.add_argument("--gravity", type=vec, default=[0.0, 0.0, -1.0])
    pv.add_argument("--fixed", default=None)
    pv.add_argument("--steps", type=int, default=181)
    pv.add_argument("--minvol", type=float, default=0.5)

    fx = sub.add_parser("flexure")
    fx.add_argument("--len", required=True, type=float)
    fx.add_argument("--width", required=True, type=float)
    fx.add_argument("--thick", required=True, type=float)
    fx.add_argument("--defl", required=True, type=float)
    fx.add_argument("--support", default="cantilever")
    fx.add_argument("--material", default="PETG")
    fx.add_argument("--need", type=float, default=None)
    fx.add_argument("--sf", type=float, default=1.5)

    a = p.parse_args()
    import trimesh

    if a.cmd == "inspect":
        # print bounds + per-z material extents so probe boxes/coordinates can
        # be DERIVED, not guessed -- wrong hand-guessed probe placement has
        # cost real round-trips repeatedly (dock y, jar-rack slot x, cup wall)
        m = trimesh.load(a.stl, force="mesh")
        b = m.bounds
        print(f"bounds [{b[0][0]:.1f},{b[0][1]:.1f},{b[0][2]:.1f}]..[{b[1][0]:.1f},{b[1][1]:.1f},{b[1][2]:.1f}] "
              f"vol={m.volume:.0f}mm3 bodies={len(m.split(only_watertight=False))} watertight={m.is_watertight}")
        zs = a.z if a.z else [b[0][2] + f * (b[1][2] - b[0][2]) for f in (0.25, 0.5, 0.75)]
        from thin_section_check import section_regions
        for z in zs:
            polys = section_regions(m, z)
            if not polys:
                print(f"z={z:.1f}: no material")
                continue
            parts = " | ".join(
                f"[{q.bounds[0]:.1f},{q.bounds[1]:.1f}..{q.bounds[2]:.1f},{q.bounds[3]:.1f}]"
                for q in polys)
            print(f"z={z:.1f}: {len(polys)} region(s): {parts}")
        sys.exit(0)

    if a.cmd == "motion":
        from assembly_motion_check import check_assembly_motion
        r = check_assembly_motion(
            trimesh.load(a.fixed, force="mesh"), trimesh.load(a.moving, force="mesh"),
            a.axis, a.start, a.end, a.steps, a.minvol)
        ok = r.clear
    elif a.cmd == "strength":
        from strength_check import check_beam_strength
        r = check_beam_strength(a.width, a.thick, a.span, a.load, a.support, a.material, a.sf)
        ok = r.passed
    elif a.cmd == "mount":
        from mount_orientation_check import check_mount_hole_orientation
        r = check_mount_hole_orientation(a.normal, a.hole, a.tol)
        ok = r.aligned
    elif a.cmd == "stability":
        from stability_check import check_stability
        base = [tuple(a.base[i:i + 2]) for i in range(0, len(a.base), 2)]
        r = check_stability(a.mass, tuple(a.com), base, a.force, a.height, tuple(a.dir), a.sf)
        ok = r.stands_at_rest and not r.tips_under_load
    elif a.cmd == "thin":
        from thin_section_check import check_thin_section
        r = check_thin_section(trimesh.load(a.stl, force="mesh"), a.a, a.b, a.z, a.min)
        ok = r.passed
    elif a.cmd == "keepout":
        from keepout_plane_check import check_keepout_plane
        r = check_keepout_plane(trimesh.load(a.stl, force="mesh"), a.point, a.normal, a.tol)
        ok = r.passed
    elif a.cmd == "flexure":
        from flexure_force_check import check_flexure_force
        r = check_flexure_force(a.len, a.width, a.thick, a.defl, a.material,
                                a.support, a.need, a.sf)
        ok = r.passed
    elif a.cmd == "dropfit":
        from drop_fit_check import check_drop_fit
        r = check_drop_fit(trimesh.load(a.stl, force="mesh"), a.extents, a.axis,
                           a.start, a.bound, a.need, a.steps)
        ok = bool(r.passed) if r.passed is not None else r.approach_clear
        print(f"{a.cmd}: {r.message} resting_center={[round(c, 2) for c in r.resting_center]}")
        sys.exit(0 if ok else 1)
    elif a.cmd == "fitsearch":
        from fit_search_check import check_fit_search
        bounds = [tuple(a.bounds[i:i + 2]) for i in range(0, len(a.bounds), 2)]
        r = check_fit_search(trimesh.load(a.fixed, force="mesh"), trimesh.load(a.moving, force="mesh"),
                             bounds, a.steps, a.refine, a.maxvol)
        ok = r.passed
        print(f"{a.cmd}: {r.message} best_offset_mm={[round(c, 3) for c in r.best_offset_mm]}")
        sys.exit(0 if ok else 1)
    else:  # pivot
        from pivot_equilibrium_check import check_pivot_equilibrium
        fixed_mesh = trimesh.load(a.fixed, force="mesh") if a.fixed else None
        r = check_pivot_equilibrium(trimesh.load(a.hanging, force="mesh"), a.point, a.axis,
                                    a.gravity, fixed_mesh, a.steps, a.minvol)
        ok = r.reachable
        print(f"{a.cmd}: {r.message} free_deg={r.free_equilibrium_deg:.2f} "
              f"constrained_deg={r.constrained_equilibrium_deg:.2f}")
        sys.exit(0 if ok else 1)

    print(f"{a.cmd}: {r.message}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
