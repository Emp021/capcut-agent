"""sfxbank.py : effects nobody could name yet, kept until somebody does.  -> <jobs>/_sounds/bank.json + short .wav files
  scan <job>                 (sounds.py does it by itself) stores every unexplained loud hit; the same sound in another video is recognised
  list                       what is still unnamed, the ones heard in most videos first
  find <id> "<words>"        searches YouTube for that effect, LISTENS to the results and keeps only one that really is this sound
  name <id> "<name>" [--file F] [--use "<library file>"]   name it by ear; with a clean file it goes into the library and is found by itself from
                             then on; --use = the library sound to take as long as there is no clean file
  todo                       searches YouTube for every named sound that has no clean file yet (not during a pause)
  page [id ...]              LISTEN.html: the unnamed sounds worth asking about (on a flash, or heard in two videos), for the user's ears
  drop <id>                  it was no effect (game noise, a voice)
"""
import argparse, json, re, shutil, sys, tempfile
from pathlib import Path
import numpy as np
import ddcore as d

SR = 8000; B = d.JOBS / "_sounds"


def load(): f = B / "bank.json"; return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
def store(K): B.mkdir(parents=True, exist_ok=True); (B / "bank.json").write_text(json.dumps(K, indent=1, ensure_ascii=False), encoding="utf-8")


def cut(x, t):
    """the hit without what comes after it: from 40 ms before to where it has died down (0.15-1.2 s)"""
    a = max(0, int((t - .04) * SR)); y = x[a:a + int(1.24 * SR)]; n = SR // 50; e = np.array([d.db(y[i:i + n]) for i in range(0, max(1, len(y) - n), n)])
    if len(e) < 8: return y
    top = int(e[:12].argmax()); low = np.flatnonzero(e[top:] < e.max() - 26); return y[:max(int(.15 * SR), (top + (int(low[0]) if len(low) else len(e))) * n)]


def like(a, b):
    """how much two hits are the same sound (the shorter one searched in the longer one, both ways of phase)"""
    a, b = (a, b) if len(a) <= len(b) else (b, a); m = min(len(a), int(.6 * SR)); return float(np.abs(d.xcorr(np.pad(b, int(.1 * SR)), a[:m], 2e-2)).max())


def held_note(y):
    """(ms one frequency is held, its share of the sound): music leaves notes behind, effects mostly do not"""
    n, h = 1024, 320; P, S = [], []; f = np.fft.rfftfreq(4096, 1 / SR)
    for a in range(0, max(1, len(y) - n), h):
        z = y[a:a + n]; sp = np.abs(np.fft.rfft(z * np.hanning(len(z)), 4096)); sp[f < 180] = 0; k = int(sp.argmax()); P.append(f[k]); S.append(float(np.sum(sp[np.abs(f - f[k]) < 20] ** 2) / (np.sum(sp ** 2) + 1e-9)))
    run = best = 0
    for i in range(1, len(P)): run = run + 1 if abs(P[i] - P[i - 1]) < .02 * P[i] and S[i] > .3 else 0; best = max(best, run)
    return best * 40, float(np.median(S)) if S else 0.0


def kind(t, left, ref, raw, c, song_missing):
    """what a loud leftover really is: "stream" (the game or a voice, badly taken out), "cut" (a click at a cut), "note" (music) or "effect" """
    q = cut(left, t); at = int((t + c["offset"]) * SR); near = raw[max(0, at - 2400):at + len(q) + 2400]
    if len(near) > len(q) and like(q, near) >= .75: return "stream"
    ms, share = held_note(q)
    if ms >= 240 and share >= .5 and song_missing: return "note"
    lv = lambda x, a: np.array([d.db(x[max(0, int((a + i * .05) * SR)):max(1, int((a + (i + 1) * .05) * SR))]) for i in range(-1, 6)]); L, R, X = lv(ref, t), lv(raw, t + c["offset"]), lv(left, t); k = np.flatnonzero(L > L.max() - 4)
    if np.median((L - X)[k]) >= 6 and np.median((L - R)[k]) < 8: return "stream"      # most of it went away with the stream: only a rest is left
    if min(abs(t - c["start"]), abs(t - c["end"])) < .035 and X[1:3].max() - X[4:].max() > 12: return "cut"      # a click: gone after a tenth of a second
    return "effect"


def sort_hits(W, S, J=None):
    """{second: kind} for every unexplained hit"""
    J = J or json.loads((W / "cuts.json").read_text(encoding="utf-8")); left = d.audio(W / "left.wav", SR); r = next((f for f in W.resolve().parent.glob("reference.*") if f.suffix in (".webm", ".mp4", ".mkv")), None); ref = d.audio(r, SR); raws = {}; out = {}
    for t in S["unexplained_hits"]:
        c = next((c for c in J["cuts"] if c["start"] <= t < c["end"]), J["cuts"][-1])
        if c["raw"] not in raws: raws[c["raw"]] = d.audio(J["raws"][c["raw"]], SR)
        out[t] = kind(t, left, ref, raws[c["raw"]], c, any(a <= t <= b for a, b in S.get("gaps_without_song", [])))
    return out


