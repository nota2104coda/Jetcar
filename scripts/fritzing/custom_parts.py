"""Generate simple, clearly-labelled custom Fritzing parts (fzp + icon/breadboard/schematic/pcb SVGs),
written as fzz-style flat files: part.<id>.fzp, svg.<view>.<id>_<view>.svg"""
import os
from xml.sax.saxutils import escape

PX = 90.0; G = 9.0; PITCH = 18.0

def _svg(w, h, body):
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" version="1.2" '
            f'width="{w/PX:.4f}in" height="{h/PX:.4f}in" viewBox="0 0 {w:.3f} {h:.3f}">\n{body}\n</svg>\n')

def make_part(outdir, module_id, title, pins, body_w, body_h, color='#2b5d8a', text_color='#ffffff',
              lines=(), description='', label='M', pitch=PITCH, bus=False):
    """pins: list of (name, side[, description]); side in L/R/T/B.
    bus: True (all pins), a list of pin names (one bus), or a list of such lists (one bus each)."""
    sides = {s: [p for p in pins if p[1] == s] for s in 'LRTB'}
    m = G; W, H = body_w + 2 * m, body_h + 2 * m
    order = []; idx = 0
    for s in 'LRTB':
        for k, p in enumerate(sides[s]):
            order.append((idx, p, s, k)); idx += 1
    bb = ['<g id="breadboard">',
          f'<rect x="{m}" y="{m}" width="{body_w}" height="{body_h}" rx="4" fill="{color}" stroke="#111" stroke-width="1"/>']
    only_tb = not sides['L'] and not sides['R']
    ty = (m + body_h / 2 + 4) if only_tb else m + 13
    if only_tb and sides['T'] and sides['B']: ty = m + body_h / 2 + 4
    elif only_tb and sides['T']: ty = m + body_h - 6
    bb.append(f'<text x="{m + body_w/2}" y="{ty}" font-family="Droid Sans" font-size="10" font-weight="bold" '
              f'fill="{text_color}" text-anchor="middle">{escape(title)}</text>')
    for i, ln in enumerate(lines):
        bb.append(f'<text x="{m + body_w/2}" y="{ty + 11 + i*9}" font-family="Droid Sans" font-size="7" '
                  f'fill="{text_color}" text-anchor="middle">{escape(ln)}</text>')
    for i, p, s, k in order:
        n = len(sides[s]); span = (n - 1) * pitch
        if s in 'LR':
            y = m + body_h / 2 - span / 2 + k * pitch
            x = m / 2 if s == 'L' else W - m / 2
            lx, anc = (m + 3, 'start') if s == 'L' else (W - m - 3, 'end')
            bb.append(f'<text x="{lx}" y="{y + 2.5}" font-family="Droid Sans" font-size="7" fill="{text_color}" text-anchor="{anc}">{escape(p[0])}</text>')
        else:
            x = m + body_w / 2 - span / 2 + k * pitch
            y = m / 2 if s == 'T' else H - m / 2
            ly = m + 8 if s == 'T' else H - m - 3
            bb.append(f'<text x="{x}" y="{ly}" font-family="Droid Sans" font-size="6" fill="{text_color}" text-anchor="middle">{escape(p[0])}</text>')
        x, y = round(x * 2) / 2, round(y * 2) / 2
        bb.append(f'<rect id="connector{i}pin" x="{x-3}" y="{y-3}" width="6" height="6" fill="#c9a227" stroke="#6b5410" stroke-width="0.6"/>')
    bb.append('</g>')
    f = {v: f'{module_id}_{v}.svg' for v in ('breadboard', 'icon', 'schematic', 'pcb')}
    open(os.path.join(outdir, 'svg.breadboard.' + f['breadboard']), 'w').write(_svg(W, H, '\n'.join(bb)))
    open(os.path.join(outdir, 'svg.icon.' + f['icon']), 'w').write(_svg(W, H, '\n'.join(bb).replace('id="breadboard"', 'id="icon"')))

    left = [o for o in order if o[2] in 'LT']; right = [o for o in order if o[2] in 'RB']
    rows = max(len(left), len(right), 2)
    sw = max(G * 12, G * (len(title) // 2 + 4)); sh = (rows + 1) * G + 18; SW = sw + 2 * G
    sc = ['<g id="schematic">', f'<rect x="{G}" y="0.5" width="{sw}" height="{sh-1}" fill="#ffffff" stroke="#000" stroke-width="1"/>',
          f'<text x="{G + sw/2}" y="{sh - 5}" font-family="Droid Sans" font-size="7" text-anchor="middle">{escape(title)}</text>']
    for col, lst in ((0, left), (1, right)):
        for r, (i, p, s, k) in enumerate(lst):
            y = G * (r + 1)
            x1, x2, tx, anc = (0, G, G + 2, 'start') if col == 0 else (SW - G, SW, SW - G - 2, 'end')
            tpx = 0 if col == 0 else SW - 0.5
            sc.append(f'<line id="connector{i}pin" x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#000" stroke-width="1"/>')
            sc.append(f'<rect id="connector{i}terminal" x="{tpx}" y="{y-0.5}" width="0.5" height="1" fill="none"/>')
            sc.append(f'<text x="{tx}" y="{y+2.5}" font-family="Droid Sans" font-size="6" text-anchor="{anc}">{escape(p[0])}</text>')
    sc.append('</g>')
    open(os.path.join(outdir, 'svg.schematic.' + f['schematic']), 'w').write(_svg(SW, sh, '\n'.join(sc)))

    n = len(order); PW, PH = G * (n + 1), G * 3
    pc = ['<g id="silkscreen">', f'<rect x="1" y="1" width="{PW-2}" height="{PH-2}" fill="none" stroke="#fff" stroke-width="1"/>', '</g>',
          '<g id="copper1"><g id="copper0">']
    pc += [f'<circle id="connector{i}pin" cx="{G*(i+1)}" cy="{PH/2}" r="2.6" fill="none" stroke="#F7BD13" stroke-width="1.8"/>' for i, *_ in order]
    pc.append('</g></g>')
    open(os.path.join(outdir, 'svg.pcb.' + f['pcb']), 'w').write(_svg(PW, PH, '\n'.join(pc)))

    conns = []
    for i, p, s, k in order:
        conns.append(f'''  <connector id="connector{i}" type="male" name="{escape(p[0])}">
   <description>{escape(p[2] if len(p) > 2 else p[0])}</description>
   <views>
    <breadboardView><p layer="breadboard" svgId="connector{i}pin"/></breadboardView>
    <schematicView><p layer="schematic" svgId="connector{i}pin" terminalId="connector{i}terminal"/></schematicView>
    <pcbView><p layer="copper0" svgId="connector{i}pin"/><p layer="copper1" svgId="connector{i}pin"/></pcbView>
   </views>
  </connector>''')
    buses = ''
    if bus:
        groups = [bus] if (bus is True or isinstance(bus[0], str)) else bus
        lines_ = []
        for gi, grp in enumerate(groups):
            mem = ''.join(f'<nodeMember connectorId="connector{i}"/>' for i, p, s, k in order if grp is True or p[0] in grp)
            lines_.append(f'  <bus id="bus{gi}">{mem}</bus>')
        buses = ' <buses>\n' + '\n'.join(lines_) + '\n </buses>\n'
    fzp = f'''<?xml version="1.0" encoding="UTF-8"?>
<module moduleId="{module_id}" referenceFile="{module_id}.fzp" fritzingVersion="1.0.6">
 <version>1</version>
 <author>Jetcar project (generated)</author>
 <title>{escape(title)}</title>
 <label>{label}</label>
 <date>2026-11-25</date>
 <tags><tag>Jetcar</tag><tag>Roomba</tag></tags>
 <properties><property name="family">{escape(title)}</property></properties>
 <description>{escape(description)}</description>
 <views>
  <iconView><layers image="icon/{f['icon']}"><layer layerId="icon"/></layers></iconView>
  <breadboardView><layers image="breadboard/{f['breadboard']}"><layer layerId="breadboard"/></layers></breadboardView>
  <schematicView><layers image="schematic/{f['schematic']}"><layer layerId="schematic"/></layers></schematicView>
  <pcbView><layers image="pcb/{f['pcb']}"><layer layerId="silkscreen"/><layer layerId="copper0"/><layer layerId="copper1"/></layers></pcbView>
 </views>
 <connectors>
{chr(10).join(conns)}
 </connectors>
{buses}</module>
'''
    open(os.path.join(outdir, f'part.{module_id}.fzp'), 'w').write(fzp)
