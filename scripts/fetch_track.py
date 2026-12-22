"""fetch_track.py "<title> - <artist>" [--kind music|sfx] [--added <added.wav> [--mix <reference>]] [--url URL] [--max-dur 600] [--tries 5]
Finds a missing song/effect on YouTube and saves it as MP3 in the media library (source logged in _downloads_manifest.json).
With --added it LISTENS before keeping: every candidate (original, slowed, sped up...) is matched against the sound the
editor added, the best real match stays, the others are deleted again. Nothing matches -> nothing is kept, exit code 3.
(Wrong versions cost three edits before: a live take, a slowed "best part" edit, another recording of the same piece.)
YouTube audio can draw a Content ID claim on upload; the manifest keeps the source.
"""
import argparse, concurrent.futures as cf, datetime, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
import ddcore as d

SR = 8000


def yt(args, timeout=240):
    r = subprocess.run([d.PY, "-I", "-X", "utf8", "-m", "yt_dlp", "--ffmpeg-location", str(Path(d.FF).parent), "--no-progress", "--no-warnings", "--socket-timeout", "30", "--js-runtimes", "node:" + d.NODE, *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode and not r.stdout.strip(): raise RuntimeError(r.stderr[-400:])
    return r.stdout.strip().splitlines()


def search(q, n, maxdur):
    out = []
    for l in yt(["--flat-playlist", "--print", "%(id)s\t%(duration)s\t%(channel)s\t%(title)s", f"ytsearch{n}:{q}"], 90):
        p = l.split("\t")
        if len(p) == 4 and p[1] not in ("NA", "None") and 1 <= float(p[1]) <= maxdur: out.append(dict(id=p[0], dur=float(p[1]), channel=p[2], title=p[3]))
    return out


def match(song, X):
    """how surely `song` is in X: (share-of-time weighted r, offset); real songs repeat ONE offset in window after window"""
    from sounds import find_songs, polish
    s = d.audio(song, SR)
    if len(s) < 3 * SR: return 0.0, None
    f, _ = polish(X, {"s": s}, find_songs(X, {"s": s}))
    if not f: return 0.0, None
    b = max(f, key=lambda z: (z["end"] - z["start"]) * z["r_best"]); return b["r_best"] * min(1, (b["end"] - b["start"]) / 4), b


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("name"); ap.add_argument("--kind", default="music", choices=["music", "sfx"]); ap.add_argument("--added"); ap.add_argument("--url"); ap.add_argument("--max-dur", type=float); ap.add_argument("--tries", type=int, default=5)
    a = ap.parse_args(); md = a.max_dur or (600 if a.kind == "music" else 30); safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", a.name).strip(" ."); final = d.LIBRARY / (safe + ".mp3")
    if final.exists() and not a.url: print(json.dumps(dict(saved=str(final), note="already in the library"), ensure_ascii=False)); return
    if a.url: C = [dict(id=a.url, dur=0, channel="", title=a.name)]
    else:
        qs = [a.name] if a.kind == "sfx" or not a.added else [a.name, a.name + " slowed", a.name + " sped up"]; seen = {}
        with cf.ThreadPoolExecutor(3) as ex:
            for k, L in enumerate(ex.map(lambda q: search(q, 6, md), qs)):
                for i, c in enumerate(L): seen.setdefault(c["id"], dict(c, rank=i + k * 1.5 - 3 * c["channel"].endswith("- Topic")))
        C = sorted(seen.values(), key=lambda c: c["rank"])[:a.tries if a.added else 1]
    if not C: sys.exit("nothing found on YouTube")
    tmp = Path(tempfile.mkdtemp(prefix="ddtrack_"))
    try:
        def get(c):
            try: yt(["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "0", "-o", str(tmp / f"{C.index(c)}.%(ext)s"), c["id"] if "http" in c["id"] else "https://www.youtube.com/watch?v=" + c["id"]]); p = tmp / f"{C.index(c)}.mp3"; return p if p.exists() else None
            except Exception as e: c["error"] = str(e)[-160:]; return None
        with cf.ThreadPoolExecutor(3) as ex: files = list(ex.map(get, C))
        if a.added:
            X = d.audio(a.added, SR)
            for c, p in zip(C, files): r, b = match(p, X) if p else (0.0, None); c["match"] = round(r, 2); c["where"] = b and dict(start=b["start"], end=b["end"], song_time_at_start=b["song_time_at_start"], gain=b["gain"])
            order = sorted(range(len(C)), key=lambda i: -C[i]["match"] + .02 * C[i]["rank"]); w = order[0]
            if C[w]["match"] < .3: print(json.dumps(dict(saved=None, note="no upload matches the reference", tried=C), indent=1, ensure_ascii=False)); sys.exit(3)
        else: w = next((i for i, p in enumerate(files) if p), None)
        if w is None or not files[w]: sys.exit("download failed: " + str([c.get("error") for c in C]))
        if final.exists(): final = d.LIBRARY / f"{safe} ({C[w]['id'][-11:]}).mp3"
        shutil.move(files[w], final); mf = d.LIBRARY / "_downloads_manifest.json"
        try: M = json.loads(mf.read_text(encoding="utf-8"))
        except Exception: M = []
        e = dict(file=final.name, query=a.name, source_url=C[w]["id"] if "http" in C[w]["id"] else "https://www.youtube.com/watch?v=" + C[w]["id"], title=C[w]["title"], channel=C[w]["channel"], fetched=str(datetime.date.today()), match=C[w].get("match"))
        if isinstance(M, list): M.append(e)
        else: M.setdefault("downloads", []).append(e) if not all(isinstance(v, dict) for v in M.values()) else M.__setitem__(final.name, e)
        mf.write_text(json.dumps(M, indent=1, ensure_ascii=False), encoding="utf-8"); print(json.dumps(dict(saved=str(final), picked=C[w], tried=[(c["title"][:50], c.get("match")) for c in C]), indent=1, ensure_ascii=False))
    finally: shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__": main()
