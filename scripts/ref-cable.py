"""Reference spike times for the traced neurons, from NEURON with the channel files of Mainen and Sejnowski 1996.
usage: git clone https://github.com/ModelDBRepository/2488 && (cd 2488 && nrnivmodl) && python scripts/ref-cable.py 2488
Writes tests/fixtures/cable.json. The channel files are not copied into this repository."""
import base64, json, pathlib, sys, zlib
import numpy as np, neuron
from neuron import h
root = pathlib.Path(__file__).resolve().parent.parent
neuron.load_mechanisms(sys.argv[1]); h.load_file("stdrun.hoc")

def unz(s):
    b = base64.b64decode(s)
    try: return zlib.decompress(b)
    except zlib.error: return zlib.decompress(b, -15)

def run(cid, spines, amp, dt, longest=50):
    j = json.load(open(root / f"public/data/cell-{cid}.json")); N, B = j["points"], j["branches"]
    x = np.frombuffer(unz(j["xyz"]), "<i2").reshape(3, N).T / 10; r = np.frombuffer(unz(j["r"]), "<u2") / 100; q = np.frombuffer(unz(j["heads"]), "<i4").reshape(4, B)
    o = np.r_[0, np.cumsum(q[2])]; R = j["somaRadius"]
    soma = h.Section(name="soma"); soma.L = soma.diam = 2 * R; soma.nseg = 1; dend = {}
    for b in range(B):
        if q[0][b] == 2: continue
        s = h.Section(name=f"d{b}")
        for i in range(o[b], o[b + 1]): s.pt3dadd(*map(float, x[i]), float(2 * r[i]))
        up = q[1][b]; s.connect(soma(0.5) if up < 0 else dend[up](1)); dend[b] = s
    for s in dend.values(): s.nseg = int(s.L / longest) + 1
    if spines:  # the folding factor of the published model, applied to the traced points, so that the taper of each branch stays
        for s in dend.values():
            a = sum(g.area() for g in s); F = (s.L * .83 + a) / a; P = [(s.x3d(i), s.y3d(i), s.z3d(i), s.diam3d(i)) for i in range(s.n3d())]; s.pt3dclear()
            for x_, y_, z_, d_ in P: s.pt3dadd(x_ * F ** (2 / 3), y_ * F ** (2 / 3), z_ * F ** (2 / 3), d_ * F ** (1 / 3))
    d = R / 10; ax = []
    def tube(kind, L, n, f, to):
        s = h.Section(name=f"{kind}{len(ax)}"); s.L = L; s.nseg = n
        for k, g in enumerate(s): g.diam = f((k + .5) / n)
        s.connect(to); ax.append((kind, s)); return s(1)
    e = tube("hill", 10, 5, lambda u: d * (4 - 3 * u), soma(0.5)); e = tube("initial", 15, 5, lambda u: d, e)
    for _ in range(5): e = tube("myelin", 100, 5, lambda u: d, e); e = tube("node", 1, 1, lambda u: d * .75, e)
    for kind, s in [("soma", soma), *[("dendrite", s) for s in dend.values()], *ax]:
        s.Ra = 150; s.cm = .04 if kind == "myelin" else .75; s.insert("pas"); s.g_pas = .02 if kind == "node" else 1 / 30000; s.e_pas = -70
        s.insert("na"); s.gbar_na = 20 if kind in ("soma", "dendrite", "myelin") else 30000; s.ena = 60
        if kind in ("soma", "hill", "initial"): s.insert("kv"); s.gbar_kv = 200 if kind == "soma" else 2000
        if kind in ("soma", "dendrite"):
            for m in ("km", "kca", "ca", "cad"): s.insert(m)
            s.gbar_km, s.gbar_kca, s.gbar_ca = .1, 3, .3; s.eca = 140; h.ion_style("ca_ion", 0, 1, 0, 0, 0, sec=s)
        if h.ismembrane("k_ion", sec=s): s.ek = -90
    h.vshift_na = -5; h.vshift_ca = 0
    for m in ("na", "kv", "km", "ca"): setattr(h, f"usetable_{m}", 0)
    area = sum(g.area() for _, s in [("", soma), *dend.items(), *ax] for g in s)
    st = h.IClamp(soma(.5)); st.delay, st.dur, st.amp = 50, 400, amp
    nc = h.NetCon(soma(.5)._ref_v, None, sec=soma); nc.threshold = 0; sp = h.Vector(); nc.record(sp); v = h.Vector().record(soma(.5)._ref_v); tv = h.Vector().record(h._ref_t)
    far = max(dend.values(), key=lambda s: h.distance(soma(.5), s(1))); vf = h.Vector().record(far((far.nseg - .5) / far.nseg)._ref_v)
    h.celsius = 37; h.dt = dt; h.steps_per_ms = 1 / dt; h.finitialize(-70); h.continuerun(500)
    t, a = np.array(tv), np.array(v); k = [i for i in range(1, len(a)) if a[i - 1] < 0 <= a[i]]; times = [float(t[i] - dt * a[i] / (a[i] - a[i - 1])) for i in k]
    out = dict(cell=cid, spines=spines, I=amp, area=area, compartments=int(sum(s.nseg for s in h.allsec())), rest=float(np.interp(50, t, a)), spikes=[round(x, 4) for x in times], far=[round(float(np.interp(z, t, np.array(vf))), 3) for z in (49, 60, 100, 200, 400)], last=int(str(far).strip("d")))
    del nc, st
    for s in list(h.allsec()): h.delete_section(sec=s)
    return out

if __name__ == "__main__":
    cases = [("rat-ca1", 1, .1), ("rat-ca1", 1, .3), ("human-pyramidal", 1, .1), ("human-pyramidal", 1, .3), ("human-martinotti", 0, .05), ("human-martinotti", 0, .2), ("human-basket", 0, .05), ("human-basket", 0, .2)]
    out = [run(c, s, a, .025) for c, s, a in cases]
    for c in out: print(c["cell"], c["I"], c["compartments"], round(c["area"], 1), round(c["rest"], 4), len(c["spikes"]), c["spikes"][:6])
    fine = [run(c, s, a, .025 / 8) for c, s, a in cases]
    for c, f in zip(out, fine): c["fine"] = f["spikes"]; print(c["cell"], c["I"], "with steps eight times smaller:", len(f["spikes"]), f["spikes"][:6])
    json.dump(dict(made_with=f"NEURON {neuron.__version__}, ModelDB 2488", cases=out), open(root / "tests/fixtures/cable.json", "w"), indent=0)
