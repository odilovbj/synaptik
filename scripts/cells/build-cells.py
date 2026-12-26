"""Turns traced neurons (SWC or Neurolucida ASC) into the small files the 3D views read.

usage: python build-cells.py <folder with the source tracings> <output folder>
Sources, licences and citations are in docs/DATA_AND_LICENCES.md. Nothing is invented here:
  * every branch point and ending of the tracing is kept,
  * a branch is averaged lightly along its length, because tracing leaves a zigzag of about 1 um,
  * points that lie on a straight line are dropped (tolerance below),
  * the cell body and the first few um of each branch are joined into one smooth surface (marching cubes).
"""
import base64, json, re, sys, zlib
import numpy as np
from scipy.ndimage import gaussian_filter1d
from skimage.measure import marching_cubes

CELLS = [
    # id, file, tolerance dendrite/axon (um), smoothing (um), flip y, turn
    ('human-pyramidal', 'h_HL5PN1.swc', .22, .45, 2.5, None),
    ('human-martinotti', 'h_HL5MN1.swc', .22, .40, 2.2, None),
    ('human-basket', 'h_HL5BN1.swc', .22, .40, 2.2, None),
    ('human-purkinje', 'humanPC.asc', .30, .45, 2.0, None),
    ('rat-ca1', 'ca1.json', .20, .40, 3.0, None),
]

def swc(path):
    rows = []
    for l in open(path, errors='ignore'):
        q = l.split()
        if len(q) >= 7 and not l.startswith('#'):
            rows.append([float(v) for v in q[:7]])
    return rows

def asc(path):
    """Neurolucida text: returns rows like SWC. The cell body contour becomes one sphere of the same area."""
    t = re.sub(r';[^\n]*', '', open(path, errors='ignore').read())
    t = re.sub(r'"[^"]*"', '"', t)
    tok = re.findall(r'[()|<>]|[^\s()|<>]+', t)
    i = 0; rows = []; n = [1]; contour = []
    def parse():
        nonlocal i
        out = []
        while i < len(tok):
            k = tok[i]; i += 1
            if k == '(': out.append(parse())
            elif k == ')': return out
            else: out.append(k)
        return out
    sys.setrecursionlimit(100000)
    top = parse()
    def num(x): return isinstance(x, list) and len(x) >= 4 and all(isinstance(v, str) for v in x[:4]) and re.match(r'^-?[\d.]+(e-?\d+)?,?$', x[0]) is not None
    def f(v): return float(v.rstrip(','))
    KIND = {'Axon': 2, 'Dendrite': 3, 'Apical': 4}
    def tree(node, kind, parent):
        # a node is a run of points, then possibly one list holding branches split by '|'
        for x in node:
            if num(x):
                n[0] += 1; rows.append([n[0], kind, f(x[0]), f(x[1]), f(x[2]), f(x[3]) / 2, parent]); parent = n[0]
            elif isinstance(x, list) and any(isinstance(y, list) for y in x):
                part = []; groups = []
                for y in x:
                    if y == '|': groups.append(part); part = []
                    else: part.append(y)
                groups.append(part)
                if len(groups) > 1 or any(num(y) for y in x):
                    for g in groups: tree(g, kind, parent)
    for item in top:
        if not isinstance(item, list): continue
        names = {y[0] for y in item if isinstance(y, list) and y and isinstance(y[0], str)}
        if 'CellBody' in names: contour += [[f(x[0]), f(x[1]), f(x[2])] for x in item if num(x)]
        else:
            k = next((KIND[a] for a in KIND if a in names), None)
            if k: tree(item, k, 1)
    c = np.array(contour); print('  contour points', len(c), 'span', np.ptp(c, 0).round(1))
    from scipy.spatial import ConvexHull
    area = ConvexHull(c[:, :2]).volume; r = float(np.sqrt(area / np.pi)); m = c.mean(0)
    return [[1, 1, *m, r, -1]] + rows

