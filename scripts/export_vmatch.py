"""vm2.py <export> <raw> <outdir> : for every export frame (30 fps) give the best-matching raw time (gameplay crop)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, os, numpy as np
FF = _S.FF; N = 24
exp, raw, out = sys.argv[1:4]
def thumbs(p, crop):
    b = subprocess.run([FF, "-v", "error", "-i", p, "-vf", f"fps=30,crop={crop},scale={N}:{N},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    x = np.frombuffer(b, np.uint8).reshape(-1, N * N).astype(np.float32)
    x -= x.mean(1, keepdims=True); x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-6; return x
wp = os.path.join(out, "W.npy")
W = np.load(wp) if os.path.exists(wp) else thumbs(raw, "1190:1299:685:141"); np.save(wp, W)
E = thumbs(exp, "1440:1570:0:986"); np.save(os.path.join(out, "E.npy"), E)
S = E @ W.T
for i in range(len(E)):
    j = int(S[i].argmax()); print(f"{i/30:6.3f}  raw {j/30:7.3f}  off {j/30 - i/30:7.3f}  sim {S[i, j]:.2f}")
