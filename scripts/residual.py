"""Strip the raw clip's own audio out of the reference -> what the editor ADDED (music beds + SFX), as a wav.

usage: residual.py <reference> <raw> <build.py or cuts.txt containing CUTS> <out.wav>
For each CUTS slice, aligns raw at its offset, fits the gain by least squares (per 1 s block) and subtracts.
Then run music_scan.py / media_tools identify / sfx_scan.py on out.wav: with the speech gone, quiet beds score far
higher and Shazam can name songs it missed on the full mix. Also prints residual loudness per second (dB) so you can
see where music is present at all.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import re, sys, shutil, subprocess, wave, numpy as np

FF = _S.FF
SR = 16000


def load(p):
    return np.frombuffer(subprocess.run([FF, "-v", "error", "-i", p, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                        capture_output=True).stdout, dtype=np.float32).astype(np.float64)


ref, raw = load(sys.argv[1]), load(sys.argv[2])
cuts = [tuple(map(float, m)) for m in re.findall(r"\(([\d.]+), ([\d.]+), ([\d.]+)\)", open(sys.argv[3], encoding="utf-8").read())]
res = ref.copy()
for rs, re_, off in cuts:
    a, b = int(rs * SR), min(int(re_ * SR), len(ref))
    for s in range(a, b, SR):
        e = min(s + SR, b); o = int(round(off * SR))
        y = raw[s + o:e + o]
        if len(y) != e - s: continue
        best = None
        for lag in range(-8, 9):          # +-0.5 ms fine alignment
            yy = raw[s + o + lag:e + o + lag]
            if len(yy) != e - s: continue
            g = (ref[s:e] @ yy) / (yy @ yy + 1e-9); r = ref[s:e] - g * yy
            if best is None or r @ r < best[0]: best = (r @ r, r)
        res[s:e] = best[1]
pcm = (np.clip(res, -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[4], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
db = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-12)
print("sec  ref_dB  added_dB")
for t in range(int(len(ref) / SR)):
    print(f"{t:3d}  {db(ref[t*SR:(t+1)*SR]):6.1f}  {db(res[t*SR:(t+1)*SR]):6.1f}")
