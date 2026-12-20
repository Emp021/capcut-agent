"""gain.py <added.wav> <song> <src_at_ref0> <t0> <t1> : least-squares gain of the song in the added layer, per second."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF; SR = 16000
def load(p):
    b = subprocess.run([FF, "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32)
A, S = load(sys.argv[1]), load(sys.argv[2]); src = float(sys.argv[3])
for t in np.arange(float(sys.argv[4]), float(sys.argv[5]), 1.0):
    a = A[int(t * SR):int((t + 1) * SR)]; s = S[int((t + src) * SR):int((t + src) * SR) + len(a)]
    g = float(a @ s / (s @ s + 1e-9)); c = float(a @ s / (np.linalg.norm(a) * np.linalg.norm(s) + 1e-9))
    print(f"{t:5.1f}  gain {g:.3f}  corr {c:.2f}")
