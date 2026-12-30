"""owncut.py : a Short of our own from a stream part, without a reference video.
  plan <job>              the whole raw part as numbered lines (words, pauses, laughter, loud moments, risky words) -> work/PLAN.md
  cut <job> "<choice>"    the chosen lines, in the chosen order, as a cut map -> work/cuts.json + words.json (seconds; try several)
  cut ... --final         the same, then exact word times and the slur check; after that kit.py works as always
Choice, separated by commas:  4-9        lines 4 to 9            6+1.5      line 6 and 1.5 s after it (a reaction, something to see)
                              14         one line                @41.2-43   seconds 41.2 to 43 of the raw (only picture, or a spot no line has)
The first item is the opening: a payoff put in front ("17, 1-9, 12-17") is allowed, the line may come again in its place.
Pauses inside the choice are shortened by themselves; edges are laid into the quietest spot next to the word, never into a word.
Pace measured on six Shorts the user approved: 20-40 s, 5-10 pieces of 2-3 s, first word within 0.8 s, the end right after the last word,
at most 2-4 pauses over half a second, and those show something.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
import numpy as np
import ddcore as d
from risk import scan, shown

SR, HOP = 16000, 160                                      # loudness in 10 ms steps
PAUSE, KEEP = .55, .22                                    # a pause longer than PAUSE is cut down to KEEP


def raws_of(J):
    r = sorted(f for f in J.iterdir() if f.suffix in (".webm", ".mp4", ".mkv") and f.name.startswith("raw") and not f.stem.endswith("_audio")); part = lambda f: (re.search(r"\d+", f.stem) or [f.stem])[0]
    fixed = {part(f) for f in r if f.stem.startswith("rawfix") or f.stem.endswith("_fixed")}; return [f for f in r if f.stem.startswith("rawfix") or f.stem.endswith("_fixed") or part(f) not in fixed]


def loudness(raw):
    x = d.audio(raw, SR, 120); n = len(x) // HOP; return 10 * np.log10(np.square(x[:n * HOP].reshape(n, HOP)).mean(1) + 1e-10)


def plan(J):
    W = J / "work"; R = W / "raw"; R.mkdir(parents=True, exist_ok=True); raws = raws_of(J)
    if not raws: sys.exit(f"no raw_*.webm in {J}")
    cuts, t = [], 0.0
    for i, r in enumerate(raws): T = d.probe(r)["duration"]; cuts.append(dict(start=t, end=t + T, offset=-t, raw=i)); t += T
    (R / "cuts.json").write_text(json.dumps(dict(cuts=cuts, raws=[str(r) for r in raws])), encoding="utf-8")
    if not (R / "words.json").exists() or (R / "words.json").stat().st_mtime < max(r.stat().st_mtime for r in raws):
        if not from_youtube(J, R, cuts, raws):
            print("no captions from YouTube for this part: listening to all of it, about as long as the part itself", flush=True)
            r = subprocess.run([d.PY, "-X", "utf8", Path(__file__).with_name("words.py"), R], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
            if r.returncode: sys.exit("words failed: " + r.stderr[-500:])
    H = [dict(w, raw=next(c["raw"] for c in cuts if c["start"] <= w["s"] < c["end"])) for w in json.loads((R / "words.json").read_text(encoding="utf-8")) if w["s"] < t]
    for w in H: o = cuts[w["raw"]]["offset"]; w["s"], w["e"] = round(w["s"] + o, 2), round(w["e"] + o, 2)
    E = [loudness(r) for r in raws]; lines = []; tags = laughs(J, raws, H)
    for w in H:
        p = lines[-1] if lines else None; last = p["words"][-1] if p else None
        if not p or p["raw"] != w["raw"] or w["s"] - last["e"] > .45 or (re.search(r"[.?!]$", last["w"]) and (len(p["words"]) > 2 or w["s"] - last["e"] > .15)) or len(p["words"]) >= 14: lines.append(dict(raw=w["raw"], words=[w]))
        else: p["words"].append(w)
    for q, l in enumerate(lines):
        e = E[l["raw"]]; nxt = lines[q + 1]["words"][0]["s"] if q + 1 < len(lines) and lines[q + 1]["raw"] == l["raw"] else len(e) / 100; prv = lines[q - 1]["words"][-1]["s"] + .1 if q and lines[q - 1]["raw"] == l["raw"] else 0
        l["s"], l["e"] = edges(e, l["words"], prv, nxt); l["text"] = " ".join(w["w"] for w in l["words"]); l["loud"] = float(np.quantile(e[int(l["s"] * 100):int(l["e"] * 100) + 1], .8))
    import ytwords
    holes = [(r, a, b) for r in range(len(raws)) for a, b in ytwords.unwritten(d.audio(raws[r], SR), [w for w in H if w["raw"] == r])]      # speech nobody wrote down: a slur looks like this
    dark = [d.picture_from(r) for r in raws]; who = speakers(raws, lines)
    mid = float(np.median([l["loud"] for l in lines])) if lines else -30; out = [f"# {J.name}: {sum(c['end'] - c['start'] for c in cuts):.0f} s of stream, {len(lines)} lines", "seconds are seconds of the raw file", ""]
    for i, l in enumerate(lines, 1):
        a = lines[i - 2]["e"] if i > 1 and lines[i - 2]["raw"] == l["raw"] else 0; gap = l["s"] - a
        if gap > .8:
            e = E[l["raw"]][int(a * 100):int(l["s"] * 100)]; n = [g for r, g_t, g in tags if r == l["raw"] and a - .3 <= g_t <= l["s"]]; busy = float(np.quantile(e, .8)) > mid - 5 if len(e) else False
            out.append(f"      ... {gap:.1f} s without words" + (f", {', '.join(n)}" if n else "") + (", LOUD: listen, look" if busy else ""))
        bad = {(k, shown(w)) for k, w in scan(l["text"])}; txt = " ".join(shown(w["w"]) if any(k == "stop" for k, _ in scan(w["w"])) else w["w"] for w in l["words"])
        if l["s"] < dark[l["raw"]] - .04: out.append(f"{i:3d}  -- no picture yet, cannot be used (the picture starts at {dark[l['raw']]:.1f} s): {txt[:60]}"); continue
        out.append(f"{i:3d}  {'r' + str(l['raw']) + ' ' if len(raws) > 1 else ''}{l['s']:6.2f}-{l['e']:6.2f}  {l['e'] - l['s']:4.1f} s  {who[i - 1]:5s} {'!' if l['loud'] > mid + 5 else ' '} {txt}" + (f"   << {', '.join(f'{w} ({k})' for k, w in sorted(bad))}" if bad else "") + "".join(f"   << !! SPEECH NOBODY WROTE DOWN at {a:.1f}-{b:.1f}: listen before using this line" for r, a, b in holes if r == l["raw"] and a < l["e"] and b > l["s"]))
    out += ["", "! = clearly louder than usual.  HIM = most likely the streamer, other = a player in the game, ? = cannot be told. It is a guess from left and right sound: before a line carries the story, check in the picture who says it and who does it.  Next: owncut.py cut <job> \"<choice>\""]; (W / "PLAN.md").write_text("\n".join(out), encoding="utf-8"); (R / "lines.json").write_text(json.dumps(dict(raws=[str(r) for r in raws], lines=lines), ensure_ascii=False), encoding="utf-8"); print("\n".join(out))


def from_youtube(J, R, cuts, raws, most=30):
    """words of the whole raw from YouTube's captions; we listen only to `most` seconds of each raw to line the two clocks up"""
    import ytwords
    yt, why = ytwords.stream_words(J)
    if not yt: print("YouTube's captions:", why); return False
    model = ytwords.speech("small.en" if (d.CFG.get("language") or "en") == "en" else "small"); heard = []
    for c, r in zip(cuts, raws):
        x = d.audio(r, SR); T = len(x) / SR; n = int(most * SR); e = np.convolve(np.clip(20 * np.log10(np.abs(x[::1600]) + 1e-4), -50, -10) + 50, np.ones(max(1, min(most * 10, len(x) // 1600))), "valid"); a = int(e.argmax()) * 1600 if T > most else 0      # the stretch with most sound
        for s in model.transcribe(x[a:a + n], temperature=0.0, beam_size=3, word_timestamps=True, condition_on_previous_text=False, language=d.CFG.get("language") or "en", initial_prompt=ytwords.vocabulary())[0]: heard += [dict(w=w.word.strip(), s=w.start + a / SR + c["start"], e=w.end + a / SR + c["start"], p=w.probability) for w in s.words or []]
    Y, info = ytwords.lay(dict(cuts=cuts, raws=[str(r) for r in raws]), heard, yt); print("lined up with YouTube's captions:", info)
    if len(info) < len(raws) or any(v[0] is None for v in info.values()): return False
    (R / "words.json").write_text(json.dumps([dict(w, cut=False) for w in Y], ensure_ascii=False), encoding="utf-8"); return True


def speakers(raws, lines):
    """a guess for every line. The streamer's microphone is loud and exactly in the middle; players inside the game are quieter and off to a side
    (measured 2026-12-30). "HIM" = most likely the streamer, "other" = a player, "?" = cannot be told: look who has the speaker icon in the picture"""
    X = {}
    for r in {l["raw"] for l in lines}:
        b = d.run([d.FF, "-v", "error", "-i", raws[r], "-vn", "-af", "highpass=f=150,lowpass=f=4000", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]).stdout; X[r] = np.frombuffer(b[:len(b) // 8 * 8], np.float32).reshape(-1, 2)
    lv = lambda x: 10 * np.log10(float(np.mean(np.square(x, dtype=np.float64))) + 1e-12); M = []
    for l in lines: q = X[l["raw"]][int(l["s"] * SR):int(l["e"] * SR)]; m = lv(q.mean(1)) if len(q) > 100 else -90; M.append((m, lv((q[:, 0] - q[:, 1]) / 2) - m if len(q) > 100 else 0))
    if not M or np.median([s for _, s in M]) < -45: return ["?"] * len(lines)      # a mono recording says nothing about sides
    top = float(np.quantile([m for m, _ in M], .9)); return ["HIM" if s < -18 and m > top - 8 else "other" if s > -14 else "?" for m, s in M]


def laughs(J, raws, H):
    """[(raw, second, tag)] from YouTube's captions, moved onto the raw clock with the words both lists share"""
    try:
        import moments as M
        v = M.vid(json.loads((J / "job.json").read_text(encoding="utf-8"))["stream"], False)
        if not v: return []
        D = d.JOBS / "_streams" / v
        if not (D / "s.info.json").exists(): return []
        _, Y = M.get(v, D); out = []
        for i, r in enumerate(raws):
            m = re.search(r"\d+", r.stem); base = float(m.group(0)); A = [(re.sub(r"\W", "", w["w"].lower()), w["s"]) for w in H if w["raw"] == i and len(w["w"]) > 3]; T = d.probe(r)["duration"]; near = [(t - base, x) for t, x in Y if base - 20 < t < base + T + 20]
            D2 = np.array([t - s for a, s in A for t, x in near if re.sub(r"\W", "", x.lower()) == a and abs(t - s) < 14])
            if len(D2) < 4: continue
            G = np.arange(-14, 14, .05); s = float(G[np.argmax([(np.abs(D2 - g) < .2).sum() for g in G])]); out += [(i, t - s, x.strip("[] ")) for t, x in near if x.startswith("[") and x.strip("[] ") in M.TAGS]
        return out
    except Exception as e: print(f"(laughter marks left out: {type(e).__name__})"); return []


def edges(e, words, lo, hi):
    """true start and end of a spoken line from the loudness; the recognition's end times are guesses"""
    s, z = words[0]["s"], max(words[-1]["s"] + .12, min(words[-1]["e"], words[-1]["s"] + .7)); at = lambda t: int(max(0, min(len(e) - 1, t * 100))); a, b = max(lo, s - .25), min(hi - .02, words[-1]["s"] + 1.1)
    floor = float(np.quantile(e[at(s - 1.5):at(z + 1.5) + 1], .1)); top = float(np.quantile(e[at(s):at(z) + 1], .85)); limit = floor + .35 * (top - floor); i = at(z)
    while i < at(b) and e[i:i + 6].max() > limit: i += 1                         # the word rings on
    j = at(s)
    while j > at(a) and e[max(0, j - 4):j + 1].max() > limit: j -= 1
    return round(max(a, j / 100 - .04), 2), round(max(words[-1]["s"] + .1, min(max(z, i / 100 + .06), hi - .02)), 2)


def quiet(e, t, lo, hi):
    """quietest 30 ms spot near t, inside lo..hi"""
    a, b = int(max(0, lo) * 100), int(min(len(e) / 100, hi) * 100)
    if b - a < 3: return t
    x = np.convolve(e[a:b + 1], np.ones(3) / 3, "same"); k = np.arange(a, b + 1) / 100; return float(k[int((x + 14 * np.abs(k - t)).argmin())])


def choose(text, L, raws):
    """[(raw, from, to, last line or None)]"""
    out = []
    for item in filter(None, (x.strip() for x in text.split(","))):
        m = re.fullmatch(r"(?:r(\d+))?@([\d.]+)-([\d.]+)", item)
        if m:
            a, b = float(m[2]), float(m[3])
            if b <= a: sys.exit(f"'{item}' ends before it starts")
            out.append((int(m[1] or 0), a, b, None)); continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?(?:\+([\d.]+))?", item)
        if not m: sys.exit(f"'{item}' is not understood; see the top of owncut.py")
        a, b = int(m[1]), int(m[2] or m[1])
        if not 1 <= a <= b <= len(L): sys.exit(f"'{item}': there are lines 1 to {len(L)}")
        for i in range(a, b + 1): l = L[i - 1]; out.append((l["raw"], l["s"], l["e"] + (float(m[3]) if m[3] and i == b else 0), i))
    return out


WEAK = {"so", "and", "but", "then", "also", "because", "cause", "however", "anyway", "or", "um", "uh", "well", "basically"}
WHO = {"he", "she", "they", "him", "her", "them", "his", "their", "it", "he's", "she's", "they're", "it's"}


def opening(H, cuts):
    """what makes the first spoken sentence weak for somebody who sees this Short with no idea what came before"""
    if not H: return []
    bare = lambda w: re.sub(r"[^a-z']", "", w["w"].lower().replace("\u2019", "'")); ends = [c["end"] for c in cuts]; S = [H[0]]
    for a, b in zip(H, H[1:]):                            # one sentence: to its full stop, a pause, or the cut to another moment
        if re.search(r"[.?!]$", a["w"]) or b["s"] - a["e"] > .45 or any(a["s"] < t <= b["s"] + .02 for t in ends): break
        S.append(b)
    import ytwords
    out, said, long = [], " ".join(w["w"] for w in S), S[-1]["e"] - S[0]["s"]; known = {x.lower() for x in re.findall(r"\b[A-Z][a-z]+", ytwords.vocabulary() or "")}; named = lambda i, x: bare(x) in known or i and x["w"][:1].isupper() and bare(x) not in ("i", "i'm", "i'll", "i've", "i'd")
    if bare(S[0]) in WEAK: out.append(f"opening: starts with \"{S[0]['w']}\", as if something came before: start one word later or on another line")
    for i, w in enumerate(S):
        if bare(w) in WHO:
            if not any(named(k, x) for k, x in enumerate(S[:i])) and not said.rstrip().endswith("?"): out.append(f"opening: \"{said[:60]}\": who or what is \"{w['w'].strip('.,!?')}\"? Fine only if the picture shows it at that second")
            break
    if long > 4 or len(S) > 12: out.append(f"opening: the first sentence lasts {long:.1f} s, {len(S)} words; a stranger should get it within 4 s and 12 words")
    return out


def cut(J, text, final=False):
    W = J / "work"; P = json.loads((W / "raw/lines.json").read_text(encoding="utf-8")); L, raws = P["lines"], P["raws"]; E = [loudness(r) for r in raws]; part = []
    for r, a, b, i in choose(text, L, raws):
        q = part[-1] if part else None
        if q and q[0] == r and (-.05 <= a - q[2] <= PAUSE or (i and q[3][-1] and i == q[3][-1] + 1 and a - q[2] <= PAUSE)): q[2] = max(q[2], b); q[3].append(i)          # runs on: one piece
        else: part.append([r, a, b, [i]])
    for k, q in enumerate(part):                          # a shortened pause keeps a breath, the edge goes to the quietest spot
        e = E[q[0]]; other = sorted(w["s"] for l in L if l["raw"] == q[0] for w in l["words"]); i, j = q[3][0], q[3][-1]
        if i:                                             # between the word before and our first word
            f = L[i - 1]["words"][0]["s"]; p = max([s for s in other if s < f - .01] or [-9]); q[1] = quiet(e, max(p + .12, min(q[1] - .02, f - .06)), max(p + .12, q[1] - KEEP / 2, f - .4), max(p + .13, f - .01))
        if j:                                             # between our last word and the word after it; "+1.5" reaches further, but never into that word
            g = L[j - 1]["words"][-1]["s"]; nx = min([s for s in other if s > g + .01] or [len(e) / 100]); hi = nx + .02 if nx - q[2] < .25 else nx - .05
            q[2] = quiet(e, min(q[2] + .04, hi - .02), max(g + .12, min(q[2], hi) - .12), min(hi, q[2] + KEEP / 2 + .05)) if q[2] < nx else max(g + .15, q[2])
    loud = []                                             # edges given by hand (@a-b) are laid where they were asked, so say what is cut there
    for r, a, b, i in part:
        for t, side, at, away in ((a, "starts", i[0], -1), (b, "ends", i[-1], 1)):
            if at: continue
            e = E[r]; near = e[int(max(0, t - 1.5) * 100):int((t + 1.5) * 100) + 1]; k = int(t * 100); here = float(e[max(0, k - 2):k + 3].mean()) if k < len(e) else -90; lo, hi = (float(np.quantile(near, q)) for q in (.1, .85)) if len(near) else (-90, -90)
            if here > lo + .5 * (hi - lo) and hi - lo > 6: z = quiet(e, t + away * .12, t - (.35 if away < 0 else .05), t + (.35 if away > 0 else .05)); loud.append(f"the piece {side} at raw {t:.2f} in loud sound ({here:.0f} dB, quiet there is {lo:.0f}): a word may be cut. Quieter: {z:.2f}")
    C, t = [], 0; dark = [d.picture_from(r) for r in raws]
    for r, a, b, i in part:
        if a < dark[r] - .04: sys.exit(f"raw {a:.1f}-{b:.1f}: this file has no picture before {dark[r]:.1f} s, it would be black. Choose later lines, or run job.py again with an earlier --start")
        n = max(2, round((b - a) * 30)); C.append(dict(start=round(t / 30, 4), end=round((t + n) / 30, 4), offset=round(a - t / 30, 4), raw=r, sound=1.0, picture=1.0, zoom=1.0, flag="", framing=None)); t += n
    p = d.probe(raws[0]); (W / "cuts.json").write_text(json.dumps(dict(own=text, cuts=C, look_at=[], picture_lag=0, layout="own cut, no reference", raws=raws, raw_box=[p["width"] * .286, p["height"] * .39, p["width"] * .713, p["height"] * .886]), indent=1), encoding="utf-8")
    H = []
    for c in C:
        for l in L:
            if l["raw"] != c["raw"]: continue
            for w in l["words"]:
                s = w["s"] - c["offset"]
                if c["start"] - .04 <= s < c["end"] - .09: H.append(dict(w=w["w"], s=round(max(s, c["start"]), 2), e=round(min(w["e"] - c["offset"], c["end"]), 2), p=w["p"], cut=False))
    H.sort(key=lambda w: w["s"])
    for f in ("words.json", "words_ref.json"): (W / f).write_text(json.dumps(H, indent=0, ensure_ascii=False), encoding="utf-8")
    for f in ("sounds.json", "added.wav", "left.wav", "flashes.json"): (W / f).unlink(missing_ok=True)            # they belong to a reference
    T = C[-1]["end"]; say = []; print(f"{T:.1f} s, {len(C)} pieces, middle length {np.median([c['end'] - c['start'] for c in C]):.1f} s, from {sum(q[2] - q[1] for q in part) / max(1, max(q[2] for q in part) - min(q[1] for q in part)) * 100:.0f} % of the stretch")
    for c, q in zip(C, part): print(f"  {c['start']:6.2f}-{c['end']:6.2f}  raw {c['start'] + c['offset']:6.2f}  " + (" ".join(w["w"] for w in H if c["start"] - .01 <= w["s"] < c["end"]) or "(picture only)"))
    if T > 40: say.append(f"{T:.0f} s: approved Shorts ran 20-40 s")
    if T < 15: say.append(f"only {T:.0f} s")
    if H and H[0]["s"] > .8: say.append(f"first word at {H[0]['s']:.1f} s, it should come within 0.8 s (or open on something to see)")
    if H and T - H[-1]["e"] > 1.2: say.append(f"{T - H[-1]['e']:.1f} s after the last word: keep only a reaction")
    say += loud + opening(H, C)
    gaps = [(a["e"], b["s"] - a["e"]) for a, b in zip(H, H[1:]) if b["s"] - a["e"] > .8]
    if len(gaps) > 4: say.append(f"{len(gaps)} pauses over 0.8 s: " + ", ".join(f"{g:.1f} s at {t:.1f}" for t, g in gaps))
    [say.append(f"piece at {c['start']:.1f} lasts only {c['end'] - c['start']:.2f} s") for c in C if c["end"] - c["start"] < .45]
    seen = [(q[0], q[1], q[2]) for q in part]; again = [f"{a[1]:.1f}-{a[2]:.1f}" for n, a in enumerate(seen) if any(a[0] == b[0] and min(a[2], b[2]) - max(a[1], b[1]) > .3 for b in seen[:n])]
    if again: print("  shown twice (fine for an opening that comes back): raw " + ", ".join(again))
    print("LOOK AT:\n  " + "\n  ".join(say) if say else "pace fits the approved Shorts")
    if final:                                             # exact caption times by listening to the finished cut, THEN the slur check: it needs that voice file
        (W / "words_ref.json").unlink(missing_ok=True)    # the rough times from the plan must not argue with the exact ones
        for n, x in (("words.py", [W]), ("risk.py", [J])):
            r = subprocess.run([d.PY, "-X", "utf8", Path(__file__).with_name(n), *x], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900); print(r.stdout.strip())
            if r.returncode: sys.exit(f"{n} FAILED" + (", NOT CHECKED for slurs" if n == "risk.py" else "") + ": " + r.stderr[-400:])
        import names
        _, say = names.caption_draft(J); print("caption text ready to check: work/captions.txt" + ("\n  " + "\n  ".join(say) if say else ""))
    else: print("happy with it? run the same command with --final: exact word times + slur check")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("do", choices=["plan", "cut"]); ap.add_argument("job"); ap.add_argument("choice", nargs="?"); ap.add_argument("--final", action="store_true"); a = ap.parse_args(); J = Path(a.job) if Path(a.job).is_absolute() else d.JOBS / a.job
    if a.do == "plan": plan(J)
    elif not a.choice: sys.exit("which lines? see work/PLAN.md")
    else: cut(J, a.choice, a.final)
