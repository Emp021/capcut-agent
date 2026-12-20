"""vglobal.py <ref> <raw> <cuts file> t0 t1 : for ref frames t0..t1 (10 fps) print the predicted raw time (from CUTS)
and the best global raw matches (raw decoded once at 10 fps, cached to vglobal_raw.npy)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, ast, os, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF; S = 32; FPS = 10
REFC, RAWC = "720:550:0:700", "1338:1024:595:357"
def frames(p, crop, ss=0, t=10000):
    b = subprocess.run([FF, "-v", "error", "-ss", str(ss), "-t", str(t), "-i", p, "-vf", f"fps={FPS},crop={crop},scale={S}:{S},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    F = np.frombuffer(b, np.uint8).reshape(-1, S * S).astype(np.float32)
    F = F - F.mean(1, keepdims=True); return F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
ref, raw, cf, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
cache = os.path.join(os.path.dirname(cf), "vglobal_raw.npy")
if os.path.exists(cache): R = np.load(cache)
else: R = frames(raw, RAWC); np.save(cache, R)
txt = open(cf).read(); CUTS = ast.literal_eval(txt.split("=", 1)[1].strip())
Q = frames(ref, REFC, t0, t1 - t0 + 0.05)
for k, q in enumerate(Q):
    t = t0 + k / FPS
    pred = next((t + off for rs, re_, off in CUTS if rs <= t < re_), None)
    c = R @ q; top = np.argsort(c)[::-1]
    picks = []
    for i in top:
        if all(abs(i - j) > 5 for j in picks): picks.append(i)
        if len(picks) == 3: break
    pc = c[int(round(pred * FPS))] if pred is not None and int(round(pred * FPS)) < len(c) else float("nan")
    print(f"ref {t:6.2f} pred {pred:7.2f} ({pc:.2f}) | " + "  ".join(f"{i / FPS:7.2f} ({c[i]:.2f})" for i in picks), flush=True)