def rdp(p, tol):
    keep = np.zeros(len(p), bool); keep[[0, -1]] = True; st = [(0, len(p) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        d = p[b] - p[a]; L = d @ d; q = p[a + 1:b] - p[a]
        u = np.clip(q @ d / L, 0, 1)[:, None] if L > 0 else 0
        e = np.linalg.norm(q - u * d, axis=1); k = int(e.argmax())
        if e[k] > tol: keep[a + 1 + k] = True; st += [(a, a + 1 + k), (a + 1 + k, b)]
    return keep

def branches(rows):
    by = {int(r[0]): r for r in rows}; kids = {}
    for r in rows: kids.setdefault(int(r[6]), []).append(int(r[0]))
    soma = [r for r in rows if r[1] == 1]; root = soma[0]
    out = []; st = []
    for s in soma:
        for k in kids.get(int(s[0]), []):
            if by[k][1] != 1: st.append((k, -1, s))
    lost = sum(1 for r in rows if int(r[6]) not in by and r[1] != 1)
    while st:
        k, par, start = st.pop(); r = by[k]; pts = [start[2:6], r[2:6]] if par >= 0 else [r[2:6]]
        first = par < 0; kind = int(r[1])
        while len(kids.get(k, [])) == 1 and by[kids[k][0]][1] == kind:
            k = kids[k][0]; pts.append(by[k][2:6])
        me = len(out); out.append(dict(kind=kind, parent=par, p=np.array(pts, float), first=first))
        for c in kids.get(k, []): st.append((c, me, by[k]))
    return soma, out, lost

def smooth(p, um):
    if len(p) < 5: return p
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1))]
    if s[-1] < 1e-6: return p[[0, -1]]
    step = .4; n = max(5, int(s[-1] / step) + 1); g = np.linspace(0, s[-1], n); q = np.stack([np.interp(g, s, p[:, c]) for c in range(4)], 1)
    a, b = q[0].copy(), q[-1].copy(); h = um / (g[1] - g[0])
    z = np.empty_like(q)
    for c in range(4): 
        line = a[c] + (b[c] - a[c]) * g / g[-1] if c < 3 else 0
        z[:, c] = gaussian_filter1d(q[:, c] - line, h if c < 3 else h * 1.6, mode='nearest' if c == 3 else 'constant') + line
    z[0, :3], z[-1, :3] = a[:3], b[:3]
    return z

def cone(P, a, b, ra, rb):
    d = b - a; L = max(d @ d, 1e-9); u = np.clip(((P - a) @ d) / L, 0, 1)
    return np.linalg.norm(P - a - u[..., None] * d, axis=-1) - (ra + (rb - ra) * u)

def body(soma, B, reach):
    """One surface for the cell body and the roots of its branches."""
    c = np.array([s[2:5] for s in soma]); rad = np.array([s[5] for s in soma]); R = rad.max(); mid = c[rad.argmax()]
    lo = c.min(0) - R - reach; hi = c.max(0) + R + reach; h = max(.6, R / 13); n = np.ceil((hi - lo) / h).astype(int) + 1
    G = np.stack(np.meshgrid(*[lo[i] + h * np.arange(n[i]) for i in range(3)], indexing='ij'), -1)
    F = None
    def join(f, k):
        nonlocal F
        if F is None: F = f; return
        w = np.clip(.5 + .5 * (F - f) / k, 0, 1); F = F * (1 - w) + f * w - k * w * (1 - w)
    if len(soma) == 1: join(np.linalg.norm(G - mid, axis=-1) - R, 1)
    for s, t in zip(soma[:-1], soma[1:]):
        f = cone(G, np.array(s[2:5]), np.array(t[2:5]), s[5], t[5]); F = f if F is None else np.minimum(F, f)
    for b in B:
        if b['parent'] >= 0: continue
        p = b['p']; near = c[np.linalg.norm(c - p[0, :3], axis=1).argmin()]; i = len(soma) and np.linalg.norm(c - p[0, :3], axis=1).argmin()
        d0 = p[0, :3] - near; e = np.linalg.norm(d0)
        r0 = max(p[0, 3], .3); start = near if e > 1e-3 else mid
        f = cone(G, start, p[0, :3], min(rad[i] * .8, r0 * 1.6), r0)
        for u, v in zip(p[:-1], p[1:]):
            if np.linalg.norm(u[:3] - near) > R + reach + 3: break
            f = np.minimum(f, cone(G, u[:3], v[:3], max(u[3], .25), max(v[3], .25)))
        join(f, min(R * .55, r0 * 2.6))
    # stop the surface where the tubes take over
    F = np.maximum(F, np.linalg.norm(G - mid, axis=-1) - (R + reach) if len(soma) == 1 else F)
    v, t, nn, _ = marching_cubes(F, 0, spacing=(h,) * 3, gradient_direction='ascent')
    return v + lo, t, nn

