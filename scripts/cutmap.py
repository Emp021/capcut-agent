"""Exact cut map: where every slice of the reference edit comes from in the raw clip.

usage: cutmap.py <reference> <raw> [--win 0.5] [--hop 0.25] [--min 0.6] [--json out.json]
Slides --win windows across the reference, finds each one's best match in the raw audio (normalized FFT
cross-correlation, whole raw), and merges windows that share the same (raw - ref) offset into segments:
  ref_start-ref_end -> raw_start-raw_end  (offset, mean score)
Windows scoring below --min (music/SFX on top, silence) are reported as gaps; decide them from the video.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import argparse, json, shutil, subprocess, numpy as np

FF = _S.FF
SR = 8000


def load(p):
    return np.frombuffer(subprocess.run([FF, "-v", "error", "-i", p, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout, dtype=np.float32).astype(np.float64)


ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("raw")
ap.add_argument("--win", type=float, default=0.5); ap.add_argument("--hop", type=float, default=0.25)
ap.add_argument("--min", type=float, default=0.6); ap.add_argument("--json")
a = ap.parse_args()
R, S = load(a.ref), load(a.raw)
n = 1 << int(np.ceil(np.log2(len(S) + int(a.win * SR))))
FS = np.fft.rfft(S, n)
cs = np.concatenate([[0], np.cumsum(S ** 2)])
m = int(a.win * SR)
e = np.sqrt(np.maximum(cs[m:] - cs[:-m], 1e-12))
rows = []
t = 0.0
while (t + a.win) * SR <= len(R):
    w = R[int(t * SR): int(t * SR) + m]
    if np.linalg.norm(w) < 1e-3:
        rows.append((t, None, 0.0)); t += a.hop; continue
    c = np.fft.irfft(FS * np.conj(np.fft.rfft(w, n)), n)[: len(S) - m + 1] / (e * np.linalg.norm(w))
    i = int(c.argmax()); rows.append((t, i / SR, float(c[i]))); t += a.hop
segs = []
for t, r, s in rows:
    if r is None or s < a.min:
        continue
    off = r - t
    if segs and abs(off - segs[-1]["off"]) < 0.04 and t - segs[-1]["ref_e"] <= a.hop * 2 + 1e-6:
        g = segs[-1]; g["ref_e"] = t + a.win; g["n"] += 1; g["score"] += s
    else:
        segs.append({"ref_s": t, "ref_e": t + a.win, "off": off, "n": 1, "score": s})
for g in segs:
    g["score"] = round(g["score"] / g["n"], 3); g["raw_s"] = round(g["ref_s"] + g["off"], 3); g["raw_e"] = round(g["ref_e"] + g["off"], 3)
    print(f"ref {g['ref_s']:6.2f}-{g['ref_e']:6.2f} -> raw {g['raw_s']:7.2f}-{g['raw_e']:7.2f}  off {g['off']:7.3f}  n={g['n']:3d} score {g['score']}")
if a.json:
    json.dump(segs, open(a.json, "w"), indent=1)
