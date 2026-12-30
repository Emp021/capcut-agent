"""stock.py : one good clip for EVERY day, also when there is no new stream.  -> <jobs>/_streams/STOCK.json + STOCK.md
stock.py                    what is ready, for how many days, and what to do next
stock.py next               the clip for today: the best ready one that is not the same kind of joke as the last two
stock.py feed               the next older stream to read (saved ones first); writes its IDEAS.md with 30 places
stock.py add clips.json     put clips in, each with its cut on paper; a clip that fails a check is refused, with the reason
stock.py read <stream>      this stream was read to the end, do not offer it again
stock.py look <id>          a small copy of just this part + contact sheets, to SEE the clip before it is edited (a few MB, not the full download)
stock.py used|drop <id> ["note"]          made into a video / thrown out
stock.py seen <id> "who does what"        the picture was looked at and is fine; say who does it as the PICTURE shows (the captions have no names)
stock.py taste              which kind of clip does well on YOUR channel (results.py's numbers); it moves clips up and down in the order
stock.py label <Short id> <kind>          tell it what kind an older Short was; Shorts made from the stock are labelled by themselves
Kinds: evil (does something cheeky or mean to a player), fail (somebody fails, a quick challenge), caught (a cheater or trapper is found out),
trapped (the streamer walks into a trap or raid), fight, talk (a story told, an argument), mod (mods, memes, songs, reactions), drama, win
Reading and choosing stay with the editor (SKILL.md "Pick ONE best clip"). This only remembers, checks and keeps the days apart.
clips.json: [{"stream": id, "title": "", "kind": "one of the kinds above", "cut": [["2:14:02.0", "2:14:04.1", "words heard"], ...in playing order],
              "marks": {"hook": 1-5, "turn": 1-5, "end": 1-5, "see": 1-5}, "why": "", "risk": "", "note": ""}]
"""
import json, math, re, statistics, subprocess, sys, time
from difflib import SequenceMatcher
import ddcore as d
from moments import get, hms, ideas, secs, used, vid

D = d.JOBS / "_streams"; F = D / "STOCK.json"; R = d.JOBS / "_results" / "results.json"; KINDS = "evil fail caught trapped fight talk mod drama win".split()
WANT, LOW, HIGH = 7, 18, 42                               # days that should be ready; seconds of a finished Short


def load(): return json.loads(F.read_text(encoding="utf-8")) if F.exists() else {"clips": [], "read": {}}
def plain(t): return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\[[^\]]*\]|>>", " ", t.lower())).split()
def span(c): return min(secs(x[0]) for x in c["cut"]), max(secs(x[1]) for x in c["cut"])
def length(c): return sum(secs(b) - secs(a) for a, b, _ in c["cut"])
def grade(c, T=None): m = c["marks"]; return m["hook"] * 1.5 + m["turn"] + m["end"] + m["see"] * .75 + (T or {}).get(c["kind"], {}).get("bonus", 0) + .5 * bool(c.get("seen"))


def taste(S=None):
    """{kind: Shorts, middle views, bonus} from the user's own channel. Few Shorts of a kind count for little; nothing younger than two days counts"""
    if not R.exists(): return {}
    made = {c["job"]: c["kind"] for c in (S or load())["clips"] if c.get("job")}; G = {}
    for x in json.loads(R.read_text(encoding="utf-8")).values():
        k = x.get("kind") or made.get(x.get("job"))
        if k and "views" in x and time.time() - x.get("public", 0) > 2 * 86400: G.setdefault(k, []).append(x["views"])
    every = [v for q in G.values() for v in q]
    if len(every) < 8: return {}                          # too little to learn from
    mid = statistics.median(every); return {k: dict(n=len(q), views=statistics.median(q), bonus=round(max(-3, min(3, 1.2 * math.log2((statistics.median(q) + 50) / (mid + 50)) * len(q) / (len(q) + 2))), 1)) for k, q in G.items()}


def save(S):
    F.write_text(json.dumps(S, indent=1, ensure_ascii=False), encoding="utf-8"); R = ready(S); out = [f"# Clip stock: {len(R)} ready", ""]
    for c in R: out += show(c) + [""]
    gone = [c for c in S["clips"] if c["state"] != "ready"]; out += ["## No longer in the stock"] + [f"- {c['id']} {c['title']}: {c['state']} {c.get('note', '')}" for c in gone] if gone else []
    (D / "STOCK.md").write_text("\n".join(out), encoding="utf-8")


def show(c):
    a, b = span(c); return [f"## {c['id']}  {c['title']}   ({c['kind']}, {length(c):.0f} s, {hms(a)}-{hms(b)})", f"https://www.youtube.com/watch?v={c['stream']}&t={int(a)}s", f"why: {c['why']}", f"risk: {c.get('risk') or 'none read'}   picture: {'looked at' if c.get('seen') else 'NOT looked at yet'}" + (f"   note: {c['note']}" if c.get("note") else "")] + [f"  {i}. {x[0]}-{x[1]}  {x[2]}" for i, x in enumerate(c["cut"], 1)]


