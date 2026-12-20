"""abound.py <ref> <raw> <cuts file> : audio-refine every boundary: slide 0.25 s windows across b+-0.5 and pick the
boundary where the window's match switches from cut A's offset to cut B's."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, ast, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF; SR = 16000; H = 160
def load(p, ss, t):
    b = subprocess.run([FF, "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", p, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32)
def spec(x):
    fr = np.lib.stride_tricks.sliding_window_view(x, 512)[::H] * np.hanning(512)
    return np.log1p(np.abs(np.fft.rfft(fr, axis=1))[:, 4:200])
def ncc(a, b):
    a = a - a.mean(); b = b - b.mean(); return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
ref, raw, cf = sys.argv[1:4]
CUTS = ast.literal_eval(open(cf).read().split("=", 1)[1].strip())
W = 0.6; win = 0.25; fps = SR / H
for (_, b, oa), (_, _, ob) in zip(CUTS, CUTS[1:]):
    t0 = b - W; Q = spec(load(ref, t0, 2 * W)); A = spec(load(raw, t0 + oa, 2 * W)); B = spec(load(raw, t0 + ob, 2 * W))
    m = min(len(Q), len(A), len(B)); n = int(win * fps)
    ca, cb = [], []
    for k in range(0, m - n, int(fps / 30)):
        ca.append(ncc(Q[k:k + n], A[k:k + n])); cb.append(ncc(Q[k:k + n], B[k:k + n]))
    ca, cb = np.array(ca), np.array(cb); L = len(ca)
    sc = [ca[:k].sum() + cb[k:].sum() for k in range(L + 1)]; k = int(np.argmax(sc))
    bstar = t0 + win / 2 + k / 30
    sep = float(np.mean(np.abs(ca - cb)))
    print(f"boundary {b:7.3f} -> {bstar:7.3f} (d {bstar - b:+.3f}, sep {sep:.2f})" + ("  <<" if abs(bstar - b) > 0.06 and sep > 0.1 else ""), flush=True)
