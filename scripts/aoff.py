"""aoff.py <ref> <raw> win(t0-t1) off1 off2 ... : spectral-envelope correlation of ref audio window vs raw at each offset."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF; R = 16000
def load(p, ss, t):
    b = subprocess.run([FF, "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", p, "-vn", "-ac", "1", "-ar", str(R), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32)
def spec(x):
    n, h = 512, 160; fr = np.lib.stride_tricks.sliding_window_view(x, n)[::h] * np.hanning(n)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1))[:, 4:200]); S -= S.mean(); return S / (np.linalg.norm(S) + 1e-9)
ref, raw = sys.argv[1:3]
for w in sys.argv[3].split(","):
    t0, t1 = map(float, w.split("-")); a = spec(load(ref, t0, t1 - t0))
    out = []
    for o in sys.argv[4:]:
        b = spec(load(raw, t0 + float(o), t1 - t0)); m = min(len(a), len(b)); out.append(f"off {o}: {float((a[:m] * b[:m]).sum()):.2f}")
    print(w, " | ".join(out))
