import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF
raw = sys.argv[1]
def grab(t, crop, vf):
    b = subprocess.run([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", raw, "-frames:v", "1", "-vf", f"crop={crop},{vf}scale=64:64", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(64, 64, 3).astype(float)
T = 20.0 + 63.6014
targets = {"face": ("606:340:0:0", (77.9, 65.3, 57.5)), "game": ("1190:1000:685:330", (28.6, 19.2, 20.9))}
for vf in sys.argv[2:]:
    out = []
    for k, (crop, tg) in targets.items():
        x = grab(T, crop, vf + "," if vf else "")
        m = x.reshape(-1, 3).mean(0); err = np.abs(m - tg).mean()
        out.append(f"{k} {m[0]:5.1f} {m[1]:5.1f} {m[2]:5.1f} (tgt {tg}) err {err:4.1f}")
    print(vf or "none", " | ".join(out))
