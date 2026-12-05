"""Generate docs/designs/wiring/wiring-Roomba-Jetson-esp32.fzz.
Roomba 690 + Jetson Orin Nano + ESP32-S3-Pico + MPU6050 + LD2450 + LD06
+ rear sonar (3.3 V) + rear cliff sensor + VL53L5CX + 2.4" ILI9341 TFT + SO-ARM101 arm (servo bus).
Usage: python3 build.py <committed_unpacked_dir> <out_dir> [breadboard]
  'breadboard' builds the variant with the ESP32, LS1, MPU6050 and D1 on a full-size breadboard
  (wiring-Roomba-Jetson-esp32-breadboard.fzz, layout from layout_breadboard.py).
  committed dir supplies the embedded ESP32/Jetson user parts and the existing note texts.
"""
import os, sys, glob, zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import fzlib, custom_parts as cp

SRC, OUT = sys.argv[1], sys.argv[2]
VARIANT = sys.argv[3] if len(sys.argv) > 3 else 'main'
assert VARIANT in ('main', 'breadboard'), VARIANT
os.makedirs(OUT, exist_ok=True)
FZ_NAME = 'wiring-Roomba-Jetson-esp32' + ('-breadboard' if VARIANT == 'breadboard' else '')
fzlib.EXTRA_DIRS[:0] = [OUT, SRC]

# ---------------------------------------------------------------- custom parts
CUSTOM = {}
def custom(key, **kw):
    cp.make_part(OUT, **kw); CUSTOM[key] = kw['module_id']
exec(open(os.path.join(HERE, 'custom_defs.py')).read())

CORE = os.path.join(fzlib.PARTS, 'core')
TYPES = {
    'fuse': 'fuse_with_handler_cff5', 'toggle': '1238DBDC00-toggle-switch',
    'lm2596': 'RioRand_LM2596_94ce9810d0922bc731e2f315085d46ab_1',
    'shifter': 'I2C_level_converter_444e27d4b4b231371fe2ccfc428902c1_1',
    'mpu': 'MPU6050_GY521_782354e339f672575bb20992ece4ab1b_9', 'din7': 'SparkFun-Connectors-DIN7-',
    'diode': '145554CBFC44diode', 'jack': 'SparkFun-Connectors-POWER_JACK-PTH',
    'esp32': 'waveshare-ESP32-Pico-tht_1', 'jetson': 'jetson_nano_7eff133ef6a9041c14c0020453c8b1b7_6',
    'sonar': 'hc-sr0489a24442a28f4051a3a8757dd4825d87', 'cliff': 'fc-51_85d98481ce3be6f2e9b641181c0f798b_1',
    'tof': 'sparkfun-sen18642_1', 'bboard': 'Breadboard-RSR03MB102-ModuleID',
}
TYPES.update(CUSTOM)
EMBED_USER = ['waveshare-ESP32-Pico-tht_1', 'jetson_nano_7eff133ef6a9041c14c0020453c8b1b7_6', 'sparkfun-sen18642_1']

PARTCACHE = {}
def P(t):
    if t not in PARTCACHE: PARTCACHE[t] = fzlib.Part(TYPES[t])
    return PARTCACHE[t]

_idx = [1000]
def nid():
    _idx[0] += 7; return _idx[0]

INST = {}
def place(name, t, x, y, title, rot=0):
    INST[name] = dict(type=t, x=x, y=y, title=title, idx=nid(), conns={}, rot=rot)

def rot_matrix(name):
    i = INST[name]; w, h = P(i['type']).size(); cx, cy = w / 2, h / 2
    if i['rot'] == 90:  return (0, 1, -1, 0, cx + cy, cy - cx)
    if i['rot'] == -90: return (0, -1, 1, 0, cx - cy, cx + cy)
    if i['rot'] == 180: return (-1, 0, 0, -1, w, h)
    return None

def cid_of(name, pin):
    return pin if pin.startswith('connector') else P(INST[name]['type']).find_pin(pin)

def pos(name, pin):
    i = INST[name]; dx, dy = P(i['type']).conn_pos(cid_of(name, pin)); M = rot_matrix(name)
    if M:
        m11, m12, m21, m22, m31, m32 = M
        dx, dy = m11*dx + m21*dy + m31, m12*dx + m22*dy + m32
    return (round(i['x'] + dx, 3), round(i['y'] + dy, 3))

def align(name, pin, x=None, y=None):
    px, py = pos(name, pin)
    if x is not None: INST[name]['x'] = round(INST[name]['x'] + x - px, 3)
    if y is not None: INST[name]['y'] = round(INST[name]['y'] + y - py, 3)

WIRES = []
COL = dict(vbat='#ab58a2', v19='#8c3b00', v5='#cc1414', v33='#ff7033', gnd='#404040', roomba='#ffe24d',
           uart='#418dd9', uart2='#47cc79', i2c='#ffffff', misc='#999999', spi='#8c3b00', spi2='#ab58a2', sens='#00a0a0',
           v12='#e6a100', sbus='#9b59b6')
