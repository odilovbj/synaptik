"""Heavier simulations that run in Brian 2, in their own process: a map of firing rates, and a large spiking network."""
import importlib.metadata, json, subprocess, sys

SWEEP = r'''
import sys, json
import numpy as np
from brian2 import *
from builtins import max, min  # brian2 brings NumPy's own, which read two numbers as a list and an axis
prefs.codegen.target = "numpy"; p = json.load(sys.stdin); defaultclock.dt = 0.02*ms
xs = np.linspace(p["x"]["from"], p["x"]["to"], p["x"]["n"]); ys = np.linspace(p["y"]["from"], p["y"]["to"], p["y"]["n"])
X, Y = np.meshgrid(xs, ys); base = p["base"]; val = {k: np.full(X.size, float(v)) for k, v in base.items()}
val[p["x"]["name"]] = X.ravel(); val[p["y"]["name"]] = Y.ravel()
g = NeuronGroup(X.size, """dv/dt = (Iamp - gNa*m**3*h*(v-ENa) - gK*n**4*(v-EK) - gL*(v-EL))/C/ms : 1
dm/dt = (exprel(-(v+40)/10.0)**-1*(1-m) - 4*exp(-(v+65)/18.0)*m)/ms : 1
dh/dt = (0.07*exp(-(v+65)/20.0)*(1-h) - h/(1+exp(-(v+35)/10.0)))/ms : 1
dn/dt = (0.1*exprel(-(v+55)/10.0)**-1*(1-n) - 0.125*exp(-(v+65)/80.0)*n)/ms : 1
gNa : 1
gK : 1
gL : 1
ENa : 1
EK : 1
EL : 1
C : 1
Iamp : 1""", threshold="v>=0", refractory="v>=0", method="rk4")
g.v = -65; g.m = 0.0529; g.h = 0.5961; g.n = 0.3177
for k in ("gNa","gK","gL","ENa","EK","EL","C"): setattr(g, k, val[k])
g.Iamp = val["I"]; s = SpikeMonitor(g); run(p["ms"]*ms)
late = s.t/ms > p["ms"]*0.4; n = np.bincount(np.asarray(s.i)[late], minlength=X.size); rate = n/(p["ms"]*0.6/1000)
print(json.dumps({"xs": xs.round(4).tolist(), "ys": ys.round(4).tolist(), "rate": rate.round(2).reshape(X.shape).tolist()}))
'''
# The current-based network of Vogels and Abbott (2005), in the form of benchmark 2 in Brette and colleagues (2007).
NETWORK = r'''
import sys, json
import numpy as np
from brian2 import *
from builtins import max, min  # brian2 brings NumPy's own, which read two numbers as a list and an axis
prefs.codegen.target = "numpy"; p = json.load(sys.stdin); seed(p["seed"]); defaultclock.dt = 0.1*ms
N = p["N"]; NE = int(N*0.8); we = p["we"]; wi = p["wi"]*-1
g = NeuronGroup(N, """dv/dt = (ge+gi-(v+49.0))/(20*ms) : 1 (unless refractory)
dge/dt = -ge/(5*ms) : 1
dgi/dt = -gi/(10*ms) : 1""", threshold="v>-50", reset="v=-60", refractory=5*ms, method="exact")
g.v = "-60 + rand()*10"; g.ge = 0; g.gi = 0
E, I = g[:NE], g[NE:]; ce = Synapses(E, g, on_pre="ge+=we", namespace={"we": we}); ci = Synapses(I, g, on_pre="gi+=wi", namespace={"wi": wi})
pr = min(1.0, p["inputs"]/N); ce.connect(p=pr); ci.connect(p=pr); s = SpikeMonitor(g); r = PopulationRateMonitor(E); run(p["ms"]*ms)
t = np.asarray(s.t/ms); i = np.asarray(s.i); late = t > p["ms"]*0.2; T = p["ms"]*0.8/1000
b = np.arange(0, p["ms"]+1, 2.0); h = np.histogram(t[i < NE], b)[0]/NE/0.002; keep = (i < 160) | ((i >= NE) & (i < NE+40)); tk, ik = t[keep], i[keep]; ik = np.where(ik >= NE, ik-NE+160, ik)
cv = []
for k in range(0, NE, max(1, NE//300)):
    q = np.diff(np.sort(t[(i == k) & late]))
    if len(q) > 4: cv.append(float(np.std(q)/np.mean(q)))
hh = h[int(len(h)*0.2):]; sp = np.abs(np.fft.rfft(hh-hh.mean()))**2; f = np.fft.rfftfreq(len(hh), 0.002); ok = (f >= 4) & (f <= 150)
print(json.dumps({"rateE": float((late & (i < NE)).sum()/NE/T), "rateI": float((late & (i >= NE)).sum()/(N-NE)/T), "cv": float(np.mean(cv)) if cv else None, "t": tk[:20000].round(1).tolist(), "i": ik[:20000].tolist(), "x": (b[:-1]+1).tolist(), "rate": h.round(2).tolist(), "peak_hz": float(f[ok][np.argmax(sp[ok])]) if hh.sum() else None, "synapses": int(len(ce)+len(ci))}))
'''
RANGES = {"gNa": (0, 300), "gK": (0, 200), "gL": (0, 5), "I": (-20, 100), "ENa": (0, 100), "EK": (-120, 0), "EL": (-100, 0), "C": (.2, 5)}


