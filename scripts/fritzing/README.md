# Fritzing wiring generator

Generates two Fritzing drawings of the same circuit (Roomba 690 + Jetson Orin Nano + ESP32-S3-Pico
and sensors) from Python, so wiring changes are reviewable as code and checked by a netlist before
they reach Fritzing:

- [wiring-Roomba-Jetson-esp32.fzz](../../docs/designs/wiring/wiring-Roomba-Jetson-esp32.fzz): every module wired point to point.
- [wiring-Roomba-Jetson-esp32-breadboard.fzz](../../docs/designs/wiring/wiring-Roomba-Jetson-esp32-breadboard.fzz): the ESP32-S3-Pico, LS1 shifter, MPU6050 and D1 plugged into a full-size breadboard, with +5 V / GND on the rails.

Keep it in step with `ROOMBA_MCU_ESP32S3_40PIN` in
[RobotCarPinDefinitionsAndMore.h](../../src/mcu/include/RobotCarPinDefinitionsAndMore.h).

## One-time setup

```bash
scripts/fritzing/setup.sh ~/appimages/fritzing-1.0.6-*.AppImage   # extracts the parts library to ~/.cache/jetcar-fritzing
```

Or point `FRITZING_PARTS` at an existing `fritzing-parts` directory.

## Rebuild

```bash
scripts/fritzing/rebuild.sh /tmp/fzout            # builds both drawings + netlist into /tmp/fzout
cp /tmp/fzout/main/*.fzz /tmp/fzout/breadboard/*.fzz docs/designs/wiring/
```

Close Fritzing before overwriting the files. `rebuild.sh` checks that the two drawings are the same
circuit (`tools/netdiff.py`, expect `0 differ`). Diff `netlist.txt` against the previous build's to
confirm that only the intended nets changed. A wiring change usually needs editing in both
`gen/layout.py` and `gen/layout_breadboard.py`; the power chain is shared and only lives in `layout.py`.

To render a PNG of the breadboard view headlessly (needs Fritzing and Google Chrome):

```bash
FRITZING_APPIMAGE=~/appimages/fritzing-1.0.6-*.AppImage scripts/fritzing/tools/render.sh /tmp/fzout/breadboard/wiring-Roomba-Jetson-esp32-breadboard.fzz /tmp/fzrender
```

## Files

| File | What it does |
|---|---|
| `gen/build.py` | Entry point: creates parts, places instances, routes wires, writes and zips the `.fz` |
| `gen/custom_defs.py` | Block parts drawn by the generator (battery tap, buck-boost, buses, LD2450, LD06, TFT, ...) |
| `gen/layout.py` | Part positions and wire routes: **edit here to move or rewire** |
| `gen/layout_breadboard.py` | Breadboard drawing: board, seated parts (`seat()` plugs each pin into a hole), rail jumpers; reuses the power chain from `layout.py` |
| `gen/notes.py` | Notes: keeps the hand-written ones from the current `.fzz`, regenerates the pin-map, rear-sensor, 3V3 and breadboard notes |
| `fzlib.py` | Finds part connectors and their scene coordinates (90 dpi, honours rotation) |
| `custom_parts.py` | Writes `.fzp` + SVG views for the block parts |
| `tools/netdiff.py` | Compares the circuits of two builds, ignoring layout, breadboard holes and which pin of an internal bus (e.g. ESP32 GND) a wire uses |
| `tools/netcheck.py` | Prints the netlist of an unpacked `.fzz` (wire ends conduct, part buses honoured) and counts asymmetric connections |
| `tools/fzmodel.py` | Loads an unpacked `.fzz` for ad-hoc inspection of part and pin positions |
| `tools/render.sh` | Headless SVG export + PNG screenshot |

## Things to know

- Positions edited by hand in Fritzing are **not** read back: copy them into `gen/layout.py`, or a rebuild moves the parts back.
- Notes you add in Fritzing are kept, unless their text contains one of the titles in `GENERATED_NOTES` in `gen/notes.py`. `notes.py` asserts that the number of kept notes is 7; update that number when you add or remove one.
- The ESP32-S3-Pico and Jetson parts are user parts embedded in the `.fzz`; the build takes them from the current file.
