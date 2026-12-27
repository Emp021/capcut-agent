"""songcheck.py <job folder> "<song name part>" ["<another>" ...] : does a library song run on through the whole reference?
Use it when sounds.py finds a song only for a few seconds (or Shazam names one and then refuses). Matches 2.5 s windows of work/added.wav against
the song. The same start value in nearly every window = one unbroken bed: use it as song_time at 0.0, with the median gain. About 30 s per 3 songs."""
import sys
import numpy as np
from pathlib import Path
import ddcore as d

R, WIN, STEP = 8000, 2.5, 1.25


def band(x): X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / R); X[(f < 150) | (f > 1500)] = 0; return np.fft.irfft(X, len(x))


def main():
    J = Path(sys.argv[1]) if Path(sys.argv[1]).is_absolute() else d.JOBS / sys.argv[1]; add = band(d.audio(str(J / "work" / "added.wav"), R)); n = int(WIN * R)
    for p in sorted(d.LIBRARY.iterdir()):
        if p.suffix.lower() not in d.AUDIO_EXT or not any(a.lower() in p.name.lower() for a in sys.argv[2:]): continue
        s = band(d.audio(str(p), R)[:R * 240])
        if len(s) < n + R: continue
        N = 1 << int(np.ceil(np.log2(len(s) + n))); F = np.fft.rfft(s, N); cs = np.concatenate([[0], np.cumsum(s ** 2)]); E = cs[n:] - cs[:-n]; loud = E > .02 * np.median(E); hits = []      # quiet tails of a song match anything: left out
        for t in np.arange(0, len(add) / R - WIN, STEP):
            q = add[int(t * R):int(t * R) + n]; c = np.fft.irfft(F * np.conj(np.fft.rfft(q, N)), N)[:len(E)]; r = np.where(loud, c / np.sqrt(E * (q @ q) + 1e-9), 0); i = int(r.argmax()); hits.append((t, i / R - t, float(r[i]), float(c[i] / E[i])))
        at = np.array([h[1] for h in hits]); mid = max(at, key=lambda a: (abs(at - a) < .03).sum()); same = [h for h in hits if abs(h[1] - mid) < .03]
        print(f"{p.name[:60]}: {len(same)} of {len(hits)} windows agree on song_time {mid:.3f} at 0.0, gain {np.median([h[3] for h in same]):.2f}, windows {same[0][0]:.1f}-{same[-1][0] + WIN:.1f} s" + ("  << ONE BED" if len(same) > .7 * len(hits) else ""))


if __name__ == "__main__": main()
