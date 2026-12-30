"""names.py [--rebuild] [--add <Right> <heard as>] : player names and other words speech recognition cannot know -> <jobs>/_corrections/names.json
A name is a word the user approved in captions, headline or label that YouTube's captions of all saved streams (hundreds of thousands of words)
practically never write: Farex, Purrfect, Wizox. For each it remembers what was heard instead (Ferris, Perfect).
  caption_draft(job)   the heard words as ready caption text for Kit.captions -> work/captions.txt. {Ferris=Farex?} marks a guess: look at the
                       picture or the reference, then keep one. Names seen on screen (name tags, chat) in this very part are marked "seen".
Learns by itself after every review (learn.py). Never replaces a word silently: "perfect" is also just a word.
"""
import argparse, collections, json, re
from pathlib import Path
import ddcore as d
from ytwords import norm, alike, match

F = d.CORRECTIONS / "names.json"
def load(): return json.loads(F.read_text(encoding="utf-8")) if F.exists() else {}
def store(N): F.parent.mkdir(parents=True, exist_ok=True); F.write_text(json.dumps(N, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def common():
    """how often YouTube wrote each word in the saved streams; cached, rebuilt when a stream is added"""
    S = d.JOBS / "_streams"; files = sorted(S.glob("*/s*.json3")); c = S / "words_seen.json"; key = [f"{f.parent.name}:{f.stat().st_size}" for f in files]
    if c.exists():
        J = json.loads(c.read_text(encoding="utf-8"))
        if J["key"] == key: return J["n"]
    n = collections.Counter()
    for f in files:
        for e in json.loads(f.read_text(encoding="utf-8")).get("events", []): n.update(norm(w) for s in e.get("segs", []) for w in s["utf8"].split())
    n = {w: k for w, k in n.items() if w}; S.mkdir(parents=True, exist_ok=True); c.write_text(json.dumps(dict(key=key, n=n)), encoding="utf-8"); return n


def unusual(w, C): return len(norm(w)) > 2 and not norm(w).isdigit() and C.get(norm(w), 0) < 3 and not re.search(r"[\d$%/]", w)


def heard_lists(job):
    """what our own recognition heard, and what YouTube wrote (from the saved stream, no request)"""
    import ytwords
    W = Path(job) / "work"; out = []
    if not (W / "words.json").exists(): return out
    H = json.loads((W / "words.json").read_text(encoding="utf-8")); out.append(H)
    if any(h.get("yt") for h in H) or not (Path(job) / "job.json").exists() or not (W / "cuts.json").exists(): return out
    import moments as M
    v = M.vid(json.loads((Path(job) / "job.json").read_text(encoding="utf-8"))["stream"], False)
    if not v or not (d.JOBS / "_streams" / v / "s.info.json").exists(): return out
    yt, _ = ytwords.stream_words(job)
    if yt: Y, _ = ytwords.lay(json.loads((W / "cuts.json").read_text(encoding="utf-8")), H, yt); out += [Y] if Y else []
    return out


def learn_from(items, job, video):
    """items = learn.timeline() of the reviewed video; job = its folder (for the heard words). Only a word that was heard WRONG becomes a name."""
    C = common(); N = load(); T = sorted((z["at"], z["item"].split()) for z in items if z["kind"] == "text_templates"); words = [w for _, ws in T for w in ws]; starts, i, new = [], 0, []
    for _, ws in T: starts.append(i); i += len(ws)
    for H in heard_lists(job):
        got, _ = match(words, starts, H)
        for i, w in enumerate(words):
            right = re.sub(r"^\W+|\W+$", "", w)
            if not unusual(right, C) or not right[:1].isupper(): continue
            j = got[i]
            if j is None:                                          # nothing alike: the word between its heard neighbours, if there is exactly one
                a = next((got[q] for q in range(i - 1, max(-1, i - 3), -1) if got[q] is not None), -1 if i < 2 else None); b = next((got[q] for q in range(i + 1, min(len(got), i + 4)) if got[q] is not None), None)
                j = next((q for q in range(a + 1, b) if alike(norm(H[q]["w"]), norm(right)) > .35), None) if a is not None and b is not None else None
            if j is None or norm(H[j]["w"]) == norm(right): continue
            h = norm(H[j]["w"]); e = N.setdefault(right, dict(heard={}, videos=[])); new += [] if e["videos"] or right in new else [right]; e["heard"][h] = e["heard"].get(h, 0) + 1; e["videos"] += [] if video in e["videos"] else [video]
    store(N); return new


def guesses(H, seen=""):
    """{index of a heard word: (right name, "learned" | "sounds like", seen on screen?)}"""
    N, C, out = load(), common(), {}; S = {norm(x) for x in re.findall(r"[\w']+", seen)}
    for i, h in enumerate(H):
        w = norm(h["w"])
        if len(w) < 3 or any(w == norm(n) for n in N): continue
        best = None
        for n, e in N.items():
            on = any(alike(norm(n), x) > .8 for x in S if len(x) > 3); known = e["heard"].get(w, 0); a = alike(w, norm(n))
            if known: c = (3 + on + a, n, "learned", on)
            elif a >= .62 and len(w) > 3 and (on or C.get(w, 0) < 15): c = (a + on, n, "sounds like", on)
            else: continue
            best = max(best, c) if best else c
        if best: out[i] = best[1:]
    return out


def caption_draft(job, most=3):
    """the heard words, cut into captions the way the user approved them: at most 3 words, new caption after punctuation or a pause"""
    W = Path(job) / "work"; H = json.loads((W / "words.json").read_text(encoding="utf-8")); f = W / "screen.txt"; G = guesses(H, f.read_text(encoding="utf-8") if f.exists() else ""); out, n = [], 0; from_cap = lambda w: w[:1].upper() + w[1:]
    say = []
    for i, h in enumerate(H):
        w = h["w"]
        if w.startswith("["): w = "{[hidden word]=?}"
        elif i in G:
            r, why, on = G[i]; tail = re.search(r"\W*$", w)[0]; say.append(f"{h['s']:.1f} s  {w} -> {r}?  ({why}{', SEEN ON SCREEN' if on else ''})"); w = "{" + re.sub(r"\W+$", "", from_cap(w)) + "=" + r + "?}" + tail
        else: w = from_cap(w)
        if h.get("p", 1) < .5: w += "??"
        n += 1; nxt = H[i + 1] if i + 1 < len(H) else None
        if n >= most or re.search(r"[.?!]\W*$", w.replace("??", "")) or (w.endswith(",") and n >= 2) or not nxt or nxt["s"] - h["e"] > .45: w += "|"; n = 0
        out.append(w)
    t = " ".join(out); (W / "captions.txt").write_text(t + "\n\n" + "\n".join(say) + "\n", encoding="utf-8"); return t, say


def rebuild():
    import learn
    F.unlink(missing_ok=True)
    for p in sorted(d.CORRECTIONS.glob("*/reviewed.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        if c["canvas_config"]["width"] > c["canvas_config"]["height"]: continue
        L = learn.timeline(c); raw = next((Path(z["path"]).parent for z in L if z["kind"] == "videos" and not z["photo"] and Path(z["path"]).name.startswith("raw")), None)
        if raw: print(p.parent.name, raw.name, "->", learn_from(L, raw, raw.name) or "nothing new")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--rebuild", action="store_true"); ap.add_argument("--add", nargs="+"); a = ap.parse_args()
    if a.rebuild: rebuild()
    if a.add: N = load(); e = N.setdefault(a.add[0], dict(heard={}, videos=["by hand"])); [e["heard"].__setitem__(norm(x), e["heard"].get(norm(x), 0) + 1) for x in a.add[1:]]; store(N)
    [print(f"{n:16s} heard as {', '.join(e['heard']) or '-':24s} in {len(e['videos'])} video(s)") for n, e in load().items()]
