"""reg.py <ref> <ref_t> <raw> <raw_t> <x0> <y0> <x1> <y1> <rmin> <rmax> [step]
Find how the raw frame is scaled/placed inside the reference (720x1280) for the given ref patch box.
Prints best r (ref px per raw px), translation, and the CapCut (scale, x, y) for a 1080x1920 canvas.
Only for a NEW stream layout (webcam somewhere else); the usual layouts are measured by findcuts.py. One run at a time: it is heavy."""
import subprocess, sys, numpy as np
from ddcore import FF
def frame(p, t, w, h):
    b = subprocess.run([FF, "-v", "error", "-ss", str(t), "-i", p, "-frames:v", "1", "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(h, w).astype(np.float32)
ref, rt, raw, wt = sys.argv[1], float(sys.argv[2]), sys.argv[3], float(sys.argv[4])
x0, y0, x1, y1 = map(int, sys.argv[5:9]); rmin, rmax = float(sys.argv[9]), float(sys.argv[10])
step = float(sys.argv[11]) if len(sys.argv) > 11 else 0.01
D = 2  # work at half the ref resolution
R = frame(ref, rt, 720 // D, 1280 // D)
P = R[y0 // D:y1 // D, x0 // D:x1 // D]; P = P - P.mean(); P /= np.linalg.norm(P) + 1e-6
ph, pw = P.shape
best = (-1, 0, 0, 0)
for r in np.arange(rmin, rmax + 1e-9, step):
    W, H = int(round(2560 * r / D)), int(round(1440 * r / D))
    if W < pw or H < ph: continue
    I = frame(raw, wt, W, H)
    F = np.fft.rfft2(I); K = np.fft.rfft2(P[::-1, ::-1], s=I.shape)
    num = np.fft.irfft2(F * K, s=I.shape)[ph - 1:, pw - 1:]
    ones = np.fft.rfft2(np.ones_like(P), s=I.shape)
    s1 = np.fft.irfft2(np.fft.rfft2(I) * ones, s=I.shape)[ph - 1:, pw - 1:]
    s2 = np.fft.irfft2(np.fft.rfft2(I * I) * ones, s=I.shape)[ph - 1:, pw - 1:]
    var = np.maximum(s2 - s1 * s1 / P.size, 1e-3)
    ncc = num / np.sqrt(var)
    j = np.unravel_index(np.argmax(ncc), ncc.shape)
    if ncc[j] > best[0]: best = (float(ncc[j]), r, j[1], j[0])
c, r, mx, my = best
# patch top-left (ref px) = x0; it sits at raw-scaled pixel (mx*D, my*D) -> raw px = mx*D/r
tx = x0 - mx * D; ty = y0 - my * D          # ref px of raw origin (0,0)
k = 1.5 * r                                   # canvas px per raw px
s = k * 2560 / 1080
cx0 = 1.5 * (r * 1280 + tx); cy0 = 1.5 * (r * 720 + ty)
print(f"ncc {c:.3f}  r {r:.3f}  raw-origin in ref ({tx:.1f},{ty:.1f})  ->  CapCut scale {s:.4f}  x {(cx0 - 540) / 540:.4f}  y {(960 - cy0) / 960:.4f}")
