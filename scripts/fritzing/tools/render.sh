#!/bin/bash
# render.sh <fzz> <outdir> [width] : headless Fritzing SVG export + PNG of breadboard view
set -e
FZZ="$1"; D="$2"; W=${3:-2400}
mkdir -p "$D"; cp "$FZZ" "$D/"
timeout 180 "${FRITZING_APPIMAGE:?set FRITZING_APPIMAGE to the Fritzing AppImage path}" -svg "$D" > "$D/log.txt" 2>&1 || echo "fritzing rc=$?"
grep -i -E "missing svg|not found\"|unable|fail" "$D/log.txt" | grep -v -E "terminal point|not found in database|svgidlayer" | head -10 || true
SVG=$(ls "$D"/*_breadboard.svg)
python3 -I - "$SVG" "$D/bb.html" "$W" <<'PY'
import sys,re
s=open(sys.argv[1]).read(); vb=[float(v) for v in re.search(r'viewBox="([^"]+)"',s).group(1).split()]
W=int(sys.argv[3]); H=int(W*vb[3]/vb[2])
open(sys.argv[2],'w').write(f'<html><body style="margin:0"><img src="{sys.argv[1]}" style="width:{W}px;height:{H}px"></body></html>')
open(sys.argv[2]+'.size','w').write(f'{W},{H}')
PY
google-chrome --headless=new --disable-gpu --no-sandbox --hide-scrollbars --allow-file-access-from-files \
  --window-size=$(cat "$D/bb.html.size") --screenshot="$D/bb.png" "file://$D/bb.html" >/dev/null 2>&1
echo "$D/bb.png"
