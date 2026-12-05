"""Compare the circuits of two unpacked .fzz dirs, ignoring layout.

Usage: python3 netdiff.py <dir_a> <dir_b>
Nets are built from wires, part-to-part/breadboard connections and part buses. Breadboard holes and
wires are dropped from the result, and pins on one internal bus (e.g. the ESP32's GND pins) count as
one pin, so moving a wire to another GND pin of the same part is not reported as a change.
Exit status 1 when the circuits differ.
"""
import sys, os, glob, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fzlib

SKIP = ('WireModuleID', 'NoteModuleID')

def nets(d):
    fzlib.EXTRA_DIRS.insert(0, d)
    fzlib.find_fzp.cache = None          # re-index: the second build may contain parts the first lacks
    root = ET.parse(glob.glob(os.path.join(d, '*.fz'))[0]).getroot()
    par = {}
    def f(a):
        par.setdefault(a, a)
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    def u(a, b): par[f(a)] = f(b)
    info, parts = {}, {}
    for i in root.find('instances'):
        mi, mod = i.get('modelIndex'), i.get('moduleIdRef'); info[mi] = (mod, i.findtext('title') or '')
        bb = i.find('views/breadboardView')
        if bb is None: continue
        if mod == 'WireModuleID': u((mi, 'connector0'), (mi, 'connector1'))
        for c in bb.findall('connectors/connector'):
            for cc in c.findall('connects/connect'):
                u((mi, c.get('connectorId')), (cc.get('modelIndex'), cc.get('connectorId')))
    canon = {}
    for mi, (mod, _) in info.items():
        if mod in SKIP: continue
        try: p = parts.setdefault(mod, fzlib.Part(mod))
        except Exception: continue
        for b in p.root.iter('bus'):
            mem = [m.get('connectorId') for m in b.findall('nodeMember')]
            for m in mem: canon[(mi, m)] = 'bus:' + b.get('id')
            for m in mem[1:]: u((mi, mem[0]), (mi, m))
    groups = {}
    for a in list(par):
        mod, title = info[a[0]]
        if mod in SKIP or 'Breadboard' in mod: continue
        name = canon.get(a)
        if name is None:
            p = parts.get(mod); c = p.conns.get(a[1]) if p else None
            name = c['name'] if c else a[1]
        groups.setdefault(f(a), set()).add(f"{title.split(' ')[0]}:{name}")
    return {frozenset(g) for g in groups.values() if len(g) > 1}

A, B = nets(sys.argv[1]), nets(sys.argv[2])
only_a, only_b = A - B, B - A
for label, s in (('only in A', only_a), ('only in B', only_b)):
    for n in sorted(s, key=lambda n: sorted(n)): print(f'{label}: ' + ' | '.join(sorted(n)))
print(f'{len(A)} nets in A, {len(B)} nets in B, {len(only_a) + len(only_b)} differ')
sys.exit(1 if only_a or only_b else 0)
