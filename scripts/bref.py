"""bref.py <ref> <raw> <cuts file> : picture-refine every cut boundary at 30 fps (+-0.4 s).
For boundary b between cuts A|B: score(b*) = sum corrA(t<b*) + sum corrB(t>=b*); prints the best b* and the margin."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, ast, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF; S = 32; FPS = 30
REFC, RAWC = "720:550:0:700", "1338:1024:595:357"
def frames(p, ss, t, crop):
    b = subprocess.run([FF, "-v", "error", "-ss", f"{ss:.4f}", "-t", f"{t:.4f}", "-i", p, "-vf", f"fps={FPS},crop={crop},scale={S}:{S},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    F = np.frombuffer(b, np.uint8).reshape(-1, S * S).astype(np.float64)
    F = F - F.mean(1, keepdims=True); return F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
ref, raw, cf = sys.argv[1:4]
CUTS = ast.literal_eval(open(cf).read().split("=", 1)[1].strip())
W = 0.4; n = int(round(2 * W * FPS))
for (a0, b, oa), (_, b1, ob) in zip(CUTS, CUTS[1:]):
    t0 = b - W
    Q = frames(ref, t0, 2 * W, REFC)[:n]
    A = frames(raw, t0 + oa, 2 * W, RAWC)[:n]; B = frames(raw, t0 + ob, 2 * W, RAWC)[:n]
    m = min(len(Q), len(A), len(B)); Q, A, B = Q[:m], A[:m], B[:m]
    ca = (A * Q).sum(1); cb = (B * Q).sum(1)
    sc = [ca[:k].sum() + cb[k:].sum() for k in range(m + 1)]
    k = int(np.argmax(sc)); bstar = t0 + k / FPS
    sep = float(np.mean(np.abs(ca - cb)))
    flag = "  <<MOVE" if abs(bstar - b) >= 1.5 / FPS and sep > 0.08 else ""
    print(f"boundary {b:7.3f} -> {bstar:7.3f}  (d {bstar - b:+.3f}, A/B separation {sep:.2f}){flag}", flush=True)
