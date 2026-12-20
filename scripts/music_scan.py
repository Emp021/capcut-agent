"""Find every stretch of library music in a reference edit (works under speech, catches several tracks / restarts).

usage: music_scan.py <reference> <library_dir> [--min-len 20] [--win 3] [--hop 1] [--min 0.12] [--only substr]
For every library file longer than --min-len seconds (music beds), slides --win s windows of the reference audio
across the whole track (normalized FFT cross-correlation). A window "hits" when its best score >= --min; consecutive
hits whose implied offset (track_pos - ref_t) agree within 0.1 s are merged into one placement:
  ref_start-ref_end  track  srcStart  mean_score  windows
srcStart is the CapCut source in-point for a segment placed at ref_start. Run this BEFORE Shazam: Shazam only
names one dominant song per window and misses quiet beds under dialogue (Hollywood edit 2026-12-01 missed
Sneaky Snitch + Investigations + the first Starfall section this way).
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import argparse, subprocess, shutil, numpy as np
from pathlib import Path

FF = _S.FF
FP = _S.FFPROBE
SR = 4000
EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".mov", ".webm", ".mkv"}


def load(p):
    cmd = [FF, "-v", "error", "-i", str(p), "-vn", "-ac", "1", "-ar", str(SR), "-af", "highpass=f=120", "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).astype(np.float64)


def dur(p):
    try: return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                     capture_output=True, text=True).stdout)
    except Exception: return 0


def ncc(tmpl, sig, F=None):
    m = len(tmpl); n = 1 << int(np.ceil(np.log2(len(sig) + m)))
    F = np.fft.rfft(sig, n) if F is None else F
    c = np.fft.irfft(F * np.conj(np.fft.rfft(tmpl, n)), n)[: len(sig) - m + 1]
    cs = np.concatenate([[0], np.cumsum(sig ** 2)]); e = np.sqrt(np.maximum(cs[m:] - cs[:-m], 1e-12))
    return c / (e * (np.linalg.norm(tmpl) + 1e-12))


ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("lib")
ap.add_argument("--min-len", type=float, default=20); ap.add_argument("--win", type=float, default=3)
ap.add_argument("--hop", type=float, default=1); ap.add_argument("--min", type=float, default=0.12)
ap.add_argument("--only")
a = ap.parse_args()
ref = load(a.ref); W, H = int(a.win * SR), int(a.hop * SR)
wins = [(i / SR, ref[i:i + W]) for i in range(0, len(ref) - W, H)]
for f in sorted(Path(a.lib).iterdir()):
    if f.suffix.lower() not in EXT or (a.only and a.only.lower() not in f.name.lower()): continue
    if dur(f) < a.min_len: continue
    trk = load(f)
    if len(trk) < W: continue
    n = 1 << int(np.ceil(np.log2(len(trk) + W))); F = np.fft.rfft(trk, n)
    hits = []
    for t, w in wins:
        if np.linalg.norm(w) == 0: continue
        c = ncc(w, trk, F); j = int(c.argmax())
        if c[j] >= a.min: hits.append((t, j / SR - t, float(c[j])))
    segs = []
    for t, off, sc in hits:
        if segs and abs(segs[-1]["off"] - off) < 0.1 and t - segs[-1]["end"] <= a.hop + 1e-6:
            s = segs[-1]; s["end"] = t; s["sc"].append(sc)
        else:
            segs.append({"start": t, "end": t, "off": off, "sc": [sc]})
    for s in segs:
        if len(s["sc"]) < 2: continue   # single-window hits are noise
        print(f"{s['start']:6.2f}-{s['end'] + a.win:6.2f}  srcStart={s['start'] + s['off']:7.2f}  score={np.mean(s['sc']):.2f}  n={len(s['sc'])}  {f.name}")
