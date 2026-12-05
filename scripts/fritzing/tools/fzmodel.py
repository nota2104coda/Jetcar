"""Load an unpacked fzz dir; give scene positions of instance connectors (handles rotation transforms)."""
import sys, os, glob, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fzlib
class Model:
    def __init__(self, d):
        self.d = d; fzlib.EXTRA_DIRS.insert(0, d)
        self.fz = glob.glob(os.path.join(d, '*.fz'))[0]
        self.tree = ET.parse(self.fz); self.root = self.tree.getroot()
        self.inst = {i.get('modelIndex'): i for i in self.root.find('instances')}
        self.parts = {}
    def by_title(self, prefix):
        hits = [i for i in self.inst.values() if (i.findtext('title') or '').startswith(prefix) and i.get('moduleIdRef') not in ('WireModuleID', 'NoteModuleID')]
        assert len(hits) == 1, (prefix, [h.findtext('title') for h in hits]); return hits[0]
    def part(self, inst):
        m = inst.get('moduleIdRef')
        if m not in self.parts: self.parts[m] = fzlib.Part(m)
        return self.parts[m]
    def geom(self, inst):
        g = inst.find('views/breadboardView/geometry'); t = g.find('transform')
        M = None
        if t is not None:
            M = [float(t.get(k)) for k in ('m11', 'm12', 'm21', 'm22', 'm31', 'm32')]
            if abs(M[0] - 1) < 1e-6 and abs(M[3] - 1) < 1e-6 and abs(M[1]) < 1e-6 and abs(M[2]) < 1e-6 and abs(M[4]) < 1e-3 and abs(M[5]) < 1e-3: M = None
        return float(g.get('x')), float(g.get('y')), M
    def pos(self, inst, pin):
        p = self.part(inst); cid = pin if pin.startswith('connector') else p.find_pin(pin)
        dx, dy = p.conn_pos(cid); x, y, M = self.geom(inst)
        if M:
            m11, m12, m21, m22, m31, m32 = M
            dx, dy = m11*dx + m21*dy + m31, m12*dx + m22*dy + m32
        return round(x + dx, 3), round(y + dy, 3)
    def bbox(self, inst):
        p = self.part(inst); w, h = p.size(); x, y, M = self.geom(inst)
        if M:
            m11, m12, m21, m22, m31, m32 = M
            pts = [(m11*a + m21*b + m31, m12*a + m22*b + m32) for a, b in ((0,0),(w,0),(0,h),(w,h))]
            return x+min(p[0] for p in pts), y+min(p[1] for p in pts), x+max(p[0] for p in pts), y+max(p[1] for p in pts)
        return x, y, x + w, y + h
