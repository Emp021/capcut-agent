"""results.py [--add <job folder> <Short's link>] [--studio <link or id> <stayed %> <viewed %>] [--saved] : how did the finished Shorts do?  -> <jobs>/_results/results.json
Reads the public numbers of the channel's newest Shorts (settings.json "my_channel"), keeps the value near 48 hours and 7 days, and shows what
the good and the weak ones have in common (length, music, moment). Run it before choosing the next clip. Small numbers: a hint, not a law.
--studio notes two numbers only Studio shows (Insights > Engagement): "Stayed to watch" and "Average percentage viewed". --saved asks YouTube nothing.
Line found on 14 Shorts of one channel (27 Dec 2026): all 7 good ones had stayed >= 70 AND viewed >= 85; each of the 7 weak ones missed one.
"""
import argparse, json, re, statistics, subprocess, sys, time
from pathlib import Path
import ddcore as d

F = d.JOBS / "_results" / "results.json"
STAY, SEEN = 70, 85                                       # per cent; see above. Change only with more data


def verdict(x, now):
    """what the numbers say about one Short, in words"""
    h = (now - x["public"]) / 3600 if "public" in x else None; v, a, b = x.get("views", 0), x.get("stayed"), x.get("viewed"); out = []
    if h is not None and h >= 24 and v < 150: out.append("STOPPED: YouTube showed it to about a hundred people and quit")
    elif h is not None and 6 <= h < 24 and v < 20: out.append("not shown yet after %.0f h: look again after a day, then in Studio" % h)
    if a is not None and a < STAY: out.append(f"OPENING: only {a:.0f} % stayed (good ones {STAY}+)")
    if b is not None and b < SEEN: out.append(f"TOO LONG or weak middle: {b:.0f} % watched on average (good ones {SEEN}+)")
    if v < 150 and (h is None or h >= 24) and a is not None and b is not None and a >= STAY and b >= SEEN: out.append("the video itself held people: not its fault")
    return "; ".join(out)