THICK = 44.4444; NORMAL = 22.2222

def connect(a, b, color, route=None, mils=NORMAL):
    p0, p1 = pos(*a), pos(*b)
    mids = route(p0, p1) if callable(route) else (route or [])
    pts = [p0] + [tuple(m) for m in mids] + [p1]
    clean = [pts[0]]
    for p in pts[1:]:
        if abs(p[0]-clean[-1][0]) > 1e-6 or abs(p[1]-clean[-1][1]) > 1e-6: clean.append(p)
    pts = clean
    ids = [nid() for _ in range(len(pts) - 1)]
    for k in range(len(pts) - 1):
        w = dict(idx=ids[k], p0=pts[k], p1=pts[k+1], color=color, mils=mils, c0=[], c1=[])
        if k == 0:
            ca = cid_of(*a); w['c0'].append((INST[a[0]]['idx'], ca, layer_of(a[0])))
            INST[a[0]]['conns'].setdefault(ca, []).append((ids[k], 'connector0', 'breadboardWire'))
        else: w['c0'].append((ids[k-1], 'connector1', 'breadboardWire'))
        if k == len(pts) - 2:
            cb = cid_of(*b); w['c1'].append((INST[b[0]]['idx'], cb, layer_of(b[0])))
            INST[b[0]]['conns'].setdefault(cb, []).append((ids[k], 'connector1', 'breadboardWire'))
        else: w['c1'].append((ids[k+1], 'connector0', 'breadboardWire'))
        WIRES.append(w)

def hv(p0, p1): return [(p1[0], p0[1])]
def vh(p0, p1): return [(p0[0], p1[1])]
def hvh(x): return lambda p0, p1: [(x, p0[1]), (x, p1[1])]
def vhv(y): return lambda p0, p1: [(p0[0], y), (p1[0], y)]
def hvhv(x, y): return lambda p0, p1: [(x, p0[1]), (x, y), (p1[0], y)]      # out, down/up to y, across, into pin

def layer_of(name): return 'breadboardbreadboard' if INST[name]['type'] == 'bboard' else 'breadboard'

def seat(name, board, first_pin, first_hole, expect=None):
    """Plug a part into a breadboard: move it so first_pin sits on first_hole, then connect every
    pin that lands on a hole (both directions, as Fritzing saves them). expect: pins that must land."""
    hx, hy = pos(board, first_hole); align(name, first_pin, x=hx, y=hy)
    holes = {h: pos(board, h) for h in P(INST[board]['type']).conns}
    seated = {}
    for cid in P(INST[name]['type']).conns:
        px, py = pos(name, cid)
        h = min(holes, key=lambda k: (holes[k][0] - px) ** 2 + (holes[k][1] - py) ** 2)
        if (holes[h][0] - px) ** 2 + (holes[h][1] - py) ** 2 > 1.5 ** 2: continue
        seated[cid] = h
        INST[name]['conns'].setdefault(cid, []).append((INST[board]['idx'], h, 'breadboardbreadboard'))
        INST[board]['conns'].setdefault(h, []).append((INST[name]['idx'], cid, 'breadboard'))
    for pin in (expect or []):
        assert cid_of(name, pin) in seated, (name, pin, 'not on a hole')
    return seated

NOTES = []
def note(x, y, w, h, html):
    NOTES.append(dict(idx=nid(), x=x, y=y, w=w, h=h, html=html))

exec(open(os.path.join(HERE, 'layout_breadboard.py' if VARIANT == 'breadboard' else 'layout.py')).read())
exec(open(os.path.join(HERE, 'notes.py')).read())

# ---------------------------------------------------------------- write .fz
def q(s): return escape(s, {'"': '&quot;'})
out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<module fritzingVersion="1.0.6.2025-10-07.1.0.5rc1-97-g04e5bb02" icon=".png">',
       ' <views>',
       '  <view name="breadboardView" backgroundColor="#ffffff" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0" colorWiresByLength="0"/>',
       '  <view name="schematicView" backgroundColor="#ffffff" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>',
       '  <view name="pcbView" backgroundColor="#333333" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>',
       ' </views>', ' <instances>']
