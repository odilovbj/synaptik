"""Reference values for the EEG filters, from SciPy. usage: python scripts/ref-eeg.py  ->  tests/fixtures/eeg.json"""
import json, pathlib
import numpy as np
from scipy import signal
root = pathlib.Path(__file__).resolve().parent.parent
fs = 250; rs = np.random.default_rng(7); x = rs.standard_normal(2000) * 20 + 30 * np.sin(2 * np.pi * 50 * np.arange(2000) / fs) + np.linspace(0, 40, 2000)
out = {"fs": fs, "x": [round(float(v), 10) for v in x], "cases": []}
for kind, fc, order in [("high", 0.1, 4), ("high", 1.0, 4), ("low", 30.0, 4), ("low", 40.0, 2), ("high", 0.5, 2)]:
    sos = signal.butter(order, fc, btype=kind, fs=fs, output="sos")
    out["cases"].append(dict(kind=kind, fc=fc, order=order, sos=[[round(float(v), 12) for v in r] for r in sos],
                             causal=[round(float(v), 9) for v in signal.sosfilt(sos, x)], zero=[round(float(v), 9) for v in signal.sosfiltfilt(sos, x)]))
b, a = signal.iirnotch(50, 30, fs); sos = signal.tf2sos(b, a)
out["notch"] = dict(f0=50, Q=30, sos=[[round(float(v), 12) for v in r] for r in sos], causal=[round(float(v), 9) for v in signal.sosfilt(sos, x)], zero=[round(float(v), 9) for v in signal.sosfiltfilt(sos, x)])
json.dump(out, open(root / "tests/fixtures/eeg.json", "w"))
print("cases", len(out["cases"]), "samples", len(x), "scipy", signal.__name__)