def scan(job, quiet=False):
    J = Path(job); W = J if J.name == "work" else J / "work"; J = W.resolve().parent; S = json.loads((W / "sounds.json").read_text(encoding="utf-8")); K = load(); out = []
    if not S["unexplained_hits"] or J.parent.resolve() != d.JOBS.resolve(): return []      # a test copy elsewhere must not count as another video
    left = d.audio(W / "left.wav", SR); A = {i: d.audio(B / f"{i}.wav", SR) for i in K if (B / f"{i}.wav").exists()}; ref = next((f for f in J.glob("reference.*") if f.suffix in (".webm", ".mp4", ".mkv")), None); G = sort_hits(W, S); n = {k: [t for t in G if G[t] == k] for k in ("stream", "cut", "note")}
    if n["stream"] or n["cut"]: print(f"  no effects after all: {len(n['stream'])} from the stream itself, {len(n['cut'])} at a cut")
    if n["note"]: print(f"  {len(n['note'])} are notes of music nobody has identified yet ({', '.join(f'{t:.1f}' for t in n['note'])}): find the SONG, not effects")
    for t in n_effect(G):
        q = cut(left, t); best = max(((like(q, a), i) for i, a in A.items()), default=(0, None)); here = [J.name, round(t, 2)]
        if best[0] >= .6: i = best[1]
        else:
            i = f"s{max([int(k[1:]) for k in K] or [0]) + 1:03d}"; K[i] = dict(name=None, state="unnamed", seen=[]); A[i] = q; B.mkdir(parents=True, exist_ok=True); d.write_wav(B / f"{i}.wav", q, SR)
            if ref: d.run([d.FF, "-v", "error", "-y", "-ss", f"{max(0, t - .5):.2f}", "-t", "2.5", "-i", ref, "-vn", B / f"{i}_in_the_video.mp3"], 60)
        if here not in K[i]["seen"]: K[i]["seen"].append(here)
        out.append((t, i, K[i]))
    store(K); return out


def n_effect(G): return [t for t in G if G[t] == "effect"]


def say(rows):
    for t, i, k in rows:
        n = len({s[0] for s in k["seen"]}); print(f"  {t:7.2f}  {i}  " + (f"\"{k['name']}\"" + ("" if k["state"] == "library" else (f" -> use {k['use']} (stand-in, no clean file yet)" if k.get("use") else " (no clean file yet)")) if k["name"] else "no effect, dropped before" if k["state"] == "dropped" else f"unnamed, heard in {n} video(s)" + ("  << worth a question: sfxbank.py page" if worth(k) else "")))


def worth(k):
    """is this sound worth a question? It sits on a flash, or it came back in another video"""
    if k["name"] or k["state"] == "dropped": return False
    if len({s[0] for s in k["seen"]}) >= 2: return True
    for job, t in k["seen"]:
        f = d.JOBS / job / "work" / "flashes.json"
        if f.exists() and any(abs(x["at"] - t) < .15 for x in json.loads(f.read_text(encoding="utf-8"))): return True
    return False


