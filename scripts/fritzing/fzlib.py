"""Helpers to locate Fritzing part connectors in breadboard scene coordinates."""
import os, re, glob, math
import xml.etree.ElementTree as ET

SCR = os.path.dirname(os.path.abspath(__file__))
# Fritzing core parts library (extracted from the AppImage by setup.sh)
PARTS = os.environ.get('FRITZING_PARTS', os.path.expanduser('~/.cache/jetcar-fritzing/squashfs-root/fritzing-parts'))
if not os.path.isdir(PARTS):
    raise SystemExit(f'Fritzing parts library not found at {PARTS}; run scripts/fritzing/setup.sh or set FRITZING_PARTS')
USERP = os.path.expanduser('~/Documents/Fritzing/parts')
DPI = 90.0
EXTRA_DIRS = []   # dirs holding fzz-style flat files: part.X.fzp / svg.<view>.X.svg

def _strip(tag): return tag.split('}')[-1]

def find_fzp(module_id):
    cache = getattr(find_fzp, 'cache', None)
    if cache is None:
        cache = {}
        files = []
        for d in ('core', 'contrib', 'user', 'obsolete'):
            files += glob.glob(os.path.join(PARTS, d, '*.fzp'))
        files += glob.glob(os.path.join(USERP, 'user', '*.fzp'))
        for d in reversed(EXTRA_DIRS):   # later files win below, so the first dir takes priority, as in find_svg
            files += glob.glob(os.path.join(d, 'part.*.fzp'))
        for f in files:
            head = open(f, encoding='utf-8', errors='ignore').read(3000)
            m = re.search(r'moduleId\s*=\s*"([^"]+)"', head, re.I)
            if m: cache[m.group(1)] = f
        find_fzp.cache = cache
    return cache[module_id]

def find_svg(rel):
    view, fn = rel.split('/', 1)
    for d in EXTRA_DIRS:
        p = os.path.join(d, f'svg.{view}.{fn}')
        if os.path.exists(p): return p
    for base in (os.path.join(PARTS, 'svg', 'core'), os.path.join(PARTS, 'svg', 'contrib'),
                 os.path.join(PARTS, 'svg', 'obsolete'), os.path.join(USERP, 'svg', 'user'),
                 os.path.join(PARTS, 'svg', 'user')):
        p = os.path.join(base, rel)
        if os.path.exists(p): return p
    raise FileNotFoundError(rel)

def to_px(v, px_dpi=DPI):
    """SVG length -> scene px (90 dpi). px_dpi: what Fritzing assumes for bare px (72 for Illustrator files)."""
    m = re.match(r'([-\d.eE+]+)\s*([a-z%]*)', v.strip())
    n, u = float(m.group(1)), m.group(2)
    k = DPI / px_dpi
    return {'in': n * DPI, 'mm': n * DPI / 25.4, 'cm': n * DPI / 2.54, 'pt': n * DPI / 72, 'px': n * k, '': n * k}[u]

def mul(A, B):
    a, b, c, d, e, f = A; a2, b2, c2, d2, e2, f2 = B
    return [a*a2 + c*b2, b*a2 + d*b2, a*c2 + c*d2, b*c2 + d*d2, a*e2 + c*f2 + e, b*e2 + d*f2 + f]

def parse_transform(t):
    M = [1, 0, 0, 1, 0, 0]
    for name, args in re.findall(r'(\w+)\s*\(([^)]*)\)', t or ''):
        v = [float(x) for x in re.split(r'[\s,]+', args.strip()) if x]
        if name == 'matrix': T = v
        elif name == 'translate': T = [1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0]
        elif name == 'scale': T = [v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0]
        elif name == 'rotate':
            r = math.radians(v[0]); c, s = math.cos(r), math.sin(r)
            T = [c, s, -s, c, 0, 0]
            if len(v) == 3:
                T = mul(mul([1, 0, 0, 1, v[1], v[2]], T), [1, 0, 0, 1, -v[1], -v[2]])
        else: continue
        M = mul(M, T)
    return M

def apply(M, x, y):
    a, b, c, d, e, f = M
    return a*x + c*y + e, b*x + d*y + f

def path_bbox(d):
    toks = re.findall(r'[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?', d)
    x = y = sx = sy = 0; pts = []; cmd = None; i = 0
    nargs = {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'C': 6, 'S': 4, 'Q': 4, 'T': 2, 'A': 7, 'Z': 0}
    while i < len(toks):
        t = toks[i]
        if re.match(r'[A-Za-z]', t):
            cmd = t; i += 1
            if cmd in 'Zz': x, y = sx, sy; continue
        n = nargs[cmd.upper()]
        a = [float(v) for v in toks[i:i + n]]; i += n
        rel = cmd.islower(); C = cmd.upper()
        if C == 'H': x = a[0] + (x if rel else 0)
        elif C == 'V': y = a[0] + (y if rel else 0)
        elif C == 'A': x, y = (x + a[5], y + a[6]) if rel else (a[5], a[6])
        else:
            for k in range(0, n, 2):
                pts.append((x + a[k], y + a[k+1]) if rel else (a[k], a[k+1]))
            x, y = pts[-1]
        pts.append((x, y))
        if C == 'M':
            sx, sy = x, y; cmd = 'l' if rel else 'L'
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)

