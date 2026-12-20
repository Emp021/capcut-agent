"""Find which library SFX occur in a reference edit, and when.

usage: sfx_scan.py <reference> <library_dir> [--max-len 8] [--top 3] [--min 0.25]
For every audio/video file in the library shorter than --max-len seconds, trims its leading silence, then does a
normalized FFT cross-correlation of its first 0.6 s against the reference audio. Prints hits above --min:
  ref_time  score  asset  (lead_in_trimmed = suggested srcStartSec)
Scores are cosine similarity (0..1). Speech on top lowers them.
Reviewed 2026-12-01: bamboo 0.57 and vine-boom 0.80 were real; both risers (0.35/0.44) and RIZZ (0.41) were FALSE
(the user deleted them). Noise-like sounds (risers, whooshes, rizz) need >= 0.55; percussive hits >= 0.45; below that
only place it if a flash/cut/annotation lands on the same frame. Long SFX (suspense stings ~23 s files) are found by
music_scan.py, not here.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import argparse, subprocess, shutil, json, numpy as np
from pathlib import Path

FF = _S.FF
FP = _S.FFPROBE
SR = 8000
EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".mov", ".webm", ".mkv"}


def load(p, t=None):
    cmd = [FF, "-v", "error", "-i", str(p)] + (["-t", str(t)] if t else []) + ["-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).copy()


def dur(p):
    try: return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout)
    except Exception: return 1e9


def ncc(tmpl, sig):
    m = len(tmpl); n = 1 << int(np.ceil(np.log2(len(sig) + m)))
    c = np.fft.irfft(np.fft.rfft(sig, n) * np.conj(np.fft.rfft(tmpl, n)), n)[: len(sig) - m + 1]
    e = np.sqrt(np.maximum(np.convolve(sig ** 2, np.ones(m), "valid"), 1e-12)) if m < 2000 else None
    if e is None:
        cs = np.concatenate([[0], np.cumsum(sig.astype(np.float64) ** 2)]); e = np.sqrt(np.maximum(cs[m:] - cs[:-m], 1e-12))
    return c / (e * (np.linalg.norm(tmpl) + 1e-12))


ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("lib")
ap.add_argument("--max-len", type=float, default=30); ap.add_argument("--top", type=int, default=3); ap.add_argument("--min", type=float, default=0.25)
a = ap.parse_args()
ref = load(a.ref)
hits = []
for f in sorted(Path(a.lib).iterdir()):
    if f.suffix.lower() not in EXT or dur(f) > a.max_len: continue
    x = load(f, 4)
    if len(x) < 400: continue
    thr = 0.05 * np.abs(x).max(); nz = np.where(np.abs(x) > thr)[0]
    lead = int(nz[0]) if len(nz) else 0
    t = x[lead: lead + int(0.6 * SR)]
    if len(t) < 400 or np.linalg.norm(t) == 0: continue
    c = ncc(t, ref)
    found = []
    for _ in range(a.top):
        i = int(c.argmax()); s = float(c[i])
        if s < a.min: break
        found.append((round(i / SR, 3), round(s, 3)))
        c[max(0, i - SR): i + SR] = -1
    for tt, s in found:
        hits.append({"ref_t": tt, "score": s, "asset": f.name, "srcStart": round(lead / SR, 3)})
for h in sorted(hits, key=lambda h: h["ref_t"]):
    print(f"{h['ref_t']:7.3f}  {h['score']:.3f}  srcStart={h['srcStart']:.3f}  {h['asset']}")