def page(ids=None):
    import base64, html
    K = load(); ids = ids or [i for i, k in K.items() if worth(k)]; rows = []
    if not ids: print("no sound is worth a question"); return None
    b = lambda p, m: f"data:audio/{m};base64," + base64.b64encode(p.read_bytes()).decode()
    for i in ids:
        k = K[i]; job, t = k["seen"][0]; v, w = B / f"{i}_in_the_video.mp3", B / f"{i}.wav"; pic = ""
        ref = next((f for f in (d.JOBS / job).glob("reference.*") if f.suffix in (".webm", ".mp4", ".mkv")), None)
        if ref:
            j = B / f"{i}.jpg"; r = d.run([d.FF, "-v", "error", "-y", "-ss", f"{t + .1:.2f}", "-i", ref, "-frames:v", "1", "-vf", "scale=220:-2", j], 60)
            if j.exists(): pic = f'<img alt="The picture at that moment" src="data:image/jpeg;base64,{base64.b64encode(j.read_bytes()).decode()}">'
        rows.append(f'<section>{pic}<div><h2>{i}</h2><p>{html.escape(job)}, at {t:.1f} seconds' + (f", heard in {len({s[0] for s in k['seen']})} videos" if len({s[0] for s in k["seen"]}) > 1 else "") + "</p>" + (f'<label>In the video, half a second in<audio controls src="{b(v, "mpeg")}"></audio></label>' if v.exists() else "") + f'<label>Only the sound, rough<audio controls src="{b(w, "wav")}"></audio></label></div></section>')
    out = B / "LISTEN.html"; out.write_text("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Which sound is this?</title>
<style>body{font:17px/1.5 system-ui,sans-serif;max-width:640px;margin:0 auto;padding:32px 20px;background:#f6f5f2;color:#1d1c1a}h1{font-size:26px;margin:0 0 6px}h2{font-size:21px;margin:0}section{display:flex;gap:20px;padding:22px 0;border-top:1px solid #d5d2ca;align-items:flex-start}img{width:120px;border-radius:6px;flex:none}p{margin:2px 0 12px;color:#56534d}label{display:block;margin:0 0 12px;font-size:15px}audio{display:block;width:100%;margin-top:4px}section div{flex:1;min-width:0}@media(prefers-color-scheme:dark){body{background:#1b1a18;color:#eceae5}p{color:#aaa69e}section{border-color:#3a3833}}</style>
<h1>Which sound is this?</h1><p>Listen, then tell Claude the number and the name, for example: "s002 is a cash sound". "No idea" or "nothing special" helps too.</p>""" + "".join(rows) + "</html>", encoding="utf-8"); print(f"{out}  ({len(ids)} sounds)"); return out


def find(i, words, tries=6):
    from fetch_track import search, yt
    if d.youtube_says_stop(): print(d.youtube_says_stop()); return False
    K = load(); q = d.audio(B / f"{i}.wav", SR); C = search(words + " sound effect", tries, 30); tmp = Path(tempfile.mkdtemp(prefix="ddsfx_")); best = (0, None, None)
    try:
        for n, c in enumerate(C):
            try: yt(["-f", "ba/b", "-x", "--audio-format", "mp3", "-o", str(tmp / f"{n}.%(ext)s"), "https://www.youtube.com/watch?v=" + c["id"]], 60)
            except Exception as e: print(f"  not loaded: {c['title'][:50]} ({str(e)[:60]})"); continue
            r = like(q, d.audio(tmp / f"{n}.mp3", SR)); print(f"  {r:.2f}  {c['title'][:70]}"); best = max(best, (r, n, c), key=lambda z: z[0])
        if best[0] < .55: print("none of them is this sound, nothing kept"); return False
        return name(i, words, tmp / f"{best[1]}.mp3", "https://www.youtube.com/watch?v=" + best[2]["id"], best[0])
    finally: shutil.rmtree(tmp, ignore_errors=True)


def name(i, text, file=None, source=None, r=None, use=None):
    K = load(); k = K[i]; k["name"] = text; k["state"] = "named"
    if use:
        m = [f.name for f in d.LIBRARY.iterdir() if f.name.lower().startswith(use.lower())]
        if len(m) != 1: sys.exit(f"'{use}' fits {len(m)} library files")
        k["use"] = m[0]
    if file:
        r = like(d.audio(B / f"{i}.wav", SR), d.audio(file, SR)) if r is None else r; dst = d.LIBRARY / (re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text) + Path(file).suffix)
        if r < .45: print(f"careful: this file matches the heard sound only {r:.2f}; not copied. Check it by ear"); store(K); return False
        if dst.exists(): print(f"already in the library: {dst.name}")
        else: shutil.copy2(file, dst)
        k.update(state="library", file=dst.name, match=round(r, 2), source=source); print(f"in the library: {dst.name} (match {r:.2f})")
    store(K); return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("do", choices=["scan", "list", "find", "name", "page", "todo", "drop"]); ap.add_argument("what", nargs="?"); ap.add_argument("text", nargs="?"); ap.add_argument("--file"); ap.add_argument("--use"); a = ap.parse_args()
    if a.do == "scan": say(scan(Path(a.what) if Path(a.what).is_absolute() else d.JOBS / a.what))
    elif a.do == "list": K = load(); [print(f"{i}  {k['state']:8s} {k['name'] or '':30s} " + ", ".join(f"{s[0][:24]} {s[1]}" for s in k["seen"][:4])) for i, k in sorted(K.items(), key=lambda z: -len({s[0] for s in z[1]["seen"]})) if k["state"] != "dropped"]
    elif a.do == "page": page([x for x in (a.what, a.text) if x])
    elif a.do == "find": sys.exit(not find(a.what, a.text))
    elif a.do == "name": sys.exit(not name(a.what, a.text, a.file, use=a.use))
    elif a.do == "todo":
        for i, k in load().items():
            if k["state"] == "named" and not d.youtube_says_stop(): print(i, k["name"]); find(i, k["name"])
        if d.youtube_says_stop(): print(d.youtube_says_stop())
    else: K = load(); K[a.what]["state"] = "dropped"; store(K)
