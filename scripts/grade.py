"""grade.py <ref> <raw> <cuts.txt> t... : compare ref face/game crops with the raw's (via CUTS offset): per-channel mean, saturation."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, re, numpy as np
FF = _S.FF
ref, raw, cutsf = sys.argv[1:4]
CUTS = [tuple(map(float, m)) for m in re.findall(r"\(([\d.]+),\s*([\d.]+),\s*([\d.]+)\)", open(cutsf, encoding="utf-8-sig").read())]
def grab(p, t, crop):
    b = subprocess.run([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", p, "-frames:v", "1", "-vf", f"crop={crop},scale=64:64", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(64, 64, 3).astype(float)
def st(x): return f"rgb {x[...,0].mean():5.1f} {x[...,1].mean():5.1f} {x[...,2].mean():5.1f} sat {(x.max(-1)-x.min(-1)).mean():5.1f}"
for t in map(float, sys.argv[4:]):
    off = next((o for a, z, o in CUTS if a <= t < z), CUTS[-1][2])
    rf, rg = grab(ref, t, "720:466:0:0"), grab(ref, t, "720:666:0:600")
    wf, wg = grab(raw, t + off, "606:340:0:0"), grab(raw, t + off, "1190:1000:685:330")
    print(f"{t:6.2f} FACE ref {st(rf)} | raw {st(wf)}   GAME ref {st(rg)} | raw {st(wg)}")

