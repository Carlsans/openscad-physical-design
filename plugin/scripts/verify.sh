#!/usr/bin/env bash
# One-command verification battery for a .scad model.
#
# Usage: verify.sh <model.scad> [printer.ini] [filament.ini]
#
# Runs the full check chain this project previously did as ~10 separate
# manual round-trips, and emits ONE compact report:
#   1. OpenSCAD render -> STL export (fails loudly on OpenSCAD errors)
#   2. trimesh: watertight? body count? volume? bounds?
#   3. PrusaSlicer slice at 0.2mm, support threshold 0 (paranoid): support
#      line count, filament volume, print time
#
# Profile notes (hard-won, do not "clean up"):
#   - Print settings are passed as direct CLI flags, NOT --load'ed from a
#     bundled "print" profile: this PrusaSlicer CLI build segfaults on the
#     project's print profiles (known, unrelated environment bug).
#   - Support threshold 0 means "flag EVERY overhang" -- a deliberately
#     paranoid first pass. A nonzero support count here is a signal to
#     investigate, not automatically a failure.
set -euo pipefail

MODEL="${1:?usage: verify.sh <model.scad> [printer.ini] [filament.ini]}"
PRINTER_INI="${2:-$HOME/.config/PrusaSlicer/printer/Hypercube de Carl.ini}"
FILAMENT_INI="${3:-$HOME/.config/PrusaSlicer/filament/Hypercube de Carl.ini}"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
STL="$WORK/model.stl"
GCODE="$WORK/model.gcode"
NAME="$(basename "$MODEL")"

# --- 1. render + export ---------------------------------------------------
if ! OPENSCAD_OUT="$(openscad -o "$STL" "$MODEL" 2>&1)"; then
    echo "=== verify: $NAME ==="
    echo "RENDER: FAILED"
    echo "$OPENSCAD_OUT" | grep -iE "error|warning" | head -10
    exit 1
fi
RENDER_WARNINGS="$(echo "$OPENSCAD_OUT" | grep -ci "warning" || true)"

# --- 2. mesh checks -------------------------------------------------------
MESH_REPORT="$(python3 - "$STL" <<'EOF'
import sys, trimesh
m = trimesh.load(sys.argv[1])
bodies = m.split(only_watertight=False)
b = m.bounds
print(f"watertight={m.is_watertight} bodies={len(bodies)} volume={m.volume:.1f}mm3")
print(f"bounds=[{b[0][0]:.1f},{b[0][1]:.1f},{b[0][2]:.1f}]..[{b[1][0]:.1f},{b[1][1]:.1f},{b[1][2]:.1f}]")
EOF
)"

# --- 3. slice -------------------------------------------------------------
prusa-slicer \
    --load "$PRINTER_INI" \
    --load "$FILAMENT_INI" \
    --layer-height 0.2 \
    --support-material --support-material-auto --support-material-threshold 0 \
    --export-gcode -o "$GCODE" "$STL" >/dev/null 2>&1

SUPPORT_LINES="$(grep -c "Support material" "$GCODE" || true)"
FILAMENT_CM3="$(grep "^; filament used \[cm3\]" "$GCODE" | awk -F= '{gsub(/ /,"",$2); print $2}')"
PRINT_TIME="$(grep "^; estimated printing time (normal mode)" "$GCODE" | awk -F= '{sub(/^ /,"",$2); print $2}')"

# --- report ---------------------------------------------------------------
echo "=== verify: $NAME ==="
echo "RENDER: ok (warnings=$RENDER_WARNINGS)"
echo "MESH:   $MESH_REPORT" | head -1
echo "        $(echo "$MESH_REPORT" | tail -1)"
echo "SLICE:  support_lines=$SUPPORT_LINES filament=${FILAMENT_CM3}cm3 time=$PRINT_TIME"
if echo "$MESH_REPORT" | head -1 | grep -q "watertight=True bodies=1"; then
    if [ "$SUPPORT_LINES" -eq 0 ]; then
        echo "VERDICT: PASS (single watertight body, 0 supports at paranoid threshold)"
    else
        echo "VERDICT: CHECK SUPPORTS ($SUPPORT_LINES lines at paranoid threshold -- may be legitimate, investigate)"
    fi
else
    echo "VERDICT: FAIL (mesh not a single watertight body)"
fi
