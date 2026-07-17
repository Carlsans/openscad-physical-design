#!/usr/bin/env bash
# Four-view render in one call: iso (perspective) + top/front/side (ortho).
#
# Usage: render_views.sh <model.scad> <outdir>
#
# Why: single iso-view renders have misled judgment twice on real designs
# (a teardrop hole's apex looked fine from one angle and wasn't; a
# funnel/plate junction neck looked dangerously thin in perspective and
# measured out fine once seen top-down) -- an additional orthographic view
# corrected both times. Making the 4-view set one round-trip means there's
# no longer a reason to settle for just the iso view.
#
# --autocenter --viewall are used instead of a manually computed camera
# distance so this works at any model scale without per-model tuning
# (verified on this OpenSCAD build: dist=0 combined with --viewall lets
# OpenSCAD compute the framing itself).
set -euo pipefail

MODEL="${1:?usage: render_views.sh <model.scad> <outdir>}"
OUTDIR="${2:?usage: render_views.sh <model.scad> <outdir>}"

mkdir -p "$OUTDIR"

COMMON=(--autocenter --viewall --imgsize=800,600 --colorscheme=Tomorrow --render=true)

# name : rot_x,rot_y,rot_z : projection
VIEWS=(
    "iso:55,0,25:perspective"
    "top:0,0,0:ortho"
    "front:90,0,0:ortho"
    "side:90,0,90:ortho"
)

for view in "${VIEWS[@]}"; do
    IFS=':' read -r name rot proj <<< "$view"
    openscad -o "$OUTDIR/$name.png" \
        "${COMMON[@]}" \
        --camera="0,0,0,$rot,0" \
        --projection="$proj" \
        "$MODEL" >/dev/null
done

echo "Rendered 4 views to $OUTDIR: iso.png top.png front.png side.png"
