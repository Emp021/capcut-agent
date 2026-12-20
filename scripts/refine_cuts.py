"""Turn cutmap.py's overlapping windows into exact slices: (ref_start, ref_end, offset) with frame-accurate cut points.

usage: refine_cuts.py <reference> <raw> <cutmap.json> [--fps 30]
For each pair of neighbouring segments the real cut lies in their overlap (+-0.3 s). For every candidate frame b
it scores "ref matches raw@off_a before b and raw@off_b after b" with 10 ms frame similarity and picks the best b.
Prints a python CUTS list ready to paste into build_<name>.py.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import argparse, json, shutil, subprocess, numpy as np

FF = _S.FF
SR = 8000; FR = 80   # 10 ms frames


def load(p):
    return np.frombuffer(subprocess.run([FF, "-v", "error", "-i", p, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                        capture_output=True).stdout, dtype=np.float32).astype(np.float64)


def sim(ref, raw, t0, t1, off):
    """per-10ms normalized similarity of ref[t0:t1] vs raw[t0+off:...]"""
    out = []
    for t in np.arange(t0, t1, FR / SR):
        a = int(t * SR); b = int((t + off) * SR)
        x = ref[a:a + FR]; y = raw[b:b + FR] if b >= 0 else np.zeros(FR)
        if len(x) < FR or len(y) < FR: out.append(0); continue
        out.append(float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9)))
    return np.array(out)


ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("raw"); ap.add_argument("cm"); ap.add_argument("--fps", type=float, default=30)
a = ap.parse_args()
ref, raw = load(a.ref), load(a.raw); segs = json.load(open(a.cm, encoding="utf-8"))
dur = len(ref) / SR
bounds = [0.0]
for s, n in zip(segs, segs[1:]):
    lo, hi = min(n["ref_s"], s["ref_e"]) - 0.3, max(n["ref_s"], s["ref_e"]) + 0.3
    sa, sb = sim(ref, raw, lo, hi, s["off"]), sim(ref, raw, lo, hi, n["off"])
    k = len(sa); score = [sa[:i].sum() + sb[i:].sum() for i in range(k + 1)]
    b = lo + int(np.argmax(score)) * FR / SR
    bounds.append(round(round(b * a.fps) / a.fps, 4))
bounds.append(round(int(dur * a.fps) / a.fps, 4))
print("CUTS = [")
for (b0, b1), s in zip(zip(bounds, bounds[1:]), segs):
    print(f"    ({b0:.4f}, {b1:.4f}, {s['off']:.4f}),   # score {s['score']}")
print("]")
