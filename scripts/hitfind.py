"""hitfind.py <added.wav> t0-t1 ... : best library file (first 8 s) for each window of the added layer."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, glob, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF; SR = 16000
def load(p, ss=0, t=None):
    cmd = [FF, "-v", "error", "-ss", str(ss), "-i", p] + (["-t", str(t)] if t else []) + ["-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).astype(np.float64)
A = load(sys.argv[1])
LIB = {}
for f in glob.glob(str(_S.LIBRARY / "*")):
    if f.lower().endswith((".png", ".jpg", ".json")): continue
    LIB[f.replace("\\", "/").split("/")[-1]] = load(f, 0, 8)
for spec in sys.argv[2:]:
    a, z = map(float, spec.split("-")); g = A[int(a * SR):int(z * SR)]; n = len(g); best = []
    for name, x in LIB.items():
        if len(x) < n: continue
        N = 1 << int(np.ceil(np.log2(len(x) + n)))
        c = np.fft.irfft(np.fft.rfft(x, N) * np.conj(np.fft.rfft(g, N)), N)[:len(x) - n + 1]
        cs = np.concatenate([[0], np.cumsum(x ** 2)])
        e = np.sqrt(np.maximum(cs[n:] - cs[:-n], 0)) * np.linalg.norm(g) + 1e-9
        we = np.maximum(cs[n:] - cs[:-n], 0); r = c / e; r[we < 0.02 * we.max()] = 0; k = int(r.argmax()); best.append((float(r[k]), k / SR, name))
    best.sort(reverse=True)
    print(spec, " | ".join(f"{b[0]:.2f} src {b[1]:.3f} {b[2][:38]}" for b in best[:3]))