def taken(c, U):
    """the job that already used this part of the stream"""
    return next((u[3] for u in U if u[0] == c["stream"] and any(secs(str(u[1])) < secs(x[1]) and secs(str(u[2])) > secs(x[0]) for x in c["cut"])), None)


def sync(S):
    """a clip whose part became a job is used, nobody has to say so"""
    U = used(); new = [(c, taken(c, U)) for c in S["clips"] if c["state"] == "ready"]
    for c, j in new:
        if j: c.update(state="used", when=(d.JOBS / j / "job.json").stat().st_mtime, job=j)
    if any(j for _, j in new): save(S)
    return S


def last_kinds(S): return [c["kind"] for c in sorted((c for c in S["clips"] if c["state"] == "used"), key=lambda c: -c.get("when", 0))[:2]]


def ready(S):
    U = used(); K = last_kinds(S); T = taste(S); return sorted((c for c in S["clips"] if c["state"] == "ready" and not taken(c, U)), key=lambda c: 1.5 * K.count(c["kind"]) - grade(c, T))      # the same kind again has to be clearly better


def look(c, most=3):
    """small pictures of the clip's part of the stream. Its clock can start up to 10 s before the asked second: read the sheets, not the exact times"""
    if d.youtube_says_stop(): sys.exit(d.youtube_says_stop())
    W = D / "look" / c["id"]; W.mkdir(parents=True, exist_ok=True); P = []
    for a, b in sorted((secs(x[0]), secs(x[1])) for x in c["cut"]):
        if P and a - P[-1][1] < 25: P[-1][1] = max(b, P[-1][1])
        else: P.append([a, b])
    while len(P) > most: i = min(range(len(P) - 1), key=lambda i: P[i + 1][0] - P[i][1]); P[i][1] = P[i + 1][1]; del P[i + 1]
    for n, (a, b) in enumerate(P):
        f = W / f"part{n}.mp4"
        if not f.exists():
            r = subprocess.run([d.PY, "-I", "-m", "yt_dlp", "--ffmpeg-location", d.FF, "--js-runtimes", "node:" + d.NODE, "--no-playlist", "--no-progress", "--socket-timeout", "30", "-f", "bv*[height<=360][vcodec^=avc1]/bv*[height<=360]", "--download-sections", f"*{max(0, a - 6):.0f}-{b + 4:.0f}", "--remux-video", "mp4", "-o", str(W / f"part{n}.%(ext)s"), "https://www.youtube.com/watch?v=" + c["stream"]], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            if not f.exists(): sys.exit(d.youtube_says_stop(r.stderr) or "the small copy failed: " + r.stderr[-300:])
        step = max(1, round((b - a + 10) / 40)); d.run([d.FF, "-v", "error", "-y", "-i", f, "-vf", f"fps=1/{step},scale=384:-2,tile=6x7", "-frames:v", "1", "-q:v", "4", W / f"sheet{n}.jpg"], 120); print(f"{W / f'sheet{n}.jpg'}   from about {hms(max(0, a - 6))}, one picture every {step} s")


def faults(c, S):
    """why this clip may not go in. The words must really be in the stream's captions at that second, so nobody invents a line"""
    out = []
    try: c["stream"] = vid(c["stream"]); T = [(secs(a), secs(b), t) for a, b, t in c["cut"]]
    except (KeyError, ValueError, SystemExit) as e: return [f"cannot be read: {e}"]
    if not T: return ["no cut on paper"]
    if c.get("kind") not in KINDS: out.append("kind must be one of " + " ".join(KINDS))
    m = c.get("marks") or {}
    if any(k not in m for k in ("hook", "turn", "end", "see")): return out + ["marks need hook, turn, end, see"]
    if m["hook"] < 4 or min(m["turn"], m["end"]) < 3: out.append("too weak: hook 4 or more, turn and end 3 or more, or leave it out")
    if any(b <= a for a, b, _ in T): out.append("a piece ends before it starts")
    n = length(c); out += [f"{n:.0f} s long, wanted {LOW}-{HIGH}"] if not LOW <= n <= HIGH else []
    I, W = get(c["stream"], D / c["stream"])
    for a, b, t in T:
        want = plain(t)
        if not want: continue
        have = [w for s, x in W if a - 1.2 <= s <= b + .6 for w in plain(x)]; hit = sum(k.size for k in SequenceMatcher(None, want, have, False).get_matching_blocks())
        if hit < .7 * len(want): out.append(f"{hms(a)}: only {hit} of {len(want)} words are in the captions there: \"{t[:60]}\"")
    j = taken(c, used()); out += [f"already made: {j}"] if j else []
    for o in S["clips"]:
        if o["stream"] == c["stream"] and o["state"] != "dropped" and o["title"] != c["title"] and any(secs(x[0]) < q and secs(x[1]) > p for x in o["cut"] for p, q, _ in T): out.append(f"shares a piece with {o['id']} {o['title']}")
    return out


def add(path):
    S = load(); n = 0
    for c in json.loads(open(path, encoding="utf-8").read()):
        bad = faults(c, S); old = next((o for o in S["clips"] if o["stream"] == c.get("stream") and o["title"] == c.get("title")), None)
        if bad: print(f"REFUSED {c.get('title')}: " + "; ".join(bad)); continue
        c.update(id=old["id"] if old else f"c{len(S['clips']) + 1:03d}", state="ready", added=time.strftime("%Y-%m-%d")); S["clips"].remove(old) if old else None; S["clips"].append(c); n += 1; print(f"in stock: {c['id']} {c['title']} ({length(c):.0f} s)")
    save(S); print(f"{n} added, {len(ready(S))} ready"); return n


def feed():
    """an older stream nobody read yet: saved ones first (asks YouTube nothing), then the channel's list"""
    S = load(); done = S["read"]; have = sorted(((json.loads((p / "s.info.json").read_text(encoding="utf-8")).get("upload_date", ""), p.name) for p in D.iterdir() if (p / "s.info.json").exists() and list(p.glob("s*.json3")) and p.name not in done), reverse=True)
    v = have[0][1] if have else None
    if not v:
        from streams import newest
        v = next((x[0] for x in newest(60) if x[0] not in done and x[2] == "was_live" and x[1] not in ("NA", "None") and float(x[1]) >= 1800), None)
        if not v: sys.exit("no older stream left to read")
    p, rows, _ = ideas(v, chat=False); print(f"READ THIS STREAM: https://www.youtube.com/watch?v={v}\n  {p} ({len(rows)} places)\n  afterwards: stock.py add ..., then stock.py read {v}"); return v


def status(S):
    R = ready(S); T = taste(S); print(f"{len(R)} clips ready = {len(R)} days without a new stream (wanted: {WANT})"); [print(f"  {c['id']}  {length(c):3.0f} s  {c['kind']:8s} {grade(c, T):4.1f}  {c['title']}  {hms(span(c)[0])} in {c['stream']}{'' if c.get('seen') else '  (picture not looked at)'}") for c in R]
    if len(R) < WANT: print(f"LOW: read one more older stream today (stock.py feed)")


def main(a):
    D.mkdir(parents=True, exist_ok=True); S = sync(load())
    if not a: return status(S)
    if a[0] == "add": return add(a[1])
    if a[0] == "feed": return feed()
    if a[0] == "read": S["read"][vid(a[1])] = time.strftime("%Y-%m-%d"); save(S); return print("noted")
    if a[0] == "taste":
        T = taste(S)
        if not T: return print("not enough labelled Shorts yet (8 or more): stock.py label <Short id> <kind>")
        [print(f"  {k:8s} {t['n']:2d} Shorts, middle value {t['views']:>8,.0f} views, bonus {t['bonus']:+.1f}") for k, t in sorted(T.items(), key=lambda q: -q[1]["views"])]; return print("small numbers: a tendency, not a law")
    if a[0] == "label" and len(a) > 2:
        if a[2] not in KINDS: sys.exit("kinds: " + " ".join(KINDS))
        if not R.exists(): sys.exit("no results saved yet: run results.py once, then label")
        X = json.loads(R.read_text(encoding="utf-8")); v = vid(a[1]); X.setdefault(v, {})["kind"] = a[2]; R.write_text(json.dumps(X, indent=1, ensure_ascii=False), encoding="utf-8"); return print(f"{X[v].get('title', v)}: {a[2]}")
    if a[0] == "next":
        L = ready(S)
        if not L: print("THE STOCK IS EMPTY: run stock.py feed and read that stream"); return
        print("\n".join(show(L[0]))); print(f"\nstays in stock: {len(L) - 1}" + ("; the same kind as one of the last two, but clearly the best" if L[0]["kind"] in last_kinds(S) else "")); return L[0]
    if a[0] in ("used", "drop", "seen", "look") and len(a) > 1:
        c = next((c for c in S["clips"] if c["id"] == a[1]), None) or sys.exit(f"no clip {a[1]}")
        if a[0] == "look": return look(c)
        if a[0] == "seen":
            if len(a) < 3 or len(a[2].split()) < 3: sys.exit(f"who does it? The captions have no names and were wrong before. Look at the frames around the main moment, then: stock.py seen {a[1]} \"<who does what, as the picture shows>\"")
            c["seen"] = True
        else: c.update(state="used" if a[0] == "used" else "dropped", when=time.time())
        if len(a) > 2: c["note"] = a[2]
        save(S); return print(f"{c['id']} {c['title']}: {c['state']}{', picture looked at' if c.get('seen') else ''}")
    sys.exit(__doc__)


if __name__ == "__main__": main(sys.argv[1:])
