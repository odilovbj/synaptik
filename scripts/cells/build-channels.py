"""Makes the molecular surfaces from Protein Data Bank entries (CC0).

usage: python build-channels.py <folder with mmCIF files> <output folder>
The surface is the 2.6 angstrom (hi) or 6 angstrom (lo) isosurface of a density made by placing a Gaussian on every heavy atom.
The membrane is placed by the program: it looks for the 30 angstrom slab whose exposed residues are the most hydrophobic.
"""
import base64, json, sys, zlib
import gemmi, numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

M = [  # id, file, chains (None = all protein), chain that must be outside / inside the cell
    ('nav', '7DTD.cif', ['A', 'B'], ('out', 'B'), None),
    ('cav', '8X90.cif', None, ('out', None), None),
    ('kv', '3LUT-assembly1.cif', None, ('in', 'A'), ('B', 'B-2')),
    ('ampa', '5WEO.cif', ['A', 'B', 'C', 'D'], ('out', None), ('A', 'C')),
    ('nmda', '7EU7.cif', ['A', 'B', 'C', 'D'], ('out', None), ('A', 'C')),
    ('gaba', '6X3X.cif', ['A', 'B', 'C', 'D', 'E'], ('out', None), ('A', 'C')),
]
KD = dict(ILE=4.5, VAL=4.2, LEU=3.8, PHE=2.8, CYS=2.5, MET=1.9, ALA=1.8, GLY=-.4, THR=-.7, SER=-.8, TRP=-.9, TYR=-1.3, PRO=-1.6, HIS=-3.2, GLU=-3.5, GLN=-3.5, ASP=-3.5, ASN=-3.5, LYS=-3.9, ARG=-4.5)

def load(path, chains):
    s = gemmi.read_structure(path); s.setup_entities(); X = []; C = []; R = []; names = []; ions = []
    for ch in s[0]:
        if chains and ch.name not in chains: continue
        got = False
        for r in ch:
            if r.name in KD:
                got = True
                for a in r:
                    if a.element.name != 'H': X.append(a.pos.tolist()); C.append(len(names)); R.append((len(names), r.seqid.num, r.name, a.name))
            elif len(r) == 1 and r[0].element.name in ('K', 'NA', 'CA'): ions.append([*r[0].pos.tolist(), r[0].element.name])
        if got: names.append(ch.name)
    return np.array(X), np.array(C), R, names, ions

