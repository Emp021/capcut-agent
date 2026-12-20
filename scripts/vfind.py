"""vfind.py <ref> <raw> <raw_t0> <raw_t1> ref_t ... : best raw time (gray gameplay crop, 15 fps) for each ref frame."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF; S = 40
def frames(p, ss, t, crop, fps):
    b = subprocess.run([FF, "-v", "error", "-ss", str(ss), "-t", str(t), "-i", p, "-vf", f"fps={fps},crop={crop},scale={S}:{S},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    F = np.frombuffer(b, np.uint8).reshape(-1, S * S).astype(np.float64)
    F = F - F.mean(1, keepdims=True); return F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
ref, raw = sys.argv[1:3]; a, z = float(sys.argv[3]), float(sys.argv[4])
R = frames(raw, a, z - a, "1190:1210:685:230", 15)
for t in map(float, sys.argv[5:]):
    q = frames(ref, t, 0.05, "1080:1100:0:820", 30)[0]
    c = R @ q; k = np.argsort(c)[::-1][:3]
    print(f"ref {t:6.2f} -> " + "  ".join(f"raw {a + i / 15:7.2f} (off {a + i / 15 - t:6.2f}) {c[i]:.2f}" for i in k))
