"""moments.py <stream URL or id> [--top N] [--redo] : where are this stream's best clips?  -> <jobs>/_streams/<id>/IDEAS.md
moments.py <stream> --read 1:53:30 1:55:40 : every word between two times, with seconds, to plan a cut (saved captions, asks YouTube nothing)
Looks at what the viewers did, not at what we guess:
  replays   YouTube's "most replayed" curve (100 steps, so 2-4 minutes each); a brand-new stream may not have one yet
  reactions laughter / screaming / gasps in the captions and shouted lines, exact to the second
  chat      how fast and how amused chat was at the best places (one short question to YouTube for each place, not more: 80 a stream got us blocked)
Every place comes with its words, chat lines and risky words. The numbers only make the shortlist: READ the words and choose the clips that
have a set-up and a punchline a stranger understands. Parts used in earlier jobs are marked.
"""
import argparse, concurrent.futures as cf, json, re, subprocess, sys, time
from pathlib import Path
import numpy as np
import ddcore as d
from risk import scan, shown

TAGS = {"laughter": 1.0, "crying and laughter": 1.4, "screaming": 1.4, "gasps": 1.0, "crying": .6, "groaning": .5, "singing": .5, "sighs and gasps": .6}
SHOUT = re.compile(r"\b(oh my (?:god|gosh)|what the|no way|what\?+|bro what|are you (?:serious|kidding|stupid)|holy|i'?m dead|no no no|let'?s go|why would|get out|you'?re banned|banned|scammed|stole)\b", re.I)
FUN = re.compile(r"\b(?:l+o+l+|lma+o+|lmf\w*|x+d+|(?:ha){2,}h?|ah?ha\w*ha\w*|bruh+|omg+|no way|wtf|dead|w{3,}|l{3,}|clip(?: it)?|rip|crazy|insane)\b|loudly_crying|skull|joy|rofl", re.I)


def vid(u, must=True):
    """YouTube's id of a link. must=False: None for another site (Twitch ...), whose footage works too, only without YouTube's captions"""
    m = re.search(r"(?:v=|live/|youtu\.be/|shorts/|^)([\w-]{11})(?:[&?#/]|$)", u) if must or not re.search(r"://(?!(?:www\.|m\.)?youtu)", u or "") else None
    return m.group(1) if m else sys.exit(f"not a YouTube link: {u}") if must else None
def hms(t): t = int(max(0, t)); return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}"


def get(v, D, redo=False):
    info, sub = D / "s.info.json", D / "s.en-orig.json3"
    if (redo or not info.exists() or not list(D.glob("s*.json3"))) and d.youtube_says_stop():
        if not info.exists(): sys.exit(d.youtube_says_stop())
    elif redo or not info.exists() or not list(D.glob("s*.json3")):
        r = subprocess.run([d.PY, "-I", "-m", "yt_dlp", "--js-runtimes", "node:" + d.NODE, "--no-playlist", "--no-progress", "--socket-timeout", "30", "--skip-download", "--write-info-json", "--write-auto-subs", "--sub-langs", "en-orig",
                            "--sub-format", "json3", "-o", str(D / "s.%(ext)s"), "https://www.youtube.com/watch?v=" + v], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240); d.youtube_says_stop(r.stderr)
        if not info.exists(): sys.exit("YouTube did not give the stream's data: " + r.stderr[-400:])
    I = json.loads(info.read_text(encoding="utf-8")); f = sub if sub.exists() else next(iter(D.glob("s*.json3")), None); W = []
    if f:
        for e in json.loads(f.read_text(encoding="utf-8")).get("events", []):
            for s in e.get("segs", []):
                w = s["utf8"].replace("\xa0", " ").strip()
                if w: W.append(((e["tStartMs"] + s.get("tOffsetMs", 0)) / 1000, w))
    return I, sorted(W)