def elem_bbox(el):
    tag = _strip(el.tag)
    def g(k):
        v = el.get(k)
        return float(re.match(r'[-\d.eE+]+', v).group(0)) if v not in (None, '') else 0.0
    if tag == 'rect': return g('x'), g('y'), g('x') + g('width'), g('y') + g('height')
    if tag == 'circle': return g('cx') - g('r'), g('cy') - g('r'), g('cx') + g('r'), g('cy') + g('r')
    if tag == 'ellipse': return g('cx') - g('rx'), g('cy') - g('ry'), g('cx') + g('rx'), g('cy') + g('ry')
    if tag == 'line': return min(g('x1'), g('x2')), min(g('y1'), g('y2')), max(g('x1'), g('x2')), max(g('y1'), g('y2'))
    if tag in ('polygon', 'polyline'):
        n = [float(x) for x in re.split(r'[\s,]+', el.get('points').strip()) if x]
        return min(n[0::2]), min(n[1::2]), max(n[0::2]), max(n[1::2])
    if tag == 'path': return path_bbox(el.get('d'))
    if tag == 'g':
        boxes = []
        for ch in el:
            b = elem_bbox(ch)
            if b:
                M = parse_transform(ch.get('transform'))
                pts = [apply(M, b[0], b[1]), apply(M, b[2], b[3]), apply(M, b[0], b[3]), apply(M, b[2], b[1])]
                boxes.append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
        if boxes:
            return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    return None

class Part:
    def __init__(self, module_id, fzp=None):
        self.fzp = fzp or find_fzp(module_id)
        self.root = ET.parse(self.fzp).getroot()
        self.module_id = self.root.get('moduleId') or module_id
        self.title = self.root.findtext('title')
        self.conns = {}
        for c in self.root.iter('connector'):
            d = {'name': c.get('name'), 'desc': (c.findtext('description') or '').strip(), 'views': {}}
            v = c.find('views')
            if v is None: continue
            for view in v:
                p = view.find('p')
                if p is not None:
                    d['views'][view.tag] = (p.get('svgId'), p.get('layer'), p.get('terminalId'))
            self.conns[c.get('id')] = d
        self.svgs = {}
        for view in self.root.find('views'):
            l = view.find('layers')
            if l is not None and l.get('image'): self.svgs[view.tag] = l.get('image')
        self._cache = {}

    def svg_info(self, view='breadboardView'):
        if view in self._cache: return self._cache[view]
        path = find_svg(self.svgs[view])
        root = ET.parse(path).getroot()
        with open(path, errors='ignore') as fh: head = fh.read(1000)
        px_dpi = 72.0 if 'Illustrator' in head else DPI      # Fritzing reads Illustrator px as 72 dpi
        W, H = to_px(root.get('width'), px_dpi), to_px(root.get('height'), px_dpi)
        vb = [float(v) for v in re.split(r'[\s,]+', root.get('viewBox').strip())] if root.get('viewBox') else [0, 0, W, H]
        idx = {}
        def walk(el, M):
            M2 = mul(M, parse_transform(el.get('transform')))
            if el.get('id'): idx[el.get('id')] = (el, M2)
            for ch in el: walk(ch, M2)
        walk(root, [1, 0, 0, 1, 0, 0])
        info = dict(W=W, H=H, vb=vb, sx=W / vb[2], sy=H / vb[3], idx=idx, path=path)
        self._cache[view] = info
        return info

    def conn_pos(self, cid, view='breadboardView'):
        info = self.svg_info(view)
        svgid, layer, term = self.conns[cid]['views'][view]
        use = term if (term and term in info['idx']) else svgid
        el, M = info['idx'][use]
        b = elem_bbox(el)
        pts = [apply(M, b[0], b[1]), apply(M, b[2], b[3]), apply(M, b[0], b[3]), apply(M, b[2], b[1])]
        cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        return (cx - info['vb'][0]) * info['sx'], (cy - info['vb'][1]) * info['sy']

    def size(self, view='breadboardView'):
        i = self.svg_info(view); return i['W'], i['H']

    def find_pin(self, label):
        """Connector id by name, then by description (unique match required)."""
        for key in ('name', 'desc'):
            hits = [k for k, v in self.conns.items() if v[key] == label]
            if len(hits) == 1: return hits[0]
        raise KeyError(f'{self.title}: pin {label!r} not unique/found')
