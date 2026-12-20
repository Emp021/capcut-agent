"""songgain.py added.wav song.mp3 lag win0 win1 ... : per window, RMS(added) / RMS(song at t-lag) and correlation (the song's share)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF
def load(p):
    b = subprocess.run([FF, "-v", "error", "-i", p, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32)
a, s = load(sys.argv[1]), load(sys.argv[2]); lag = float(sys.argv[3]); R = 16000
for w in sys.argv[4:]:
    t0, t1 = map(float, w.split("-"))
    x = a[int(t0 * R):int(t1 * R)]; y = s[int((t0 - lag) * R):int((t0 - lag) * R) + len(x)]
    if len(y) < len(x): print(w, "out of song"); continue
    c = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
    g = float(np.dot(x, y) / (np.dot(y, y) + 1e-9))
    print(f"{w}: corr {c:.2f}  gain(proj) {g:.3f}  rms ratio {np.sqrt(np.mean(x**2))/(np.sqrt(np.mean(y**2))+1e-9):.3f}")