z = [2.5]
def zz(): z[0] += 0.0001; return f'{z[0]:.5f}'
for name, i in INST.items():
    mid = TYPES[i['type']]; fzp = P(i['type']).fzp
    path = os.path.basename(fzp).replace('part.', '', 1) if (mid in EMBED_USER or i['type'] in CUSTOM) else fzp.replace(fzlib.PARTS, 'fritzing-parts')
    out.append(f'  <instance moduleIdRef="{q(mid)}" modelIndex="{i["idx"]}" path="{q(path)}">')
    out.append(f'   <title>{escape(i["title"])}</title>')
    out.append('   <views>')
    M = rot_matrix(name)
    tr = (f'<transform m11="{M[0]}" m12="{M[1]}" m13="0" m21="{M[2]}" m22="{M[3]}" m23="0" m31="{M[4]}" m32="{M[5]}" m33="1"/>') if M else ''
    tg = ''
    if i['type'] not in CUSTOM:
        tx, ty = i.get('title_at') or (i['x'], i['y'] - 12)       # optional label position override
        tg = f'<titleGeometry visible="{'false' if i.get('title_hidden') else 'true'}" x="{tx}" y="{ty}" z="{zz()}" xOffset="{round(tx - i["x"], 3):g}" yOffset="{round(ty - i["y"], 3):g}" textColor="#000000" fontSize="7"><displayKey key=""/></titleGeometry>'
    lay = layer_of(name); gz = f'{1.5 + z[0] - 2.5:.5f}' if lay == 'breadboardbreadboard' else zz()
    out.append(f'    <breadboardView layer="{lay}"><geometry z="{gz}" x="{i["x"]}" y="{i["y"]}">{tr}</geometry>{tg}<connectors>')
    for cid, lst in i['conns'].items():
        cs = ''.join(f'<connect connectorId="{wc}" modelIndex="{wi}" layer="{wl}"/>' for wi, wc, wl in lst)
        out.append(f'     <connector connectorId="{cid}" layer="{lay}"><geometry x="0" y="0"/><connects>{cs}</connects></connector>')
    out.append('    </connectors></breadboardView>')
    out.append(f'    <schematicView layer="schematic"><geometry z="{zz()}" x="{i["x"]}" y="{i["y"]}"/></schematicView>')
    out.append(f'    <pcbView layer="copper0"><geometry z="{zz()}" x="{i["x"]}" y="{i["y"]}"/></pcbView>')
    out.append('   </views>')
    out.append('  </instance>')
for n, w in enumerate(WIRES):
    x0, y0 = w['p0']; x1, y1 = w['p1']
    cx = lambda lst: ''.join(f'<connect connectorId="{c}" modelIndex="{m}" layer="{l}"/>' for m, c, l in lst)
    out.append(f'''  <instance moduleIdRef="WireModuleID" modelIndex="{w['idx']}" path=":/resources/parts/core/wire.fzp">
   <title>Wire{n+1}</title>
   <views>
    <breadboardView layer="breadboardWire">
     <geometry z="{3.5 + n*0.0001:.5f}" x="{x0}" y="{y0}" x1="0" y1="0" x2="{round(x1-x0,3)}" y2="{round(y1-y0,3)}" wireFlags="64"/>
     <wireExtras mils="{w['mils']}" color="{w['color']}" opacity="1" banded="0"/>
     <connectors>
      <connector connectorId="connector0" layer="breadboardWire"><geometry x="0" y="0"/><connects>{cx(w['c0'])}</connects></connector>
      <connector connectorId="connector1" layer="breadboardWire"><geometry x="0" y="0"/><connects>{cx(w['c1'])}</connects></connector>
     </connectors>
    </breadboardView>
   </views>
  </instance>''')
for k, nt in enumerate(NOTES):
    out.append(f'''  <instance moduleIdRef="NoteModuleID" modelIndex="{nt['idx']}" path=":/resources/parts/core/note.fzp">
   <title>Note{k+1}</title>
   <text>{escape(nt['html'])}</text>
   <views><breadboardView layer="breadboardNote"><geometry z="{6.5 + k*0.0001:.5f}" x="{nt['x']}" y="{nt['y']}" width="{nt['w']}" height="{nt['h']}"/></breadboardView></views>
  </instance>''')
out += [' </instances>', '</module>', '']
open(os.path.join(OUT, FZ_NAME + '.fz'), 'w').write('\n'.join(out))

# ---------------------------------------------------------------- embed user parts + pack
import shutil
import re as _re
for mid in EMBED_USER:
    p = fzlib.Part(mid)
    fzp_txt = open(p.fzp).read()
    for view, img in p.svgs.items():
        v, fn = img.split('/', 1)
        src = fzlib.find_svg(img)
        if view == 'iconView' and v != 'icon':
            # embedded parts need their icon under svg.icon.*; point iconView at an icon copy
            fzp_txt = _re.sub(r'(<iconView>\s*<layers image=")' + _re.escape(img), r'\g<1>icon/' + fn, fzp_txt)
            v = 'icon'
        dst = os.path.join(OUT, f'svg.{v}.{fn}')
        if os.path.abspath(src) != os.path.abspath(dst): shutil.copy(src, dst)
    open(os.path.join(OUT, 'part.' + os.path.basename(p.fzp).replace('part.', '', 1)), 'w').write(fzp_txt)
fzz = os.path.join(OUT, FZ_NAME + '.fzz')
with zipfile.ZipFile(fzz, 'w', zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.fzz'): continue
        zf.write(os.path.join(OUT, f), f)
print('wrote', fzz, len(INST), 'parts', len(WIRES), 'wire segments', len(NOTES), 'notes')
