"""satcmp.py <ref> <raw> <cuts file> t0 t1 : gameplay saturation, reference vs raw at the mapped time (10 fps)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, ast, numpy as np
FF = _S.FF
def sat(p, ss, t, crop):
    b = subprocess.run([FF, "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", p, "-vf", f"fps=10,crop={crop},scale=32:32,format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    F = np.frombuffer(b, np.uint8).reshape(-1, 32, 32, 3).astype(np.float32); return (F.max(3) - F.min(3)).mean((1, 2))
ref, raw, cf, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
CUTS = ast.literal_eval(open(cf).read().split("=", 1)[1].strip())
R = sat(ref, t0, t1 - t0, "720:550:0:700")
out = []
for rs, re_, off in CUTS:
    a, z = max(rs, t0), min(re_, t1)
    if z <= a: continue
    S = sat(raw, a + off, z - a, "1338:1024:595:357")
    for i, v in enumerate(S):
        t = a + i / 10; k = int(round((t - t0) * 10))
        if k < len(R): out.append((t, R[k], v))
for i in range(0, len(out), 3):
    t, r, v = out[i]; print(f"{t:6.2f} ref {r:5.1f} raw {v:5.1f} ratio {r / (v + 1e-6):4.2f}", end="   " if (i // 3) % 4 != 3 else "\n")
