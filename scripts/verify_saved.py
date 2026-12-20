"""verify_saved.py <draft_content.json> <ref> <raw> <vglobal_raw.npy> : read the SAVED Facecam track back and check every
segment against the reference: picture (gameplay crop, 10 fps, raw cache) and audio (spectral) correlation."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import json, subprocess, sys, numpy as np
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF; S = 32; US = 1e6
D = json.load(open(sys.argv[1], encoding="utf-8")); ref, raw = sys.argv[2], sys.argv[3]; R = np.load(sys.argv[4])
tr = next(t for t in D["tracks"] if t.get("name") == "Facecam")
segs = sorted((s["target_timerange"]["start"] / US, s["target_timerange"]["duration"] / US, s["source_timerange"]["start"] / US, s.get("speed", 1.0)) for s in tr["segments"])
b = subprocess.run([FF, "-v", "error", "-i", ref, "-vf", f"fps=10,crop=720:550:0:700,scale={S}:{S},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
Q = np.frombuffer(b, np.uint8).reshape(-1, S * S).astype(np.float32); Q -= Q.mean(1, keepdims=True); Q /= np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9
def aud(p, ss, t):
    x = np.frombuffer(subprocess.run([FF, "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", p, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    fr = np.lib.stride_tricks.sliding_window_view(x, 512)[::160] * np.hanning(512); A = np.log1p(np.abs(np.fft.rfft(fr, axis=1))[:, 4:200]); A -= A.mean(); return A / (np.linalg.norm(A) + 1e-9)
prev_end, bad = 0.0, 0
for at, dur, src, sp in segs:
    gap = at - prev_end; prev_end = at + dur; off = src - at
    ks = range(int(np.ceil((at + 0.05) * 10)), int(np.floor((at + dur - 0.05) * 10)) + 1)
    pc = [float(Q[k] @ R[int(round((k / 10 + off) * 10))]) for k in ks if k < len(Q)]
    a = aud(ref, at + 0.05, max(dur - 0.1, 0.15)); bb = aud(raw, at + 0.05 + off, max(dur - 0.1, 0.15)); m = min(len(a), len(bb))
    ac = float((a[:m] * bb[:m]).sum())
    flag = "" if (np.median(pc) > 0.6 or ac > 0.6) and abs(gap) < 1e-3 and sp == 1.0 else "  <<CHECK"
    bad += bool(flag)
    print(f"{at:6.2f}+{dur:5.2f} src {src:7.2f} speed {sp}  picture med {np.median(pc):.2f}  audio {ac:.2f}  gap {gap:+.3f}{flag}", flush=True)
print("segments", len(segs), "flagged", bad, "end", round(prev_end, 3))
