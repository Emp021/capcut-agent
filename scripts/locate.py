"""Find where a known audio asset (music bed or SFX) sits inside an edited reference.

usage: locate.py <reference> <asset> [--from S --to E] [--win 4]
Slides short windows of the reference (between --from/--to) over the asset with FFT cross-correlation
(onset-envelope based, robust to speech on top). For each window prints the best asset offset and score, so
  asset_src_start = asset_offset - (window_start - placement_start)
A constant (ref_time - asset_time) across windows = the clip's placement; where scores collapse, the asset stops.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import argparse, subprocess, shutil, numpy as np
from pathlib import Path

FF = _S.FF
SR = 8000


def load(p, ss=None, t=None):
    cmd = [FF, "-v", "error"] + (["-ss", str(ss)] if ss is not None else []) + (["-t", str(t)] if t else []) + ["-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32)


def env(x, hop=80):  # 10 ms onset-strength envelope
    n = len(x) // hop
    e = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-9)
    d = np.maximum(np.diff(np.log(e), prepend=np.log(e[0])), 0)
    return (d - d.mean()) / (d.std() + 1e-9)


def xcorr(a, b):  # best lag of short a inside long b
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)[: len(b) - len(a) + 1]
    i = int(c.argmax()); return i, float(c[i] / len(a))


ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("asset")
ap.add_argument("--from", dest="f", type=float, default=0); ap.add_argument("--to", type=float, default=None); ap.add_argument("--win", type=float, default=4)
a = ap.parse_args()
A = env(load(a.asset))
end = a.to or float(subprocess.run([FF.replace("ffmpeg.exe", "ffprobe.exe").replace("ffmpeg", "ffprobe") if "ffmpeg" in FF else "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.ref], capture_output=True, text=True).stdout or 0)
t = a.f
print(f"{'ref_t':>7} {'asset_t':>8} {'ref-asset':>9} score")
while t + a.win <= end + 1e-6:
    R = env(load(a.ref, t, a.win))
    if len(R) < 10 or len(R) >= len(A): break
    i, s = xcorr(R, A)
    print(f"{t:7.2f} {i/100:8.2f} {t - i/100:9.2f} {s:.3f}")
    t += a.win / 2