def orient(X, C, R, rule, names, pair):
    ca = np.array([i for i, r in enumerate(R) if r[3] == 'CA']); P = X[ca]; T = cKDTree(X); n = np.array([len(v) for v in T.query_ball_point(P, 10)])
    ex = n < np.quantile(n, .55); h = np.array([KD[R[i][2]] for i in ca]); P0 = P[ex]; h = h[ex]; best = (-9,)
    k = np.arange(1500) + .5; ph = np.arccos(1 - k / 1500); th = np.pi * (1 + 5 ** .5) * k
    D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
    if pair:  # copies of one chain give the symmetry axis exactly
        i, j = names.index(pair[0]), names.index(pair[1]); K = {}
        for a in ca: K.setdefault(R[a][1], {})[R[a][0]] = X[a]
        A = np.array([[v[i], v[j]] for v in K.values() if i in v and j in v]); U = A[:, 0] - A[:, 0].mean(0); V = A[:, 1] - A[:, 1].mean(0)
        u, _, w = np.linalg.svd(U.T @ V); e = np.diag([1, 1, np.sign(np.linalg.det(w.T @ u.T))]); rot = w.T @ e @ u.T
        val, vec = np.linalg.eig(rot); D = np.real(vec[:, [np.argmin(abs(val - 1))]]).T
    for d in D:
        z = P0 @ d
        for c in np.arange(z.min() + 10, z.max() - 10, 1 if pair else 3):
            m = abs(z - c) < 15; k = m.sum()
            if k < 40: continue
            q = (h[m].mean() - h[~m].mean()) * np.sqrt(k)
            if q > best[0]: best = (q, d, c)
    q, d, c = best; z = X @ d - c
    if rule[1]: up = z[C == names.index(rule[1])].mean() > 0; flip = up != (rule[0] == 'out')
    else: flip = abs(z.min()) > z.max()      # the large outer part of these receptors points out of the cell
    if flip: d = -d; c = -c
    a = np.cross(d, [1, 0, 0] if abs(d[0]) < .8 else [0, 1, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
    Q = np.stack([a, d, b]); inside = abs(X @ d - c) < 15; mid = X[inside].mean(0); o = mid + d * (c - mid @ d)
    return Q, o, q

def surface(X, C, h, s, iso):
    lo = X.min(0) - 8; n = np.ceil((X.max(0) + 8 - lo) / h).astype(int) + 1; k = C.max() + 1; F = np.zeros((k, *n), np.float32)
    i = np.round((X - lo) / h).astype(int); np.add.at(F, (C, *i.T), 1)
    for j in range(k): F[j] = gaussian_filter(F[j], s / h)
    D = F.sum(0); v, t, nn, _ = marching_cubes(D, D.max() * iso if iso < 1 else iso, spacing=(h,) * 3, gradient_direction='descent')
    i = np.clip(np.round(v / h).astype(int), 0, n - 1); c = F[:, i[:, 0], i[:, 1], i[:, 2]].argmax(0)
    return v + lo, t, nn, c

pack = lambda a, k: base64.b64encode(zlib.compress(np.asarray(a, k).tobytes(), 9)[2:-4]).decode()
def keep_large(v, t, n, c):
    import scipy.sparse as sp; from scipy.sparse.csgraph import connected_components
    g = sp.coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), shape=(len(v),) * 2); _, l = connected_components(g, False)
    b = np.bincount(l); ok = b[l] > max(60, .01 * b.max()); m = np.cumsum(ok) - 1; t = m[t[ok[t].all(1)]]; return v[ok], t, n[ok], c[ok]

def main(src, dst):
    for id, f, ch, rule, pair in M:
        X, C, R, names, ions = load(f'{src}/{f}', ch); Q, o, q = orient(X, C, R, rule, names, pair); X = (X - o) @ Q.T; ions = [[*((np.array(i[:3]) - o) @ Q.T).round(1).tolist(), i[3]] for i in ions]
        if id == 'nav':  # one long chain folds into four similar domains
            C = np.array([4 if names[c] == 'B' else int(np.digitize(r[1], [600, 1100, 1516])) for c, r in zip(C, R)]); names = ['Domain I', 'Domain II', 'Domain III', 'Domain IV', 'Beta-4']
        out = dict(id=id, chains=names, atoms=len(X), height=[round(float(X[:, 1].min()), 1), round(float(X[:, 1].max()), 1)], width=round(float(2 * np.quantile(np.hypot(X[:, 0], X[:, 2]), .995)), 1), ions=[i for i in ions if np.hypot(i[0], i[2]) < 8])
        for lod, h, s, iso in (('hi', 1.9, 1.7, .27), ('lo', 6.4, 5.0, .22)):
            v, t, n, c = keep_large(*surface(X, C, h, s, iso)); assert abs(v).max() * 100 < 32767
            assert len(v) < 65536 or lod == 'hi'; big = '<u4' if len(v) > 65535 else '<u2'
            out[lod] = dict(v=len(v), t=len(t), pos=pack(np.round(v * 100).T, '<i2'), nor=pack(np.round(n * 127).T, 'i1'), idx=pack(t, big), wide=len(v) > 65535, ch=pack(c, 'u1'))
        s = json.dumps(dict(out, lo=None), separators=(',', ':')); open(f'{dst}/channel-{id}.json', 'w').write(s); lo = {**{k: out[k] for k in ('id', 'height', 'width')}, **out['lo']}; open(f'{dst}/channel-{id}-lo.json', 'w').write(json.dumps(lo, separators=(',', ':')))
        print(id, names, 'atoms', len(X), 'height', out['height'], 'width', out['width'], 'score', round(q, 1), 'ions', len(out['ions']), out['hi']['v'], out['hi']['t'], out['lo']['v'], out['lo']['t'], 'KB', len(s) // 1024, len(json.dumps(lo)) // 1024)
main(sys.argv[1], sys.argv[2])
