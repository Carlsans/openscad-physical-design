#!/usr/bin/env python
"""One-line CLI for the seven checks -- exists to cut agent-authored
python-heredoc boilerplate (measured ~1.5k output tokens per check batch).

Usage (vectors/boxes are comma-separated):
  checks.py motion    --fixed a.stl --moving b.stl --axis 0,0,-1 --start -40 [--end 0] [--steps 50]
  checks.py strength  --width 20 --thick 8 --span 40 --load 35 [--support cantilever] [--material PLA]
  checks.py mount     --normal 0,1,0 --hole 0,1,0 [--tol 5]
  checks.py stability --mass 0.5 --com 10,0 --base 0,0,100,0,100,60,0,60 --force 15 --height 80 [--dir 1,0]
  checks.py thin      --stl f.stl --a 26,10,34,18 --b 0,0,26,28 [--z 2.5,10] [--min 3]
  checks.py keepout   --stl f.stl --point 0,0,0 --normal 0,1,0 [--tol 0.01]
  checks.py dropfit   --stl f.stl --extents 16,8,18 --axis 0,0,-1 --start 45,14,80 --bound 70 [--need 40] [--steps 60]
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
    else:  # dropfit
        from drop_fit_check import check_drop_fit
        r = check_drop_fit(trimesh.load(a.stl, force="mesh"), a.extents, a.axis,
                           a.start, a.bound, a.need, a.steps)
        ok = bool(r.passed) if r.passed is not None else r.approach_clear
        print(f"{a.cmd}: {r.message} resting_center={[round(c, 2) for c in r.resting_center]}")
        sys.exit(0 if ok else 1)

    print(f"{a.cmd}: {r.message}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
