#!/bin/bash
# rebuild.sh [out_dir] : regenerate both wiring drawings from gen/*.py:
#   wiring-Roomba-Jetson-esp32.fzz             (layout.py)
#   wiring-Roomba-Jetson-esp32-breadboard.fzz  (layout_breadboard.py: ESP32, LS1, MPU6050, D1 on a breadboard)
# The current main .fzz supplies the embedded ESP32-S3-Pico / Jetson parts and the hand-written notes.
# Writes to out_dir (default: a temp dir), prints the netlist and checks that both drawings are the same
# circuit; copy the .fzz files over by hand after checking them.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
FZZ="$REPO/docs/designs/wiring/wiring-Roomba-Jetson-esp32.fzz"
OUT="${1:-$(mktemp -d)}"
SRC="$(mktemp -d)"
unzip -q -o "$FZZ" -d "$SRC"
python3 "$HERE/gen/build.py" "$SRC" "$OUT/main"
python3 "$HERE/gen/build.py" "$SRC" "$OUT/breadboard" breadboard
python3 "$HERE/tools/netcheck.py" "$OUT/main" > "$OUT/netlist.txt"
head -1 "$OUT/netlist.txt"
python3 "$HERE/tools/netcheck.py" "$OUT/breadboard" | head -1
python3 "$HERE/tools/netdiff.py" "$OUT/main" "$OUT/breadboard" | tail -1
# Also compare with the installed drawings: the check above can't see a mistake that is in both new builds.
for v in main breadboard; do
  f="$(basename "$OUT/$v"/*.fzz)"; OLD="$(mktemp -d)"
  unzip -q -o "$(dirname "$FZZ")/$f" -d "$OLD"
  echo "--- $f: installed (A) vs new (B)"
  python3 "$HERE/tools/netdiff.py" "$OLD" "$OUT/$v" || true
done
echo "netlist: $OUT/netlist.txt"
echo "to install: cp $OUT/main/*.fzz $OUT/breadboard/*.fzz $(dirname "$FZZ")/"
