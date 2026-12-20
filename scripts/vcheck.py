"""vcheck.py <ref> <raw> <cuts.py-literal-file> : picture check of every cut.
For each cut, gameplay frames of the reference (10 fps) are compared with the raw at the predicted time and over a
+-2 s search; prints the predicted-offset correlation (median / min) and the best shift. Flags cuts that look wrong."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, ast, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF; S = 32; FPS = 10
def frames(p, ss, t, crop, scale_first=None):
    vf = f"fps={FPS},crop={crop},scale={S}:{S},format=gray"
    b = subprocess.run([FF, "-v", "error", "-ss", f"{max(ss,0):.3f}", "-t", f"{t:.3f}", "-i", p, "-vf", vf, "-f", "rawvideo", "-"], capture_output=True).stdout
    F = np.frombuffer(b, np.uint8).reshape(-1, S * S).astype(np.float64)
    F = F - F.mean(1, keepdims=True); return F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
ref, raw, cf = sys.argv[1:4]
CUTS = ast.literal_eval(open(cf).read().split("=", 1)[1].strip()) if "=" in open(cf).read() else ast.literal_eval(open(cf).read())
REFC, RAWC = "720:550:0:700", "1338:1024:595:357"
Rall = frames(ref, 0, 200, REFC)
SR = 2.0
for rs, re_, off in CUTS:
    i0, i1 = int(np.ceil((rs + 0.05) * FPS)), int(np.floor((re_ - 0.05) * FPS))
    if i1 < i0: i1 = i0
    Q = Rall[i0:i1 + 1]
    a = rs + off - SR
    W = frames(raw, a, (re_ - rs) + 2 * SR + 0.2, RAWC)
    best = None
    for sh in range(-int(SR * FPS), int(SR * FPS) + 1):
        idx = [(i / FPS + off - a) * FPS + sh for i in range(i0, i1 + 1)]
        idx = [int(round(x)) for x in idx]
        if min(idx) < 0 or max(idx) >= len(W): continue
        c = np.array([W[k] @ q for k, q in zip(idx, Q)])
        if sh == 0: pred = c
        if best is None or np.median(c) > best[1]: best = (sh / FPS, float(np.median(c)))
    flag = ""
    if np.median(pred) < 0.6: flag += "  <<LOW"
    if abs(best[0]) >= 0.2 and best[1] - np.median(pred) > 0.1: flag += f"  <<SHIFT {best[0]:+.1f}"
    print(f"{rs:6.2f}-{re_:6.2f} off {off:8.3f}  pred med {np.median(pred):.2f} min {pred.min():.2f}  best shift {best[0]:+.1f} med {best[1]:.2f}{flag}", flush=True)

