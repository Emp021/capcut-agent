"""sounds.py <ref> <workdir with cuts.json> [--no-shazam] : what the editor ADDED: songs first, then effects -> sounds.json
Order matters (every step makes the next one easier):
 1 take the stream's own sound out of the reference (added.wav)      2 match every library song, also quiet or restarted
 3 ask Shazam for the stretches no library song explains (time-limited; loudness-raised copy, plain copy, full mix)
 4 take the songs out (left.wav)                                     5 match every library effect in what is left
 6 list loud hits that NOTHING explains, so a missing sound is reported instead of forgotten.
Verdicts: "sure" can be placed as is; "check" needs a flash/cut/label on that frame or your ears; "unknown" = tell the user.
"""
import argparse, asyncio, concurrent.futures as cf, json, os, tempfile, time
from pathlib import Path
import numpy as np
import ddcore as d

SR, SM = 8000, 4000
NOISY = ("riser", "rising", "woosh", "swoosh", "rizz", "glitch", "signal", "oof voice")       # noise-like or very short: false hits below 0.55 (user review; "oof" 0.44 on a ping)


def best_lag(x, s, at, reach):
    """x (block) against s around sample `at`, +-reach: (r, gain, start in s); works with s shorter than needed"""
    a0 = max(0, at - reach); seg = s[a0:at + reach + len(x)]
    if len(seg) < len(x) + 1: return 0.0, 0.0, at
    c = d.xcorr(seg, x); i = int(np.abs(c).argmax()); y = seg[i:i + len(x)]; return float(c[i]), float(x @ y / (y @ y + 1e-9)), a0 + i


