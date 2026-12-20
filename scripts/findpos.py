"""findpos.py <added.wav> <song> t0-t1 ... : best position of each ref window anywhere in the song (FFT xcorr, normalized).
OUTPUT: "pos P (ref0 X)" means song position P at the window start t0, X = P - t0, so  song_pos = ref_time + X
and the CapCut srcStart for a clip placed at ref time A is A + X.  Ignore hits with r > 1 (silent-window artefacts).
(2026-12-15: the Wind build used A - X for "Ban this Guy" -> 0.53 s late; re-verified with songgain.py lag -0.26.)"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, numpy as np
FF = _S.FF; SR = 8000
def load(p):
    b = subprocess.run([FF, "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-af", "highpass=f=100", "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32).astype(np.float64)
A, S = load(sys.argv[1]), load(sys.argv[2])
for spec in sys.argv[3:]:
    a, b = map(float, spec.split("-")); x = A[int(a * SR):int(b * SR)]; n = len(x)
    N = 1 << int(np.ceil(np.log2(len(S) + n)))
    c = np.fft.irfft(np.fft.rfft(S, N) * np.conj(np.fft.rfft(x, N)), N)[:len(S) - n]
    cs = np.concatenate([[0], np.cumsum(S ** 2)])
    e = np.sqrt(np.maximum(cs[n:] - cs[:-n], 0))[:len(c)] * np.linalg.norm(x) + 1e-9
    r = c / e; idx = np.argsort(r)[::-1]; top = []
    for k in idx:
        if all(abs(k - t) > SR for t in top): top.append(k)
        if len(top) == 3: break
    print(spec, "  ".join(f"pos {k/SR:7.2f} (ref0 {k/SR - a:7.2f}) r {r[k]:.2f}" for k in top))
