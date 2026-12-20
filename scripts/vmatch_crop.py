"""vm3.py <ref> <ref_crop> <raw> <raw_crop> : per ref frame (30 fps) best raw time; prints only where the offset changes."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF; N = 32
def thumbs(p, crop):
    b = subprocess.run([FF, "-v", "error", "-i", p, "-vf", f"fps=30,crop={crop},scale={N}:{N},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    x = np.frombuffer(b, np.uint8).reshape(-1, N * N).astype(np.float32)
    x -= x.mean(1, keepdims=True); x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-6; return x
R = thumbs(sys.argv[1], sys.argv[2]); W = thumbs(sys.argv[3], sys.argv[4])
S = R @ W.T
prev = None
for i in range(len(R)):
    j = int(S[i].argmax()); off = round(j / 30 - i / 30, 3)
    flag = "" if prev is not None and abs(off - prev) < 0.05 else "  <== offset change"
    print(f"{i/30:6.3f}  raw {j/30:7.3f}  off {off:7.3f}  sim {S[i, j]:.2f}{flag}")
    prev = off
