#!/usr/bin/env bash
# Composite the 4-view render set (render_views.sh) into ONE 2x2 grid image,
# to test whether one downscaled composite view is a cheap-enough substitute
# for reading four separate full-size renders (vision tokens scale with
# pixel count -- see plugin/reference/token-cost-playbook.md).
#
# Usage: montage_views.sh <model.scad> <outdir> [total_width] [total_height]
#   total_width/height default to 1000x750 (each of the 4 source views is
#   downscaled to fit its quadrant). Pass e.g. 1400 1050 for a larger grid.
#
# Requires ImageMagick's `montage` (checked with `which`); falls back to
# Python Pillow (pip-installed into the mcp-server .venv if missing) if
# montage isn't on PATH.
set -euo pipefail

MODEL="${1:?usage: montage_views.sh <model.scad> <outdir> [total_width] [total_height]}"
OUTDIR="${2:?usage: montage_views.sh <model.scad> <outdir> [total_width] [total_height]}"
TOTAL_W="${3:-1000}"
TOTAL_H="${4:-750}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RENDER_VIEWS="$SCRIPT_DIR/render_views.sh"

mkdir -p "$OUTDIR"
RAWDIR="$(mktemp -d)"
trap 'rm -rf "$RAWDIR"' EXIT

"$RENDER_VIEWS" "$MODEL" "$RAWDIR" >/dev/null

TILE_W=$((TOTAL_W / 2))
TILE_H=$((TOTAL_H / 2))
OUT="$OUTDIR/montage.png"

if command -v montage >/dev/null 2>&1; then
    # Order: top-left iso, top-right top, bottom-left front, bottom-right side.
    montage \
        "$RAWDIR/iso.png" "$RAWDIR/top.png" "$RAWDIR/front.png" "$RAWDIR/side.png" \
        -tile 2x2 -geometry "${TILE_W}x${TILE_H}+2+2" -background white \
        "$OUT"
else
    PY="$SCRIPT_DIR/../mcp-server/.venv/bin/python"
    if [ ! -x "$PY" ]; then
        PY="python3"
    fi
    if ! "$PY" -c "import PIL" >/dev/null 2>&1; then
        "$PY" -m pip install --quiet pillow
    fi
    "$PY" - "$RAWDIR" "$OUT" "$TILE_W" "$TILE_H" <<'PYEOF'
import sys
from PIL import Image

rawdir, out, tile_w, tile_h = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
names = ["iso.png", "top.png", "front.png", "side.png"]
imgs = [Image.open(f"{rawdir}/{n}").convert("RGB").resize((tile_w, tile_h)) for n in names]
grid = Image.new("RGB", (tile_w * 2, tile_h * 2), "white")
grid.paste(imgs[0], (0, 0))
grid.paste(imgs[1], (tile_w, 0))
grid.paste(imgs[2], (0, tile_h))
grid.paste(imgs[3], (tile_w, tile_h))
grid.save(out)
PYEOF
fi

echo "Montage written to $OUT (iso|top / front|side, ~${TOTAL_W}x${TOTAL_H})"