def ask(args, t=150):
    if d.youtube_says_stop(): return []
    r = subprocess.run([d.PY, "-I", "-m", "yt_dlp", "--js-runtimes", "node:" + d.NODE, "--socket-timeout", "30", "--skip-download", "--ignore-errors", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=t); d.youtube_says_stop(r.stderr); return [l.split("\t") for l in r.stdout.strip().splitlines()]


def shelf(url):
    """[(id, views, title)] from the channel's Shorts page; the page rounds (34K), exact numbers come from the video itself"""
    import yt_dlp
    for n in range(4):
        try: p = yt_dlp.YoutubeDL({"quiet": True}).urlopen(url).read().decode("utf-8", "replace"); break
        except Exception as e:
            if d.youtube_says_stop(e) or n == 3: return []
            time.sleep(2 * (n + 1))
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", p, re.S); out = []

    def walk(o):
        if isinstance(o, dict):
            q = o.get("shortsLockupViewModel")
            if q:
                i = re.search(r'"videoId": ?"([\w-]{11})"', json.dumps(q)); u = re.match(r"(.*), ([\d.,]+)\s*(thousand|million|billion|K|M|B)? views", q.get("accessibilityText", ""), re.S)
                if i and u: out.append((i[1], int(float(u[2].replace(",", "")) * {None: 1, "thousand": 1e3, "K": 1e3, "million": 1e6, "M": 1e6, "billion": 1e9, "B": 1e9}[u[3]]), u[1]))
            else: [walk(v) for v in o.values()]
        elif isinstance(o, list): [walk(v) for v in o]
    if m: walk(json.loads(m[1]))
    return out


def about(x, J):
    """what the edit's own folder knows about a Short"""
    x["job"] = J.name; W = J / "work"
    for k, f, g in (("length", "draft.json", lambda j: round(j["duration"] / 1e6, 1)), ("songs", "sounds.json", lambda j: [s["song"][:40] for s in j["songs"]]), ("slur", "risk.json", lambda j: any(z["level"] == "stop" for z in j))):
        if (W / f).exists():
            try: x[k] = g(json.loads((W / f).read_text(encoding="utf-8")))
            except (KeyError, TypeError, ValueError): pass


def link(R):
    """which edit is which Short? by itself: the edit's headline (or folder name) against the titles, only when one fits clearly better than all others"""
    from difflib import SequenceMatcher
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", re.sub(r"#\w+", "", s.lower().replace("\u2019", "'").replace("'", ""))).split(); like = lambda a, b: SequenceMatcher(None, " ".join(a), " ".join(b)).ratio(); used = {x.get("job") for x in R.values()}; new = []
    for J in sorted(p for p in d.JOBS.iterdir() if (p / "work").is_dir() and not p.name.startswith("_") and p.name not in used):
        names = [norm(re.sub(r"\(.*?\)", "", J.name))]; b = J / "build.py"
        if b.exists():
            h = re.search(r"k\.headline\((.*)", b.read_text(encoding="utf-8")); names += [norm("".join(re.findall(r'\("([^"]*)"', h[1])))] if h else []
        S = sorted(((max(like(n, norm(x.get("title", ""))) for n in names if n), v) for v, x in R.items() if x.get("title") and not x.get("job")), reverse=True)
        if S and S[0][0] >= .82 and (len(S) < 2 or S[0][0] - S[1][0] > .1): about(R[S[0][1]], J); new.append(f"{J.name} = {R[S[0][1]]['title'][:40].strip()}")
    if new: print("linked by themselves: " + "; ".join(new) + "\n(wrong one? results.py --add \"<job>\" <the right link>)")
    return bool(new)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--add", nargs=2, metavar=("JOB", "LINK")); ap.add_argument("--newest", type=int, default=50); ap.add_argument("--studio", nargs=3, metavar=("LINK", "STAYED", "VIEWED")); ap.add_argument("--saved", action="store_true"); a = ap.parse_args(); F.parent.mkdir(parents=True, exist_ok=True); R = json.loads(F.read_text(encoding="utf-8")) if F.exists() else {}
    if a.add:
        from moments import vid
        J = Path(a.add[0]) if Path(a.add[0]).is_absolute() else d.JOBS / a.add[0]; x = R.setdefault(vid(a.add[1]), {}); [y.pop("job") for y in R.values() if y.get("job") == J.name]; about(x, J)
    if a.studio:
        from moments import vid
        R.setdefault(vid(a.studio[0]), {}).update(stayed=float(a.studio[1]), viewed=float(a.studio[2])); F.write_text(json.dumps(R, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.saved or a.studio:
        if link(R): F.write_text(json.dumps(R, indent=1, ensure_ascii=False), encoding="utf-8")
        show(R, time.time()); return
    ch = d.CFG.get("my_channel")
    if not ch: sys.exit('settings.json has no "my_channel" yet: put the link of the channel the Shorts go to there')
    now = time.time()
    if d.youtube_says_stop(): sys.exit(d.youtube_says_stop())
    L = shelf(ch.rstrip("/") + "/shorts")[:a.newest]
    if not L: sys.exit(d.youtube_says_stop() or "YouTube gave no numbers, nothing changed")
    need = [v for v, *_ in L if now - R.get(v, {}).get("public", now) < 9 * 86400][:8]              # exact numbers and the publishing time cost one question a video: only for new ones
    exact = {}
    if need:
        for v, t, dur, n in (p for p in ask(["--print", "%(id)s\t%(timestamp)s\t%(duration)s\t%(view_count)s", *("https://www.youtube.com/shorts/" + v for v in need)], 240) if len(p) == 4):
            if n.isdigit(): exact[v] = int(n)
            if t.isdigit(): R.setdefault(v, {}).update(public=int(t), length=R.get(v, {}).get("length") or float(dur))
    for v, n, title in L:
        n = exact.get(v, n)
        x = R.setdefault(v, {}); x["title"], x["views"], x["read"] = title, int(n), int(now); h = (now - x["public"]) / 3600 if "public" in x else None
        if h:
            if 40 <= h <= 72: x.setdefault("48h", int(n))
            if 156 <= h <= 216: x.setdefault("7d", int(n))
    link(R); F.write_text(json.dumps(R, indent=1, ensure_ascii=False), encoding="utf-8")
    show(R, now)


def show(R, now):
    V = sorted((x for x in R.values() if "views" in x), key=lambda x: -x.get("public", 0)); print(f"{len(V)} Shorts, middle value {statistics.median(x['views'] for x in V):,.0f} views; under 150 views: {sum(x['views'] < 150 for x in V)}")
    for x in V[:15]:
        w = verdict(x, now); print(f"  {x['views']:>9,}  " + (f"{(now - x['public']) / 86400:5.1f} days  " if "public" in x else "     ?       ") + (f"{x['length']:5.1f} s  " if x.get("length") else "         ") + (f"stayed {x['stayed']:.0f} viewed {x['viewed']:.0f}  " if "stayed" in x else "") + x.get("title", "?")[:52] + ("  SLUR" if x.get("slur") else "") + (f"\n               << {w}" if w else ""))
    known = [x for x in V if "stayed" in x and "public" in x and now - x["public"] > 86400]
    if len(known) >= 6:
        ok = [x["views"] for x in known if x["stayed"] >= STAY and x["viewed"] >= SEEN]; no = [x["views"] for x in known if not (x["stayed"] >= STAY and x["viewed"] >= SEEN)]
        print(f"both targets met (stayed {STAY}+, viewed {SEEN}+): " + (f"{len(ok)} Shorts, middle value {statistics.median(ok):,.0f}" if ok else "none") + "; one missed: " + (f"{len(no)} Shorts, middle value {statistics.median(no):,.0f}" if no else "none"))
    miss = [x for x in V[:10] if "stayed" not in x and "public" in x and now - x["public"] > 172800]
    if miss: print("no Studio numbers yet (Insights > Engagement): " + ", ".join(x["title"][:30] for x in miss))


if __name__ == "__main__": main()
