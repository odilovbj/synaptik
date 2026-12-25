"""The same Hodgkin-Huxley neuron and protocol as the browser, solved by Brian 2 in a separate process."""
import json, subprocess, sys
CODE = r'''
import sys, json
from brian2 import *
prefs.codegen.target = "numpy"; p = json.load(sys.stdin); defaultclock.dt = 0.01*ms
g = NeuronGroup(1, """dv/dt = (I - gNa*m**3*h*(v-ENa) - gK*n**4*(v-EK) - gL*(v-EL))/C/ms : 1
dm/dt = (exprel(-(v+40)/10.0)**-1*(1-m) - 4*exp(-(v+65)/18.0)*m)/ms : 1
dh/dt = (0.07*exp(-(v+65)/20.0)*(1-h) - h/(1+exp(-(v+35)/10.0)))/ms : 1
dn/dt = (0.1*exprel(-(v+55)/10.0)**-1*(1-n) - 0.125*exp(-(v+65)/80.0)*n)/ms : 1
I = Iamp*int(t>=320*ms)*int(t<470*ms) : 1""", threshold="v>=0", refractory="v>=0", method="rk4", namespace={k: p[k] for k in ("gNa","gK","gL","ENa","EK","EL","C")} | {"Iamp": p["I"]})
g.v = -65; g.m = 0.0529; g.h = 0.5961; g.n = 0.3177; s = SpikeMonitor(g); run(500*ms); print(json.dumps([float(x/ms) - 300 for x in s.t if x > 300*ms]))
'''
def run(p: dict) -> dict:
    r = subprocess.run([sys.executable, "-c", CODE], input=json.dumps(p), capture_output=True, text=True, timeout=90)
    if r.returncode: raise RuntimeError("Brian 2 failed: " + r.stderr[-400:])
    import importlib.metadata
    return {"spikes": json.loads(r.stdout.strip().splitlines()[-1]), "solver": f"Brian {importlib.metadata.version('brian2')}, Runge-Kutta 4, 0.01 ms"}
