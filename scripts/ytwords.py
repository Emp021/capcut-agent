"""ytwords.py : YouTube's own captions of the stream, put on the edit's timeline. Used by words.py.
Measured on four reviewed Shorts (284 caption words): YouTube had 257 right, our speech recognition 243, the same on the finished reference 217;
it also holds up under shouting. Its clock is the stream's, the raw file starts some seconds earlier (2-10 s, at a keyframe), so the shift is
found by laying both word lists on each other and is only trusted when they really agree.
"""
import json, re
from pathlib import Path
import numpy as np
import ddcore as d

def vocabulary():
    """the settings' word list plus every name learned so far: the recognition then writes them right more often"""
    f = d.CORRECTIONS / "names.json"; n = list(json.loads(f.read_text(encoding="utf-8"))) if f.exists() else []; return ", ".join(filter(None, [(d.CFG.get("vocabulary") or "").rstrip(". "), *n[-40:]])) or None


def speech(name, threads=3):
    """the speech model from this PC's disk; it asks its website only when it was never downloaded (that question hung for a minute on a bad line)"""
    from faster_whisper import WhisperModel
    try: return WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads, local_files_only=True)
    except Exception: return WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads)


norm = lambda s: re.sub(r"[\W_]", "", s.lower())


def alike(a, b):
    """0..1, how much two written words can be the same spoken word (Ferris / Farex 0.55, fool / pull 0.5)"""
    import difflib
    if a == b: return 1.0
    if not a or not b: return 0.0
    k = lambda w: re.sub(r"(.)\1+", r"\1", w.replace("ph", "f").replace("ck", "k").replace("x", "ks").replace("z", "s").replace("y", "i")); return .9 * difflib.SequenceMatcher(None, k(a), k(b), False).ratio()


def match(text, breaks, H, reach=7):
    """which heard word belongs to which caption word: [index in H or None], [sure]. text = caption words, breaks = positions where a new caption starts.
    Looks at the whole line of words AND the time: repeated words ("Bob! Bob, what is this? What is this?") went to the wrong copy before, up to 2.8 s off."""
    N, M = len(text), len(H); A, B = [norm(x) for x in text], [norm(h["w"]) for h in H]
    if not N or not M: return [None] * N, [False] * N
    sim = np.array([[alike(a, b) for b in B] for a in A]); val = np.where(sim >= .999, 2.0, np.where(sim >= .5, 1.6 * sim - .2, -9.0)); s = np.array([h["s"] for h in H]); e = np.array([max(h["s"] + .1, min(h["e"], h["s"] + .8)) for h in H])
    val = np.where(val > 0, val * np.array([.75 if h.get("own") else 1 for h in H]), val); real = np.cumsum([0] + [not h.get("own") for h in H])      # a word only we heard, beside YouTube's, counts less and may be skipped
    best = np.full((N, M), -99.0); back = np.full((N, M, 2), -1); new = set(breaks)
    for i in range(N):
        for j in range(M):
            if val[i, j] < 0: continue
            b, w = -.3 * min(i, 6) - .06 * min(j, 10), (-1, -1)               # words left out at the start
            for i2 in range(max(0, i - reach), i):
                inside = not any(q in new for q in range(i2 + 1, i + 1))      # same caption: the words belong together
                for j2 in range(max(0, j - reach - 5), j):
                    if best[i2, j2] < -50: continue
                    gap = s[j] - e[j2]; c = best[i2, j2] - .3 * (i - i2 - 1) - .22 * float(real[j] - real[j2 + 1]) - (.8 * max(0, gap - .5) if inside else 0)
                    if c > b: b, w = c, (i2, j2)
            best[i, j] = b + val[i, j]; back[i, j] = w
    end = best - .3 * (N - 1 - np.arange(N))[:, None] - .06 * (M - 1 - np.arange(M))[None, :]; i, j = np.unravel_index(int(end.argmax()), end.shape); out, sure = [None] * N, [False] * N
    if end[i, j] < -50: return out, sure
    while i >= 0: out[i] = int(j); sure[i] = bool(sim[i, j] >= .999); i, j = back[i, j]
    return out, sure


def stream_words(job):
    """[(stream second, word)] or (None, reason)"""
    f = next((p / "job.json" for p in (Path(job), Path(job).parent) if (p / "job.json").exists()), Path(job) / "job.json")      # work/raw of an own cut lies one level deeper
    if not f.exists(): return None, "no job.json with the stream's link"
    import moments as M
    v = M.vid(json.loads(f.read_text(encoding="utf-8"))["stream"], False)
    if not v: return None, "the recording is not on YouTube, so there are no captions to take: our own listening is used"
    D = d.JOBS / "_streams" / v; D.mkdir(parents=True, exist_ok=True)
    try: _, W = M.get(v, D)
    except (SystemExit, Exception) as e: return None, f"YouTube gave nothing ({str(e)[:80]})"
    out = [(t + i * .12, q) for t, w in W for i, q in enumerate(w.replace(">>", " ").split()) if not q.startswith("[") or "__" in q]; return (out, "") if out else (None, "this stream has no captions yet")