def check(what: str, s: dict) -> dict:
    """Raises ValueError with a sentence for the person when settings are outside what can be run."""
    if what == "sweep":
        b = {k: float(s["base"][k]) for k in RANGES}
        for k, v in b.items():
            if not RANGES[k][0] <= v <= RANGES[k][1]:
                raise ValueError(f"{k} is outside the range that can be run.")
        ax = {}
        for a in ("x", "y"):
            q = s[a]
            if q["name"] not in RANGES or not RANGES[q["name"]][0] <= float(q["from"]) < float(q["to"]) <= RANGES[q["name"]][1] or not 3 <= int(q["n"]) <= 40:
                raise ValueError("Choose a range inside the limits, with 3 to 40 steps.")
            ax[a] = {"name": q["name"], "from": float(q["from"]), "to": float(q["to"]), "n": int(q["n"])}
        if ax["x"]["name"] == ax["y"]["name"]:
            raise ValueError("Choose two different settings to change.")
        return {"base": b, **ax, "ms": 500}
    if what == "network":
        o = {"N": int(s["N"]), "we": float(s["we"]), "wi": float(s["wi"]), "inputs": int(s["inputs"]), "ms": int(s["ms"]), "seed": int(s.get("seed", 1))}
        if not (200 <= o["N"] <= 8000 and 0 <= o["we"] <= 5 and 0 <= o["wi"] <= 40 and 10 <= o["inputs"] <= 400 and 200 <= o["ms"] <= 3000 and 0 <= o["seed"] <= 10 ** 6):
            raise ValueError("These settings are outside the range that can be run.")
        return o
    raise ValueError("This kind of simulation is not known.")


def run(what: str, settings: dict) -> dict:
    p = check(what, settings)
    r = subprocess.run([sys.executable, "-c", {"sweep": SWEEP, "network": NETWORK}[what]], input=json.dumps(p), capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError("Brian 2 stopped: " + r.stderr.strip().splitlines()[-1][:300])
    out = json.loads(r.stdout.strip().splitlines()[-1])
    out["solver"] = f"Brian {importlib.metadata.version('brian2')}, " + ("Runge-Kutta 4, 0.02 ms" if what == "sweep" else "exact integration, 0.1 ms")
    out["summary"] = f"Firing rates for {p['x']['n'] * p['y']['n']} neurons" if what == "sweep" else f"{p['N']} neurons: excitatory cells {out['rateE']:.1f} and inhibitory cells {out['rateI']:.1f} spikes per second"
    return out