def pack(a, kind): return base64.b64encode(zlib.compress(np.asarray(a, kind).tobytes(), 9)[2:-4]).decode()

def main(src, dst):
    for name, file, td, ta, sm, _ in CELLS:
        rows = json.load(open(f'{src}/{file}')) if file.endswith('json') else (asc if file.endswith('asc') else swc)(f'{src}/{file}')
        soma, B, lost = branches(rows)
        rawk = {}
        for b in B: rawk[b['kind']] = rawk.get(b['kind'], 0) + np.linalg.norm(np.diff(b['p'][:, :3], axis=0), axis=1).sum()
        raw = sum(np.linalg.norm(np.diff(b['p'][:, :3], axis=0), axis=1).sum() for b in B)
        o = np.array(soma[np.argmax([s[5] for s in soma])][2:5])
        for s in soma: s[2:5] = (np.array(s[2:5]) - o).tolist()
        for b in B: b['p'][:, :3] -= o; b['p'] = smooth(b['p'], sm)
        alls = np.concatenate([b['p'] for b in B if b['kind'] != 2]); up = alls[:, 1].mean(); tall = [b for b in B if b['kind'] == 4]
        if tall: up = np.concatenate([b['p'] for b in tall])[:, 1].mean()
        turn = up < 0
        if tall:  # the main dendrite of a pyramidal cell runs toward the surface of the brain, so it stands upright here
            q = np.concatenate([b['p'] for b in tall])[:, :3]; q = q[np.argsort(-np.linalg.norm(q, axis=1))[:max(20, len(q) // 5)]].mean(0); a = np.pi / 2 - np.arctan2(q[1], q[0]); c_, s_ = np.cos(a), np.sin(a); W = np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1]]); turn = False
            for b in B: b['p'][:, :3] = b['p'][:, :3] @ W.T
            for s in soma: s[2:5] = (W @ np.array(s[2:5])).tolist()
        if turn:  # half a turn about the depth axis, so that the pia or the dendrites are at the top; no mirror
            for b in B: b['p'][:, :2] *= -1
            for s in soma: s[2] *= -1; s[3] *= -1
        R = max(s[5] for s in soma); V, T, N = body(soma, B, 9)
        dist = [0.] * len(B); pts = []; heads = []; stats = dict()
        for i, b in enumerate(B):
            p = b['p']; seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1))]; stats[b['kind']] = stats.get(b['kind'], 0) + seg[-1]
            s0 = dist[b['parent']] if b['parent'] >= 0 else np.linalg.norm(p[0, :3]); dist[i] = s0 + seg[-1]
            k = rdp(p[:, :3], ta if b['kind'] == 2 else td); k |= np.r_[False, np.diff(np.floor(seg / 24)) > 0]; p = p[k]
            heads.append([b['kind'], b['parent'], len(p), round(s0 * 10)]); pts.append(p)
        P = np.concatenate(pts); heads = np.array(heads)
        assert abs(P[:, :3]).max() * 10 < 32767
        kids = {}
        for b in B:
            if b['parent'] >= 0: kids[b['parent']] = kids.get(b['parent'], 0) + 1
        q = np.round(V * 100).astype(int); step = 10
        out = dict(id=name, points=len(P), branches=len(B), somaVerts=len(V), somaTris=len(T), somaRadius=round(R, 2),
                   xyz=pack(np.round(P[:, :3] * 10).T, '<i2'), r=pack(np.round(P[:, 3] * 100), '<u2'), heads=pack(heads.T, '<i4'),
                   sv=pack(q.T, '<i2'), sn=pack(np.round(N * 127).T, 'i1'), st=pack(T, '<u2'),
                   length={int(k): round(float(v)) for k, v in rawk.items()},
                   span=[round(float(v)) for v in (P[:, :3].max(0) - P[:, :3].min(0))])
        s = json.dumps(out, separators=(',', ':')); open(f'{dst}/cell-{name}.json', 'w').write(s)
        print(name, 'turned' if turn else '', 'branches', len(B), 'points', len(rows), '->', len(P), 'soma tris', len(T), 'radius', round(R, 1), 'lost roots', lost, 'traced mm', round(raw / 1000, 2), 'kept', {k: round(v / 1000, 2) for k, v in stats.items()}, 'span', out['span'], 'KB', len(s) // 1024)

main(sys.argv[1], sys.argv[2])