def lay(J, heard, yt):
    """words on the timeline from YouTube, {raw: shift, agreeing words}; heard = our own words (dicts w, s, e, p)"""
    cuts = J["cuts"]; out, info = [], {}
    for r, raw in enumerate(J["raws"]):
        m = re.search(r"\d+", Path(raw).stem); mine = [c for c in cuts if c["raw"] == r]
        if not m or not mine: continue
        base = float(m.group(0)); lo, hi = base + min(c["start"] + c["offset"] for c in mine) - 20, base + max(c["end"] + c["offset"] for c in mine) + 20; near = [(t - base, w) for t, w in yt if lo < t < hi]
        A = [(norm(h["w"]), h["s"] + c["offset"]) for h in heard for c in mine if c["start"] - .02 <= h["s"] < c["end"] and len(norm(h["w"])) > 1]
        D = np.array([t - ta for a, ta in A for t, w in near if norm(w) == a and abs(t - ta) < 14])
        if len(D) < 4: info[Path(raw).name] = (None, len(D)); continue
        G = np.arange(-14, 14, .02); C = np.array([(np.abs(D - g) < .2).sum() for g in G]); k = float(G[C == C.max()].mean()); s = float(np.median(D[np.abs(D - k) < .25])); n = int(C.max())
        if n < max(4, .4 * len(A)): info[Path(raw).name] = (None, n); continue
        info[Path(raw).name] = (round(s, 2), n); near = [(t - s, w) for t, w in near]
        for c in mine:
            for i, (t, w) in enumerate(near):
                x = t - c["offset"]
                if c["start"] - .05 <= x < c["end"] - (.09 if J.get("own") else .02):
                    e = near[i + 1][0] - c["offset"] if i + 1 < len(near) else x + .4; x = max(x, c["start"]); out.append(dict(w=w, s=round(x, 2), e=round(max(x + .08, min(e, x + .7, c["end"])), 2), p=.9, yt=True))
    return sorted(out, key=lambda w: w["s"]), info


def unwritten(x, Y, sr=16000, least=.35):
    """[(from, to)] where somebody speaks and neither YouTube nor anybody wrote a word. YouTube leaves slurs out without a mark: in the Short that
    YouTube hardly showed, exactly that second was such a hole. x = the sound, Y = the written words with times on the same clock.
    Tested: found the slur; two harmless flags (a laugh, a "What?") in two minutes of four good Shorts."""
    n = int(.05 * sr); L = np.array([d.db(x[i:i + n]) for i in range(0, len(x) - n, n)]); T = np.arange(len(L)) * .05; W = [(w["s"], max(w["s"] + .12, min(w["e"], w["s"] + .18 + .07 * len(w["w"])))) for w in Y]
    near = np.array([any(s - .12 <= t <= e + .12 for s, e in W) for t in T], bool); talk = L[near] if near.any() else L
    if not len(L): return []
    on = (L > max(-42, np.quantile(talk, .3) - 6)) & ~near; out = []; i = 0

    def voice(a, b):                                       # share of 40 ms steps with the pitch of a human voice
        ok = tot = 0
        for q in range(int(a * sr), int(b * sr) - 640, 320):
            y = x[q:q + 640] - x[q:q + 640].mean(); e = float(y @ y)
            if e > 1e-4: c = np.correlate(y, y, "full")[639:] / e; tot += 1; ok += c[sr // 380:sr // 80].max() > .45
        return ok / max(1, tot)
    while i < len(on):
        if not on[i]: i += 1; continue
        j, miss = i, 0
        while j + 1 < len(on) and miss < 3: j += 1; miss = 0 if on[j] else miss + 1
        j -= miss; a, b = float(T[i]), float(T[j] + .05)
        if b - a >= least and on[i:j + 1].mean() > .6 and voice(a, b) > .5: out.append((round(a, 2), round(b, 2)))
        i = j + 1
    return out


def merge(Y, H):
    """YouTube first; our own words fill the places where YouTube has nothing"""
    return sorted(Y + [dict(h, own=True) for h in H if all(abs(h["s"] - y["s"]) > .3 and not (y["s"] <= h["s"] < y["e"] - .05) for y in Y)], key=lambda w: w["s"])