class Chat:
    """chat replay, straight at the wanted second (downloading all of it takes over an hour for a long stream)"""
    def __init__(self, v):
        import yt_dlp
        self.y, self.R = yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}), yt_dlp.networking.Request; p = self.ask("https://www.youtube.com/watch?v=" + v); g = lambda rx: (re.search(rx, p) or [None, None])[1]
        self.key, self.ver, self.cont = g(r'"INNERTUBE_API_KEY":"([^"]+)"'), g(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"'), g(r'"liveChatRenderer":\{"continuations":\[\{"reloadContinuationData":\{"continuation":"([^"]+)"')

    def ask(self, u, data=None, **h):
        for n in range(4):                               # the line drops requests now and then
            try: return self.y.urlopen(self.R(u, data=data, headers=h)).read().decode("utf-8", "replace")
            except Exception as e:
                if d.youtube_says_stop(e) or n == 3: raise
                time.sleep(1.5 * (n + 1))

    def at(self, t):
        b = json.dumps({"context": {"client": {"clientName": "WEB", "clientVersion": self.ver}}, "continuation": self.cont, "currentPlayerState": {"playerOffsetMs": str(int(t * 1000))}}).encode(); out = {}
        try: j = json.loads(self.ask("https://www.youtube.com/youtubei/v1/live_chat/get_live_chat_replay?key=" + self.key, b, **{"content-type": "application/json"}))
        except Exception as e:
            if d.youtube_says_stop(e): raise
            self.lost = getattr(self, "lost", 0) + 1; return out
        for a in j.get("continuationContents", {}).get("liveChatContinuation", {}).get("actions", []):
            q = a.get("replayChatItemAction") or {}; s = int(q.get("videoOffsetTimeMsec", 0)) / 1000
            for x in q.get("actions", []):
                m = x.get("addChatItemAction", {}).get("item", {}).get("liveChatTextMessageRenderer")
                if m and s > 1: out[m["id"]] = (s, "".join(r.get("text") or (r.get("emoji", {}).get("shortcuts") or [""])[0] for r in m.get("message", {}).get("runs", [])))
        return out


def bump(ts, ws, n, back, ahead):
    """per second: weight of everything within `back` s before and `ahead` s after"""
    x = np.zeros(n + 1); [x.__setitem__(min(n, int(t)), x[min(n, int(t))] + w) for t, w in zip(ts, ws)]; c = np.r_[0, np.cumsum(x)]; i = np.arange(n); return c[np.minimum(n, i + ahead)] - c[np.maximum(0, i - back)]


def curves(I, W):
    n = int(I["duration"]); H = I.get("heatmap") or []; heat = None
    if H:
        v = np.array([h["value"] for h in H]); m = np.array([np.median(v[max(0, i - 8):i + 9]) for i in range(len(v))]); u = v / (m + .15) + v; u[0] = min(u[0], np.median(u)); mid = [(h["start_time"] + h["end_time"]) / 2 for h in H]      # local peaks count, not only the big ones; everybody sees second 0
        heat = np.interp(np.arange(n), mid, u); heat = np.argsort(np.argsort(heat)) / n
    ts, ws = [], []
    for t, w in W:
        for tag in re.findall(r"\[([^\]]+)\]", w):
            if tag.strip() in TAGS: ts.append(t); ws.append(TAGS[tag.strip()])
    text = " ".join(w for _, w in W); at = np.cumsum([0] + [len(w) + 1 for _, w in W])
    for m in SHOUT.finditer(text): ts.append(W[int(np.searchsorted(at, m.start(), "right")) - 1][0]); ws.append(.35)
    react = bump(ts, ws, n, 20, 20); return n, heat, react / (react.max() or 1)


def pick(score, k, gap=75):
    s = score.copy(); out = []
    while len(out) < k and s.max() > 0: i = int(s.argmax()); out.append(i); s[max(0, i - gap):i + gap] = 0
    return out


def used():
    out = []
    for f in d.JOBS.glob("*/job.json"):
        try: j = json.loads(f.read_text(encoding="utf-8")); v = vid(j["stream"], False); out += [(v, j["start"], j["end"], f.parent.name)] if v else []
        except (KeyError, ValueError): pass
    return out


def ideas(url, top=None, redo=False, chat=True):
    """top: 30 places. Tested on 12 clips that became Shorts: without the replay curve 12 places held 3 of them, 30 places held 10 (chance 3.8)"""
    v = vid(url); D = d.JOBS / "_streams" / v; D.mkdir(parents=True, exist_ok=True); t0 = time.time(); I, W = get(v, D, redo); n, heat, react = curves(I, W); base = react if heat is None else .5 * heat + .5 * react; base[:60] = 0; base[max(0, n - 60):] = 0; top = top or 30
    if not W and heat is None: sys.exit("no captions and no replay curve yet: YouTube needs some hours after a stream, try again later")
    short = pick(base, top); C, note = {}, ""
    if chat and d.youtube_says_stop(): chat, note = False, "chat not used: " + d.youtube_says_stop()
    if chat:
        try:
            c = Chat(v)
            if not c.cont: raise RuntimeError("chat replay is off for this stream")
            with cf.ThreadPoolExecutor(3) as ex:
                for g in ex.map(c.at, sorted({int(t + 10) for t in short})): C.update(g)
            if getattr(c, "lost", 0): note = f"{c.lost} chat questions got no answer"
        except Exception as e: note = f"chat not used ({type(e).__name__}: {str(e)[:80]})"
    msgs = sorted(C.values()); rows = []; mt = np.array([m[0] for m in msgs]) if msgs else np.zeros(0)
    for t in short:
        near = [m for m in msgs if t - 5 <= m[0] <= t + 35]; fun = sum(bool(FUN.search(m[1])) for m in near); rows.append(dict(t=t, base=float(base[t]), heat=None if heat is None else float(heat[t]), react=float(react[t]), chat=len(near), fun=fun, near=near))
    big = max([r["fun"] for r in rows] or [0]) or 1
    for r in rows: r["score"] = r["base"] + (.4 * r["fun"] / big if msgs else 0)
    rows.sort(key=lambda r: -r["score"]); rows = rows[:top]; U = [u for u in used() if u[0] == v]; ch = I.get("chapters") or []
    out = [f"# {I.get('title')} - {I.get('upload_date')} - {hms(n)}", f"https://www.youtube.com/watch?v={v}", f"signals: {'replays, ' if heat is not None else 'NO replay curve yet, '}{'reactions, ' if W else 'NO captions yet, '}{f'chat ({len(msgs)} messages at the best places)' if msgs else 'no chat'}" + (f"; {note}" if note else ""), "Read ALL places: the best one is often not near the top. The order is only a guide.", ""]
    for k, r in enumerate(rows, 1):
        a, b = r["t"] - 50, r["t"] + 35; w = [x for x in W if a <= x[0] <= b]; bad = {(l, shown(q)) for l, q in scan(" ".join(x[1] for x in w))} | {(l + " in chat", shown(q)) for _, m in r["near"] for l, q in scan(m) if l == "stop"}; u = [x[3] for x in U if x[1] < b and x[2] > a]
        out += [f"## {k}. around {hms(r['t'])}  score {r['score']:.2f}  " + (f"replays better than {r['heat'] * 100:.0f} % of the stream, " if r["heat"] is not None else "") + f"reactions {r['react']:.2f}, chat {r['chat']} messages / {r['fun']} amused" + (f"  ALREADY USED: {', '.join(u)}" if u else "")]
        c = next((x["title"] for x in ch if x["start_time"] <= r["t"] < x["end_time"]), None); out += [f"chapter: {c}"] if c else []; out += ["risky: " + ", ".join(f"{q} ({l})" for l, q in sorted(bad))] if bad else []
        line, last = [], None
        for t, x in w:
            if last is None or t - last >= 8: line.append(f"\n{hms(t)} "); last = t
            line.append(shown(x) if any(l == "stop" for l, _ in scan(x)) else x)
        fun = [m for m in r["near"] if FUN.search(m[1])]; out += ["".join(q if q.startswith("\n") else q + " " for q in line).strip(), "chat: " + " / ".join(m[1][:50] for m in (fun or r["near"])[:8] if not scan(m[1])), ""]
    (D / "IDEAS.md").write_text("\n".join(out), encoding="utf-8"); (D / "ideas.json").write_text(json.dumps([{k: x for k, x in r.items() if k != "near"} for r in rows]), encoding="utf-8"); return D / "IDEAS.md", rows, time.time() - t0


def secs(t): return sum(float(x) * 60 ** i for i, x in enumerate(reversed(t.split(":"))))


def read(url, a, b, pause=.9):
    """the words between two times, a new line at every change of speaker or pause; the pause is shown because something may be SEEN there"""
    D = d.JOBS / "_streams" / vid(url); D.mkdir(parents=True, exist_ok=True); I, W = get(vid(url), D); line, start, last, out = [], None, None, []
    for t, w in [x for x in W if secs(a) <= x[0] <= secs(b)]:
        if line and (w.startswith(">>") or t - last > pause): out.append((start, " ".join(line), t - last)); line = []
        if not line: start = t
        line.append(shown(w) if any(l == "stop" for l, _ in scan(w)) else w); last = t
    if line: out.append((start, " ".join(line), 0))
    return [f"{hms(s)}.{int(s % 1 * 10)}  {x}" + (f"   [{g:.1f} s nothing said]" if g > 2 else "") for s, x, g in out]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("stream"); ap.add_argument("--top", type=int); ap.add_argument("--redo", action="store_true"); ap.add_argument("--no-chat", action="store_true"); ap.add_argument("--read", nargs=2, metavar=("FROM", "TO")); a = ap.parse_args()
    if a.read: print("\n".join(read(a.stream, *a.read))); sys.exit()
    f, rows, s = ideas(a.stream, a.top, a.redo, not a.no_chat)
    print(f"{f}  ({s:.0f} s)"); [print(f"  {hms(r['t'])}  score {r['score']:.2f}  replays {r['heat'] if r['heat'] is None else round(r['heat'], 2)}  reactions {r['react']:.2f}  chat {r['chat']}/{r['fun']}") for r in rows]