def take_out_stream(A, raws, cuts):
    out = A.copy()
    for c in cuts:
        a, b = int(c["start"] * SR), min(int(c["end"] * SR), len(A)); R = raws[c["raw"]]; o = int(round(c["offset"] * SR))
        for s in range(a, b, SR // 2):
            e = min(s + SR // 2, b); x = A[s:e]
            if e - s < 200: continue
            r, g, at = best_lag(x, R, s + o, 40)
            if r > .12: out[s:e] = x - min(g, 1.6) * R[at:at + e - s]
    return out


def find_songs(X, songs, W=3.0, hop=1.0):
    """most likely (song, offset) for every second of X: [{song, start, end, offset, r}] with offset = song time - ref time"""
    x4 = X[:len(X) // 2 * 2].reshape(-1, 2).mean(1); m = int(W * SM); ts = np.arange(0, max(.01, len(x4) / SM - W + .01), hop); win = [x4[int(t * SM):int(t * SM) + m] for t in ts]
    if not win: return []

    def one(kv):
        k, s = kv; s4 = s[:len(s) // 2 * 2].reshape(-1, 2).mean(1).astype(np.float32); n = 1 << int(np.ceil(np.log2(len(s4) + m))); F = np.fft.rfft(s4, n); L = len(s4) - m + 1; got = []
        if L < 2: return got
        cs = np.concatenate([[0], np.cumsum(s4.astype(np.float64) ** 2)]); E = np.maximum(cs[m:] - cs[:-m], 0).astype(np.float32); E = np.maximum(E, E.max() * 1e-3)
        for i, q in enumerate(win):
            e = float(q @ q)
            if e < 1e-7 * m: continue
            c = np.fft.irfft(F * np.conj(np.fft.rfft(q, n)), n)[:L] / np.sqrt(E * e)
            for j, r in d.peaks(np.abs(c), 8, SM // 10): got.append((i, k, j / SM - ts[i], r))
        return got
    with cf.ThreadPoolExecutor(3) as ex: hits = [h for g in ex.map(one, songs.items()) for h in g]
    groups = {}                                      # (song, offset) -> support; true matches repeat the same offset
    for i, k, o, r in sorted(hits, key=lambda h: -h[3]):
        g = next((q for q in groups if q[0] == k and abs(q[1] - o) < .03), None) or (k, o); groups.setdefault(g, {}); groups[g][i] = max(r, groups[g].get(i, 0))
    ok = [g for g, v in groups.items() if (len(v) >= 2 and max(v.values()) > .16) or max(v.values()) > .5]; per = {}
    for g in sorted(ok, key=lambda g: -sum(x * x for x in groups[g].values())): per.setdefault(g[0], []).append(g)
    cand = [g for v in per.values() for g in v[:40 if max(max(groups[z].values()) for z in v[:5]) > .4 else 8]]
    if not cand: return []
    S = np.zeros((len(win), len(cand) + 1), np.float32); S[:, 0] = .12; s4 = {k: songs[k][:len(songs[k]) // 2 * 2].reshape(-1, 2).mean(1) for k in per}

    def fit(g):                                      # how well EVERY window fits this placement, so a looping song stays on one line
        k, o = g; v = np.zeros(len(win), np.float32)
        for i, t in enumerate(ts):
            at = int(round((t + o) * SM))
            if -SM <= at < len(s4[k]): v[i] = abs(best_lag(win[i], s4[k], max(0, at), 120)[0])
        return v
    with cf.ThreadPoolExecutor(3) as ex:
        for q, v in enumerate(ex.map(fit, cand)): S[:, q + 1] = v
    S[:, 1:] += np.array([.06 if -len(X) / SR < o < .4 else 0 for _, o in cand], np.float32) * (S[:, 1:] > .08)      # a song that starts inside the video is far likelier than a chance spot deep in it
    from findcuts import viterbi
    p = viterbi(S, .32); out = []; e = [0] + [i for i in range(1, len(p)) if p[i] != p[i - 1]] + [len(p)]
    for a, b in zip(e, e[1:]):
        if p[a]: k, o = cand[p[a] - 1]; out.append(dict(song=k, start=float(ts[a]), end=float(min(ts[b - 1] + W, len(X) / SR)), offset=o, r=float(np.median(S[a:b, p[a]]))))
    return out


def polish(X, songs, found):
    """exact position, gain, true start/end (0.25 s steps) of every placement; returns placements and X without the songs"""
    left = X.copy(); T = len(X) / SR; B = .25; nb = int(T / B)
    for f in found:
        s = songs[f["song"]]; tune = []
        for t in np.arange(f["start"], max(f["start"] + .1, f["end"] - 2), 1.0):
            r, g, at = best_lag(X[int(t * SR):int((t + 2) * SR)], s, max(0, int((t + f["offset"]) * SR)), 400)
            if abs(r) > .1: tune.append((abs(r), at / SR - t))
        if not tune: f["r_best"] = 0; f["fit"] = np.zeros(nb); continue
        f["offset"] = round(float(np.median([o for _, o in sorted(tune)[-max(3, len(tune) // 2):]])), 4); f["r_best"] = round(max(t[0] for t in tune), 2); fit = np.zeros(nb); gn = np.zeros(nb)
        for b in range(max(0, int((f["start"] - 3) / B)), min(nb, int((f["end"] + 3) / B))):
            t = b * B; at = int(round((t + f["offset"]) * SR))
            if at >= -int(.05 * SR): r, g, _ = best_lag(X[int(t * SR):int((t + .5) * SR)], s, max(0, at), 60); fit[b], gn[b] = abs(r), abs(g)
        f["fit"], f["gn"] = fit, gn
    found = [f for f in found if f["r_best"] > .16]
    for n, f in enumerate(found):                    # own blocks = where it fits and no neighbour fits better
        own = f["fit"] > .2; mid = (f["start"] + f["end"]) / 2 / B
        for m, h in enumerate(found):
            if m != n: idx = np.arange(nb); own &= ~((h["fit"] > f["fit"] + (.03 if m > n else -.03)) & (idx * B >= h["start"] - 3) & (idx * B <= h["end"] + 3))
        k = np.flatnonzero(own)
        if not len(k): f["gain"] = None; continue
        part = np.split(k, np.flatnonzero(np.diff(k) > 24) + 1); big = max(map(len, part)); part = [q for q in part if len(q) >= max(3, big * .15)] or [k]; best = np.concatenate(part); f["start"], f["end"] = round(best[0] * B, 2), round(min(T, best[-1] * B + .5), 2); w = sorted(best, key=lambda b: -f["fit"][b])[:max(4, len(best) // 2)]; w = [b for b in best if f["fit"][b] > .3] or w; wt = f["fit"][w] ** 2; f["gain"] = round(float((f["gn"][w] * wt).sum() / wt.sum()), 3); f["gain_range"] = [round(float(np.quantile(f["gn"][w], q)), 3) for q in (.15, .85)]
    keep = sorted((f for f in found if f.get("gain")), key=lambda f: f["start"])
    keep = [f for f in keep if f["end"] - f["start"] >= 1 and (f["r_best"] >= .4 or f["end"] - f["start"] >= 1.5)]
    for n, f in enumerate(keep):                     # a song that begins near its own start began AT its start (quiet intros hide the first second)
        z = -f["offset"]
        if 0 < f["start"] - z < 1.6 and z >= (keep[n - 1]["end"] - .6 if n else 0) and z >= 0: f["start"] = round(z, 3)
        elif abs(z) < .4 and f["start"] < 1.6: f["start"] = 0.0
    for f, h in zip(keep, keep[1:]):
        if f["end"] > h["start"]: f["end"] = h["start"]
    keep = [f for f in keep if f["end"] - f["start"] >= (1 if f["r_best"] >= .4 else 2) and f["r_best"] >= .24]
    for f in keep:
        s = songs[f["song"]]; a, b = int(f["start"] * SR), int(f["end"] * SR)
        for q in range(a, b, SR // 2):
            x = left[q:min(q + SR // 2, b)]
            if len(x) < 400: continue
            r, g, at = best_lag(x, s, max(0, int(round(q + f["offset"] * SR))), 60)
            if abs(r) > .1: left[q:q + len(x)] = x - g * s[at:at + len(x)]
        f["song_time_at_start"] = round(max(0, f["start"] + f["offset"]), 3); f["verdict"] = "sure" if f["r_best"] >= .4 and f["end"] - f["start"] >= 3 else "check"
        for z in ("fit", "gn", "r"): f.pop(z, None)
    return keep, left


def find_effects(X, fx, limit=40):
    """matching pursuit: strongest library effect first, take it out, look again"""
    X = X.copy(); out = []; tm = {}
    for k, s in fx.items():
        on = int(np.argmax(np.abs(s) > np.abs(s).max() * .1)); q = s[max(0, on - 16):on + int(.8 * SR)]
        if len(q) >= int(.05 * SR): tm[k] = (max(0, on - 16), q)
        if len(s) > 1.5 * SR:                        # long files hold several hits (Suspense: second sting at 2.13 s)
            e = np.sqrt(np.convolve(s * s, np.ones(400) / 400, "same")); j = [i for i in range(int(.6 * SR) + on, len(s) - SR // 2, 400) if e[i + 400] > 3 * e[max(0, i - 800):i].mean() + 1e-4 and e[i + 400] > .25 * e.max()]
            for i in j[:1]: tm[k + "\n2"] = (i, s[i:i + int(.8 * SR)])

    def full(k): return np.abs(d.xcorr(X, tm[k][1], 2e-2)).astype(np.float32)
    with cf.ThreadPoolExecutor(3) as ex: C = dict(zip(tm, ex.map(full, tm)))
    for _ in range(limit):
        if not C: break                                  # no effect files in the library
        top = {k: float(c.max()) for k, c in C.items()}; k = max(top, key=lambda z: top[z] - (.1 if any(n in z.lower() for n in NOISY) else 0)); r = top[k]; i = int(C[k].argmax())
        if r < .36: break
        st, q = tm[k]; x = X[i:i + len(q)]; g = float(x @ q / (q @ q)); nm = k.split("\n")[0]; need = .62 if any(n in nm.lower() for n in NOISY) else .58
        if not any(o["file"] == nm and abs(o["at"] - i / SR) < .25 for o in out): out.append(dict(at=round(i / SR, 3), file=nm, src=round(st / SR, 3), r=round(r, 2), gain=round(abs(g), 2), verdict="sure" if r >= need else "check" if r >= (.55 if need > .6 else .42) else "weak"))
        C[k][max(0, i - 400):i + 400] = 0; s = fx[nm]; e = min(len(s) - st, len(X) - i); X[i:i + e] -= g * s[st:st + e]
        for z, (_, w) in tm.items():                 # only the changed stretch needs a new look
            a, b = max(0, i - len(w)), min(len(X), i + e + len(w)); c = np.abs(d.xcorr(X[a:b], w, 2e-2))
            if b - a > len(w): was = C[z][a:a + len(c)]; C[z][a:a + len(c)] = np.where(was == 0, 0, np.minimum(c, np.maximum(was, .5)))
    out.sort(key=lambda h: h["at"]); return out, X


def hits_left(X, ref, known):
    """sudden loud moments no song or effect explains"""
    n = SR // 50; e = np.array([d.db(X[i:i + n]) for i in range(0, len(X) - n, n)]); rf = np.array([d.db(ref[i:i + n]) for i in range(0, len(ref) - n, n)])[:len(e)]; out = []
    for i in range(3, len(e) - 8):
        if e[i:i + 5].mean() > -34 and e[i:i + 5].mean() - np.median(e[max(0, i - 12):i - 1]) > 12 and e[i:i + 5].mean() > rf[i:i + 5].mean() - 7:
            t = i * n / SR
            if (not out or t - out[-1] > .5) and all(abs(t - k) > .12 for k in known): out.append(round(t, 2))
    return out


async def shazam(jobs, cache, gap=4.0, per=15):
    """one request at a time, `gap` s apart, no automatic retries; stops at the first refusal (HTTP 429 = too many requests,
    the service wants a break of some minutes to hours). Answers are kept in `cache`, so a later run only asks what is missing."""
    import logging, aiohttp
    from aiohttp_retry import ExponentialRetry
    from shazamio import Shazam, HTTPClient
    logging.getLogger("asyncio").setLevel(logging.CRITICAL); seen = []

    class Once(ExponentialRetry):
        def __init__(self): super().__init__(attempts=1)
    ask = aiohttp.ClientSession._request

    async def watched(self, *a, **k): r = await ask(self, *a, **k); seen.append(r.status); return r
    aiohttp.ClientSession._request = watched; http = HTTPClient(retry_options=Once()); sh = Shazam(http_client=http); state = "complete"
    try:
        for n, (key, p) in enumerate(jobs):
            if key in cache: continue
            seen.clear()
            try:
                r = await asyncio.wait_for(sh.recognize(str(p)), per); tr = r.get("track"); cache[key] = dict(title=f"{tr['title']} - {tr['subtitle']}", at=(r.get("matches") or [{}])[0].get("offset")) if tr else None
            except Exception as e:
                state = "refused (too many requests)" if 429 in seen else f"failed ({type(e).__name__})"
                if 429 in seen or n == 0: break
            if 429 in seen: cache.pop(key, None); state = "refused (too many requests)"; break
            await asyncio.sleep(gap)
    finally:
        aiohttp.ClientSession._request = ask; await http.close()
    return state


def ask_shazam(added, A, gaps, W, most=10):
    """few, well chosen questions: the loudest stretches of every gap, raised in level; the plain mix only for the first ones"""
    tmp = Path(tempfile.mkdtemp(prefix="ddshz_")); f = W / "shazam.json"; cache = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}; jobs = []; per = max(2, most // max(1, len(gaps)))
    for a, b in gaps:
        ts = np.arange(max(0, a - 1), max(a, b - 6) + .01, 3.0); ts = sorted(ts, key=lambda t: -d.db(added[int(t * SR):int((t + 9) * SR)]))[:per]
        for n, t in enumerate(ts):
            for lab, X in (("added", added),) + ((("mix", A),) if n == 0 else ()):
                x = X[int(t * SR):int((t + 9) * SR)]
                if len(x) < 4 * SR: continue
                y = x / (np.sqrt(np.mean(x * x)) + 1e-6) * .12; p = tmp / f"{lab}{t:.1f}.wav"; d.write_wav(p, np.repeat(np.tanh(y), 2), SR * 2); jobs.append((f"{lab}@{t:.1f}", p))
    jobs = jobs[:most]; state = asyncio.run(shazam(jobs, cache)); f.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8"); names = {}
    for key, _ in jobs:
        if cache.get(key): lab, t = key.split("@"); o = cache[key]["at"]; names.setdefault(cache[key]["title"], []).append(dict(ref=float(t), heard_in=lab, song_at_ref0=round(o - float(t), 2) if o is not None else None))
    for _, p in jobs: p.unlink(missing_ok=True)
    try: tmp.rmdir()
    except OSError: pass
    return dict(sorted(names.items(), key=lambda kv: -len(kv[1]))), dict(asked=len(jobs), answered=sum(k in cache for k, _ in jobs), state=state)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("work"); ap.add_argument("--no-shazam", action="store_true"); a = ap.parse_args(); t0 = time.time(); W = Path(a.work)
    J = json.loads((W / "cuts.json").read_text(encoding="utf-8")); A = d.audio(a.ref, SR); T = len(A) / SR
    with cf.ThreadPoolExecutor(3) as ex: raws = list(ex.map(lambda r: d.audio(r, SR), J["raws"]))
    added = take_out_stream(A, raws, J["cuts"]); d.write_wav(W / "added.wav", added, SR); lib = d.lib_audio(SR); songs = {k: v for k, v in lib.items() if len(v) > 25 * SR}; fx = {k: v for k, v in lib.items() if len(v) <= 25 * SR}
    found, left = polish(added, songs, find_songs(added, songs)); d.write_wav(W / "left.wav", left, SR)
    gaps, t = [], 0.0
    for f in sorted((f for f in found if f["verdict"] == "sure"), key=lambda f: f["start"]) + [dict(start=T, end=T)]:
        if f["start"] - t > 3: gaps.append((round(t, 2), round(f["start"], 2)))
        t = max(t, f["end"])
    names, asked = ({}, dict(asked=0, answered=0, state='not asked')) if a.no_shazam or not gaps else ask_shazam(added, A, gaps, W)
    effects, rest = find_effects(left, fx)
    for e in effects:                                # the stream itself played it at that moment? then it is already in the voice track
        c = next((c for c in J["cuts"] if c["start"] <= e["at"] < c["end"]), None)
        if c:
            s = fx[e["file"]]; st = int(e["src"] * SR); q = s[st:st + int(.6 * SR)]; R = raws[c["raw"]]; at = int((e["at"] + c["offset"]) * SR); r, _, _ = best_lag(q, R, at, 800) if at > 0 else (0, 0, 0)
            if abs(r) > max(.3, .8 * e["r"]): e["verdict"] = "stream"
    unk = hits_left(rest, A, [e["at"] for e in effects if e["verdict"] != "weak"])
    lvl = {f"{g[0]}-{g[1]}": round(d.db(added[int(g[0] * SR):int(g[1] * SR)]) - d.db(A[int(g[0] * SR):int(g[1] * SR)]), 1) for g in gaps}
    out = dict(songs=found, gaps_without_song=gaps, gap_level_vs_mix_db=lvl, shazam=names, shazam_requests=asked, effects=effects, unexplained_hits=unk); (W / "sounds.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"SONGS ({time.time() - t0:.0f} s)")
    for f in found: print(f"  {f['start']:6.2f}-{f['end']:6.2f}  song time {f['song_time_at_start']:7.3f}  gain {f['gain']} ({f['gain_range'][0]}-{f['gain_range'][1]})  r {f['r_best']}  {f['verdict']}  {f['song'][:60]}")
    if gaps: print("  no library song in:", ", ".join(f"{x}-{y} (added sound {lvl[f'{x}-{y}']:+.0f} dB vs mix)" for x, y in gaps)); print("  Shazam:" if asked["answered"] == asked["asked"] else "  SHAZAM NOT FINISHED (run sounds.py again later before saying there is no music):", {k: [v["ref"] for v in x] for k, x in names.items()} or "nothing", asked)
    print("EFFECTS"); [print(f"  {e['at']:7.3f}  r {e['r']:.2f}  gain {e['gain']:.2f}  src {e['src']:.3f}  {e['verdict']:5s}  {e['file'][:60]}") for e in effects if e["verdict"] not in ("weak", "stream")]
    print("  already in the stream (do not add):", ", ".join(f"{e['at']:.2f} {e['file'][:20]}" for e in effects if e["verdict"] == "stream") or "none")
    print("  weak (ignore unless a flash or label sits there):", ", ".join(f"{e['at']:.2f} {e['file'][:16]}" for e in effects if e["verdict"] == "weak") or "none"); print("UNEXPLAINED loud hits:", unk or "none")
    try:
        import sfxbank; sfxbank.say(sfxbank.scan(W))
    except Exception as e: print(f"  sound bank skipped ({type(e).__name__}: {e})")


if __name__ == "__main__": main()
