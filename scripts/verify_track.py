"""verify.py <added.wav> <song> <ref_time_of_song_pos0> <t0> <t1> : per-second match of the added layer vs the song."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF; SR = 8000
def load(p):
    b = subprocess.run([FF, "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32)
A, S = load(sys.argv[1]), load(sys.argv[2]); z = float(sys.argv[3]); t0, t1 = float(sys.argv[4]), float(sys.argv[5])
t = t0
while t < t1:
    a = A[int(t * SR):int((t + 1) * SR)]; best = (0, 0)
    for lag in range(-400, 401, 8):   # +-50 ms
        p = int((t - z) * SR) + lag
        if p < 0 or p + len(a) > len(S): continue
        s = S[p:p + len(a)]
        c = float(np.dot(a, s) / (np.linalg.norm(a) * np.linalg.norm(s) + 1e-9))
        if c > best[0]: best = (c, lag / SR)
    print(f"{t:5.1f}  match {best[0]:.2f}  lag {best[1]*1000:+.0f} ms")
    t += 1
