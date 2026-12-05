"""Print the breadboard netlist of an unpacked fzz directory (wire ends conduct; part buses honoured)."""
import sys, os, glob, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fzlib
d = sys.argv[1]; fzlib.EXTRA_DIRS.insert(0, d)
fz = glob.glob(os.path.join(d, '*.fz'))[0]
root = ET.parse(fz).getroot()
par = {}
def f(a):
    par.setdefault(a, a)
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def u(a, b): par[f(a)] = f(b)
info = {}; edges = set()
for i in root.find('instances'):
    mi, mod = i.get('modelIndex'), i.get('moduleIdRef'); info[mi] = (mod, i.findtext('title'))
    bb = i.find('views/breadboardView')
    if bb is None: continue
    if mod == 'WireModuleID': u((mi, 'connector0'), (mi, 'connector1'))
    for c in bb.findall('connectors/connector'):
        a = (mi, c.get('connectorId')); f(a)
        for cc in c.findall('connects/connect'):
            b = (cc.get('modelIndex'), cc.get('connectorId')); u(a, b); edges.add((a, b))
print('asymmetric connections:', sum(1 for a, b in edges if (b, a) not in edges))
parts = {}
def part(mod):
    if mod not in parts:
        try: parts[mod] = fzlib.Part(mod)
        except Exception: parts[mod] = None
    return parts[mod]
for mi, (mod, t) in info.items():
    p = part(mod) if mod not in ('WireModuleID', 'NoteModuleID') else None
    if p is None: continue
    for b in p.root.iter('bus'):
        mem = [m.get('connectorId') for m in b.findall('nodeMember')]
        for m in mem[1:]: u((mi, mem[0]), (mi, m))
def pname(mod, cid):
    p = part(mod)
    if p is None or cid not in p.conns: return cid
    c = p.conns[cid]; return c['name'] + (f"({c['desc']})" if c['desc'] and c['desc'] != c['name'] else '')
nets = {}
for a in list(par):
    if info[a[0]][0] == 'WireModuleID': continue
    nets.setdefault(f(a), []).append(a)
wired = {a for e in edges for a in e}
out = []
for v in nets.values():
    named = [x for x in v if x in wired]          # only pins that actually have a wire
    if len(named) < 2 and len(v) < 2: continue
    if not named: continue
    out.append(' | '.join(sorted(f"{info[m][1].split(' ')[0]}:{pname(info[m][0], c)}" for m, c in named)))
for line in sorted(out): print(' * ' + line)
