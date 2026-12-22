"""findcuts.py <ref> <raw> [<raw2> ...] --out <workdir> : the cut map from SOUND AND PICTURE together -> cuts.json + report.

Every reference frame gets scored against every plausible raw offset, by waveform match (voice/game sound) and by gameplay
picture match (any punch-in zoom), and the best path through those offsets is the cut map. Repeated sounds no longer fool
it (the picture disagrees), nor static scenes (the sound decides), nor loud music (the picture carries it).
cuts.json: {"cuts": [{start, end, offset, raw (index), sound, picture, zoom, flag}], "picture_lag", "raws"}
  offset = raw time - reference time (container clock, ready for CapCut).  flag = why a slice needs your eyes, else "".
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
import ddcore as d

FPS, SR, N = 30, 8000, 24
RW, RH = 256, 144                      # raw proxy
ZOOMS = (1.0, 1.18, 1.63, 2.26)        # punch-ins seen so far


def resize(frames, box, n=N):
    """crop box (x0, y0, x1, y1 in px, may be fractional) of every frame -> n*n normalised vectors"""
    x0, y0, x1, y1 = box; H, W = frames.shape[1:]; sub = 2
    xs = np.clip(((np.arange(n * sub) + .5) / (n * sub) * (x1 - x0) + x0).astype(int), 0, W - 1)
    ys = np.clip(((np.arange(n * sub) + .5) / (n * sub) * (y1 - y0) + y0).astype(int), 0, H - 1)
    out = np.empty((len(frames), n * n), np.float32)
    for a in range(0, len(frames), 512):
        f = np.asarray(frames[a:a + 512])[:, ys][:, :, xs].astype(np.float32)
        f = f.reshape(len(f), n, sub, n, sub).mean((2, 4)).reshape(len(f), -1); f -= f.mean(1, keepdims=True)
        out[a:a + 512] = f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-3)
    return out


def register(ref_f, raw_f, box, lo=.6, hi=1.9):
    half = lambda f: np.asarray(f)[:f.shape[0] // 2 * 2, :f.shape[1] // 2 * 2].astype(np.float32).reshape(f.shape[0] // 2, 2, f.shape[1] // 2, 2).mean((1, 3)).astype(np.uint8)
    b = _register(half(ref_f), half(raw_f), [v // 2 for v in box], np.geomspace(lo, hi, max(4, int(np.log(hi / lo) / .06))))
    return _register(ref_f, raw_f, box, np.linspace(b[1] * .955, b[1] * 1.045, 7)) if b[0] > .3 else b


def _register(ref_f, raw_f, box, scales):
    """where the reference patch `box` (px of ref_f) sits in raw_f: best (ncc, scale, x, y) with scale = ref px per raw px"""
    x0, y0, x1, y1 = box; P = ref_f[y0:y1, x0:x1].astype(np.float32); P = P - P.mean(); P /= np.linalg.norm(P) + 1e-6; h, w = P.shape; best = (-1, 0, 0, 0)
    src = Image.fromarray(np.asarray(raw_f))
    for r in scales:
        W, H = round(raw_f.shape[1] * r), round(raw_f.shape[0] * r)
        if H < h or W < w: continue
        I = np.asarray(src.resize((W, H), Image.BILINEAR)).astype(np.float32); s = (1 << int(np.ceil(np.log2(H))), 1 << int(np.ceil(np.log2(W))))
        num = np.fft.irfft2(np.fft.rfft2(I, s) * np.conj(np.fft.rfft2(P, s)), s)[:H - h + 1, :W - w + 1]
        c1, c2 = (np.pad(v, ((1, 0), (1, 0))).cumsum(0).cumsum(1) for v in (I.astype(np.float64), I.astype(np.float64) ** 2)); bx = lambda c: c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]
        v = np.sqrt(np.maximum(bx(c2) - bx(c1) ** 2 / (h * w), 25 * h * w * .04)); n = num / v; i = np.unravel_index(n.argmax(), n.shape)
        if n[i] > best[0]: best = (float(n[i]), float(r), i[1] / r, i[0] / r)
    return best


def viterbi(S, lam):
    """S [frames, states] -> best state per frame, paying lam for every switch"""
    T, K = S.shape; back = np.empty((T, K), np.int32); v = S[0].copy(); idx = np.arange(K)
    for t in range(1, T):
        j = int(v.argmax()); sw = v[j] - lam; stay = v >= sw; back[t] = np.where(stay, idx, j); v = np.where(stay, v, sw) + S[t]
    p = np.empty(T, np.int32); p[-1] = v.argmax()
    for t in range(T - 1, 0, -1): p[t - 1] = back[t, p[t]]
    return p


class Raw:
    def __init__(s, path, work):
        s.path = path; s.f = d.proxy(path, RW, RH, FPS, work / (Path(path).stem + ".proxy"), mini=(64, 36)); s.a = d.audio(path, SR, 100); s.sx = d.probe(path)["width"] / RW


def layout(refp, raws, anchors):
    """gameplay placement in the reference: median registration at sure moments; falls back to the standard split layout"""
    H, W = refp.shape[1:]; box = (int(W * .08), int(H * .62), int(W * .92), int(H * .93)); got = []
    for t, k, off in anchors:
        i, j = int(t * FPS), int((t + off) * FPS)
        if i < len(refp) and 0 <= j < len(raws[k].f): got.append(register(refp[i], raws[k].f[j], box))
    good = [g for g in got if g[0] > .6]
    if len(good) >= 3:
        rs = W / 133.3; usual = [g for g in good if abs(g[1] / rs - 1) < .06]                    # the user's usual layout wins when it is there at all
        r = float(np.median([g[1] for g in (usual if len(usual) >= 2 else good)])); same = [g for g in good if abs(g[1] - r) < .06]
        if len(same) >= (2 if len(usual) >= 2 else max(2, len(good) // 3)):
            x, y = float(np.median([g[2] for g in same])), float(np.median([g[3] for g in same])); return (x, y, x + (box[2] - box[0]) / r, y + (box[3] - box[1]) / r), box, r, f"measured at {len(same)}/{len(got)} moments"
    r = W / 133.3; return (61.5 + box[0] / r, 15.7 + (box[1] - H * 880 / 1920) / r, 61.5 + box[2] / r, 15.7 + (box[3] - H * 880 / 1920) / r), box, r, "standard split layout (not measurable)"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("raw", nargs="+"); ap.add_argument("--out", required=True)
    ap.add_argument("--lam", type=float, default=1.6); ap.add_argument("--quiet", action="store_true"); a = ap.parse_args()
    t0 = time.time(); work = Path(a.out); work.mkdir(parents=True, exist_ok=True)
    P = d.probe(a.ref); rh = 240; rw = round(P["width"] / P["height"] * rh / 2) * 2
    ref = d.proxy(a.ref, rw, rh, FPS, work / "ref.proxy", mini=(36, 64)); A = d.audio(a.ref, SR, 100); raws = [Raw(r, work) for r in a.raw]
    T = min(len(ref), int(len(A) / SR * FPS) + 1); m = SR // 2; cand = []      # (raw, offset, strength)
    # --- sound candidates: 0.5 s windows against each whole raw
    lo4 = lambda x: x[:len(x) // 2 * 2].reshape(-1, 2).mean(1); A4 = lo4(A); S4 = SR // 2; m = S4 // 2
    for k, R in enumerate(raws):
        R4 = lo4(R.a); n = 1 << int(np.ceil(np.log2(len(R4) + m))); F = np.fft.rfft(R4, n); cs = np.concatenate([[0], np.cumsum(R4.astype(np.float64) ** 2)]); L = len(R4) - m + 1; E = np.maximum(cs[m:] - cs[:-m], 0).astype(np.float32)
        for i in range(0, len(A4) - m, S4 // 4):
            q = A4[i:i + m]; e = float(q @ q)
            if e < 5e-5: continue
            c = np.fft.irfft(F * np.conj(np.fft.rfft(q, n)), n)[:L] / np.sqrt((E + 2e-3 * e + 1e-6) * e)
            for j, x in d.peaks(c, 4, S4 // 20): cand.append((k, (j - i) / S4, x, i / S4))
    bins = {}                                     # the surest sound match in each 16th of the video, so every framing gets measured
    for k, o, x, t in cand:
        h = int(t / (T / FPS) * 16)
        if x > .5 and (h not in bins or x > bins[h][0]): bins[h] = (x, t + .25, k, o)
    anchors = [v[1:] for v in bins.values()]
    rawbox, refbox, r, how = layout(ref, raws, anchors)
    cx, cy, bw, bh = (rawbox[0] + rawbox[2]) / 2, (rawbox[1] + rawbox[3]) / 2, rawbox[2] - rawbox[0], rawbox[3] - rawbox[1]
    # zooms keep the gameplay window's own centre
    H = ref.shape[1]; wc = H * 1266 / 1920; cyw = cy + (wc - (refbox[1] + refbox[3]) / 2) / r
    boxes = []
    for z in ZOOMS:
        c2 = cyw + ((refbox[1] + refbox[3]) / 2 - wc) / (r * z); boxes.append((cx - bw / z / 2, c2 - bh / z / 2, cx + bw / z / 2, c2 + bh / z / 2))
    Q = resize(ref[:T], refbox); V = [[resize(R.f, b) for b in boxes] for R in raws]
    # facecam as a third witness (tells apart moments where the game picture stands still)
    fb = (int(rw * .12), int(rh * .05), int(rw * .82), int(rh * .30)); got = []
    for t, k, off in anchors:
        i, j = int(t * FPS), int((t + off) * FPS)
        if i < T and 0 <= j < len(raws[k].f): got.append(register(ref[i], raws[k].f[j], fb, r * 1.6, r * 5))
    good = [g for g in got if g[0] > .6]; FMs = None
    if len(good) >= 3 and len(good) >= len(got) * .4:
        g = [float(np.median([x[q] for x in good])) for q in (1, 2, 3)]; fbox = (g[1], g[2], g[1] + (fb[2] - fb[0]) / g[0], g[2] + (fb[3] - fb[1]) / g[0])
        if np.mean([abs(x[1] / g[0] - 1) < .08 for x in good]) > .5:
            QF = resize(ref[:T], fb); FMs = [np.clip((resize(R.f, fbox) @ QF.T - .75) / .25, 0, 1) for R in raws]
    PM, PZ = [], []                               # [raw frame, ref frame] best picture match over the zooms, and which zoom
    for v in V:
        M = v[0] @ Q.T; Z = np.zeros(M.shape, np.uint8)
        for z in range(1, len(ZOOMS)):
            M2 = v[z] @ Q.T; b = M2 > M + .02; M[b] = M2[b]; Z[b] = z; del M2, b
        PM.append(M); PZ.append(Z)
    V = None
    # --- picture candidates: every 3rd frame against each whole raw
    for i in range(0, T, 3):
        for k in range(len(raws)):
            c = PM[k][:, i]
            for j, s in d.peaks(c, 2, 6):
                if s > .8: cand.append((k, (j - i) / FPS, s * .6, i / FPS))
    cand.sort(key=lambda c: -c[2]); keep = []; seen = {}
    for k, o, s, _ in cand:                       # one state per distinct offset (12 ms), strongest first
        b = round(o / .012)
        if any((k, b + e) in seen for e in (-1, 0, 1)): continue
        seen[(k, b)] = 1; keep.append((k, o))
        if len(keep) >= 1400: break
    win = int(.24 * SR); fi = (np.arange(T) * SR / FPS + SR / FPS / 2).astype(int)
    pad = np.concatenate([[0], np.cumsum(A.astype(np.float64) ** 2)]); lo, hi = np.clip(fi - win // 2, 0, len(A)), np.clip(fi + win // 2, 0, len(A)); eA = pad[hi] - pad[lo]; loud = np.clip((10 * np.log10(eA / win + 1e-12) + 60) / 25, 0, 1)

    def sound(k, o):
        R = raws[k].a; s = int(round(o * SR)); y = np.zeros(len(A), np.float32); a0, a1 = max(0, -s), min(len(A), len(R) - s)
        if a1 <= a0: return np.zeros(T, np.float32)
        y[a0:a1] = R[a0 + s:a1 + s]; c = np.concatenate([[0], np.cumsum((A * y).astype(np.float64))]); e = np.concatenate([[0], np.cumsum((y * y).astype(np.float64))])
        return ((c[hi] - c[lo]) / np.sqrt(eA * (e[hi] - e[lo]) + 1e-8 * win ** 2 + 1e-9)).astype(np.float32)

    def picture(k, o, lag):
        j = np.round(np.arange(T) + o * FPS - lag).astype(int); L = len(PM[k]); ok = (j >= 0) & (j < L); jj = np.clip(j, 0, L - 1)
        return np.where(ok, PM[k][jj, np.arange(T)], 0), PZ[k][jj, np.arange(T)]
    snd = np.stack([sound(k, o) for k, o in keep], 1); snd = np.maximum(snd, 0) * loud[:, None]

    def solve(lag):
        r2 = [picture(k, o, lag) for k, o in keep]; pic = np.stack([x[0] for x in r2], 1); pz = np.stack([x[1] for x in r2], 1)
        S = snd + 1.1 * np.clip((pic - .3) / .7, 0, 1)
        if FMs is not None:
            for q, (k, o) in enumerate(keep):
                j = np.round(np.arange(T) + o * FPS - lag).astype(int); ok = (j >= 0) & (j < len(FMs[k])); S[:, q] += .6 * np.where(ok, FMs[k][np.clip(j, 0, len(FMs[k]) - 1), np.arange(T)], 0)
        return viterbi(S, a.lam), pic, pz
    p, pic, pz = solve(0.0)
    # --- the reference's picture may run early/late against its own sound: measure it where the picture MOVES, then solve again
    lags = np.arange(-6, 7); lag = 0.0; tab = np.stack([[picture(*keep[q], float(L))[0] for L in lags] for q in np.unique(p)]); row = {q: i for i, q in enumerate(np.unique(p))}
    sure = [t for t in range(8, T - 8) if snd[t, p[t]] > .5 and p[t - 8] == p[t] == p[t + 8]]
    if len(sure) > 60:
        G = np.stack([tab[row[p[t]], :, t] for t in sure]); mv = np.ptp(G, 1); G = G[mv >= np.quantile(mv, .7)]; lag = float(lags[G.mean(0).argmax()])
        if lag: p, pic, pz = solve(lag)
    cuts = []; b = [0] + [t for t in range(1, T) if p[t] != p[t - 1]] + [T]
    for s, e in zip(b, b[1:]):
        k, o = keep[p[s]]; sn, pc = snd[s:e, p[s]], pic[s:e, p[s]]; z = int(np.bincount(pz[s:e, p[s]]).argmax())
        # sample-accurate offset from the slice's own sound
        q = A[int(s * SR / FPS):int(e * SR / FPS)]; i0 = int((s / FPS + o) * SR); g = SR // 12; seg = raws[k].a[max(0, i0 - g):i0 + len(q) + g]
        if np.median(sn) > .3 and len(seg) > len(q): c = d.xcorr(seg, q); o2 = (max(0, i0 - g) + int(c.argmax())) / SR - s / FPS; o = o2 if abs(o2 - o) < .07 else o
        cuts.append(dict(start=round(s / FPS, 4), end=round(e / FPS, 4), offset=round(o, 4), raw=k, sound=round(float(np.median(sn)), 2), picture=round(float(np.median(pc)), 2), zoom=ZOOMS[z], flag=""))
    out = []
    for c in cuts:                                 # same offset on both sides = no cut there
        if out and out[-1]["raw"] == c["raw"] and abs(out[-1]["offset"] - c["offset"]) < .02:
            q, L1, L2 = out[-1], out[-1]["end"] - out[-1]["start"], c["end"] - c["start"]
            for f in ("sound", "picture"): q[f] = round((q[f] * L1 + c[f] * L2) / (L1 + L2), 2)
            q["end"] = c["end"]
        else: out.append(c)
    # --- punch-ins: which framing each frame of a slice uses; a framing change splits the slice (same offset, no jump)
    def sims(c, box, x0, x1, tol=0):
        F = raws[c["raw"]].f; j = np.clip(np.round(np.arange(x0, x1) + c["offset"] * FPS - lag).astype(int), 0, len(F) - 1); u = np.unique(j)
        lo_ = max(0, u[0] - tol); G = resize(F[lo_:u[-1] + 1 + tol], box); at = j - lo_
        return np.max([np.einsum("ij,ij->i", G[np.clip(at + e, 0, len(G) - 1)], Q[x0:x1]) for e in range(-tol, tol + 1)], 0)

    def measure(c, x0, x1):
        g = []
        for f in np.linspace(x0, x1 - 1, 4)[1:3]:
            i, j = int(f), int(round(f + c["offset"] * FPS - lag))
            if 0 <= j < len(raws[c["raw"]].f): g.append(register(ref[i], raws[c["raw"]].f[j], refbox, r * .8, r * 2.6))
        g = sorted(x for x in g if x[0] > .6); return g
    split = []
    for c in out:
        x0, x1 = round(c["start"] * FPS), min(round(c["end"] * FPS), T); bx = list(boxes); c["box"] = boxes[0]; c["framing"] = None
        if x1 - x0 < 8: split.append(c); continue
        M = np.stack([sims(c, b, x0, x1) for b in bx], 1)
        if np.median(M[:, 0]) < .8 or np.median(M.max(1)) - np.median(M[:, 0]) > .02 or np.mean(M[:, 0] < .6) > .1:
            for span in ((x0, x1), (x0, (x0 + x1) // 2), ((x0 + x1) // 2, x1)):          # add the measured framings to the list
                for g in measure(c, *span):
                    if abs(g[1] / r - 1) > .03: bx.append((g[2], g[3], g[2] + (refbox[2] - refbox[0]) / g[1], g[3] + (refbox[3] - refbox[1]) / g[1]))
            M = np.stack([sims(c, b, x0, x1) for b in bx], 1); M[:, 0] += .02; q = viterbi(M, 1.0); e = [0] + [t for t in range(1, len(q)) if q[t] != q[t - 1]] + [len(q)]
            for s0, s1 in zip(e, e[1:]):
                n = dict(c, start=round((x0 + s0) / FPS, 4), end=round((x0 + s1) / FPS, 4), box=bx[q[s0]]); n["picture"] = round(float(np.median(M[s0:s1, q[s0]])), 2); k = (boxes[0][2] - boxes[0][0]) / (n["box"][2] - n["box"][0])
                n["zoom"] = round(k, 3); sx = raws[c["raw"]].sx
                if abs(k - 1) > .03: n["framing"] = dict(raw_box=[round(v * sx) for v in n["box"]], ref_box=[round(v / rw, 4) if i % 2 == 0 else round(v / rh, 4) for i, v in enumerate(refbox)])
                if split and split[-1]["offset"] == n["offset"] and split[-1]["raw"] == n["raw"] and abs(split[-1]["zoom"] - k) < .06: split[-1]["end"] = n["end"]
                else: split.append(n)
        else: c["zoom"] = 1.0; c["picture"] = round(float(np.median(M[:, 0])), 2); split.append(c)
    # neighbours that only differ in zoom are one shot with a moving camera: read its zoom curve every 0.25 s
    out = []
    for c in split:
        q = out[-1] if out else None
        if q and q["offset"] == c["offset"] and q["raw"] == c["raw"] and q["framing"] and c["framing"]: q["end"] = c["end"]; q["picture"] = round((q["picture"] + c["picture"]) / 2, 2)
        else: out.append(c)
    for c in out:
        if not c["framing"]: continue
        L = c["end"] - c["start"]; keys = []; sx = raws[c["raw"]].sx
        for f in np.linspace(c["start"] + .034, c["end"] - .067, int(np.clip(L / .25, 2, 14))):
            i, j = int(round(f * FPS)), int(round((f + c["offset"]) * FPS - lag))
            if i >= T or not 0 <= j < len(raws[c["raw"]].f): continue
            g = register(ref[i], raws[c["raw"]].f[j], refbox, r * .85, r * 2.6)
            if g[0] > .6: keys.append(dict(t=round(f - c["start"], 3), zoom=round(g[1] / r, 3), centre=[round((g[2] + (refbox[2] - refbox[0]) / g[1] / 2) * sx), round((g[3] + (refbox[3] - refbox[1]) / g[1] / 2) * sx)], match=round(g[0], 2)))
        if len(keys) > 1:
            z = [k["zoom"] for k in keys]; c["zoom"] = round(float(np.median(z)), 3); c["framing"]["moving"] = bool(np.median(z[-3:]) / np.median(z[:3]) > 1.04 or np.median(z[-3:]) / np.median(z[:3]) < .96 or max(z) / min(z) > 1.08); c["framing"]["keys"] = keys

    def fine(c, x0, x1):
        """per frame x0..x1: how well this slice explains the sound and the picture"""
        R = raws[c["raw"]].a; o = int(round(c["offset"] * SR)); sv = []
        for f in range(x0, x1):
            u0, u1 = int(f * SR / FPS), int((f + 1) * SR / FPS); x = A[u0:u1]; y = R[max(0, u0 + o):max(0, u1 + o)]
            sv.append(0. if len(y) < len(x) or len(x) < 8 else max(0., float(x @ y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-4)) * loud[min(f, T - 1)])
        return np.array(sv), sims(c, c["box"], x0, x1)
    for u, w in zip(out, out[1:]):
        f0 = round(u["end"] * FPS); x0 = max(round(u["start"] * FPS) + 1, f0 - 10); x1 = min(round(w["end"] * FPS) - 1, f0 + 10)
        if x1 - x0 < 2: continue
        (sa, pa), (sb, pb) = fine(u, x0, x1), fine(w, x0, x1); cum = lambda v: np.concatenate([[0], np.cumsum(v)])
        g = cum(sa - sb) + .7 * cum(np.clip((pa - pb) * 1.5, -1, 1))                      # best split = where "A explains it better" peaks
        u["end"] = w["start"] = round((x0 + int(g.argmax())) / FPS, 4)
    out = [c for c in out if c["end"] - c["start"] > .02]; holes = []
    for c in out:                                  # frames inside a good slice that show something else (teleport flash, inserted shot)
        x0, x1 = round(c["start"] * FPS), min(round(c["end"] * FPS), T); v = sims(c, c["box"], x0, x1, 3)
        if not c["framing"] and np.median(v) > .75:
            bad = np.concatenate([[0], (v < min(.6, np.median(v) - .25)).astype(int), [0]]); e = np.flatnonzero(np.diff(bad))
            for h0, h1 in zip(e[::2], e[1::2]):
                if h1 - h0 >= 2: holes.append([round((x0 + h0) / FPS, 3), round((x0 + h1) / FPS, 3)])
        del c["box"]
    for i, c in enumerate(out):
        L = c["end"] - c["start"]; why = []
        if c["sound"] < .3 and c["picture"] < .8: why.append("neither sound nor picture is sure")
        elif c["picture"] < .6: why.append("picture does not match (effect, overlay or wrong place)")
        elif c["sound"] < .15 and L > .5: why.append("sound does not match (muted, covered or added)")
        if L < .3: why.append("very short")
        near = [x for x in out[max(0, i - 2):i + 3]]
        if len(near) >= 4 and all(0.05 < y["offset"] - x["offset"] < 3 for x, y in zip(near, near[1:])) and np.mean([x["end"] - x["start"] for x in near]) < .35: why.append("fast-forward?")
        c["flag"] = "; ".join(why)
    json.dump(dict(cuts=out, look_at=holes, picture_lag=lag / FPS, layout=how, raws=[str(x) for x in a.raw], raw_box=[round(v * raws[0].sx, 1) for v in rawbox], ref_scale=r), open(work / "cuts.json", "w", encoding="utf-8"), indent=1)
    if not a.quiet:
        print(f"layout: {how}; facecam {'used' if FMs is not None else 'not used'}; picture runs {lag / FPS:+.3f} s against the sound; {len(keep)} offsets tried; {time.time() - t0:.0f} s")
        if holes: print("LOOK AT (picture differs for a moment: hidden cut, flash or overlay): " + ", ".join(f"{a:.2f}-{b:.2f}" for a, b in holes))
        for c in out:
            f = c["framing"] or {}; mv = "moving " + " ".join("%.2f" % k["zoom"] for k in f["keys"]) + "  " if f.get("moving") else ""; fl = "<< " + c["flag"] if c["flag"] else ""
            print(f"{c['start']:7.3f}-{c['end']:7.3f}  raw{c['raw']} {c['start'] + c['offset']:8.3f}  off {c['offset']:8.3f}  sound {c['sound']:.2f} picture {c['picture']:.2f} zoom {c['zoom']:.2f}  {mv}{fl}")
    return out


if __name__ == "__main__": main()
