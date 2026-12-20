"""Download a missing music track / SFX into the user's media library (auto, no prompt) and log it.

usage: fetch_track.py "<title> - <artist or description>" [--kind music|sfx] [--url URL] [--max-dur 600]
Searches YouTube (ytsearch5), prefers "- Topic" / official-audio uploads whose duration fits, downloads best
audio as MP3 into the library, and appends source + URL to <library>\\_downloads_manifest.json.
Prints the saved path. Skips the download if a file with the same name already exists.
Note: tracks ripped from YouTube can trigger Content ID claims on upload - the manifest keeps the source so
the user can check.
"""
import argparse, json, os, re, subprocess, sys, datetime
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import settings as _S

LIB = _S.LIBRARY
PY = _S.PY
FFDIR = str(Path(_S.FF).parent)

ap = argparse.ArgumentParser(); ap.add_argument("query"); ap.add_argument("--kind", default="music")
ap.add_argument("--url"); ap.add_argument("--max-dur", type=float, default=600)
a = ap.parse_args()
safe = re.sub(r'[<>:"/\\|?*]', "_", a.query).strip()
LIB.mkdir(parents=True, exist_ok=True)
out = LIB / f"{safe}.mp3"
if out.exists():
    print(out); sys.exit(0)
url = a.url
if not url:
    res = subprocess.run([PY, "-I", "-m", "yt_dlp", "--flat-playlist", "--print", "%(id)s\t%(title)s\t%(duration)s\t%(channel)s",
                          f"ytsearch5:{a.query}"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                         env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}).stdout.strip().splitlines()
    cands = []
    for line in res:
        vid, title, dur, ch = (line.split("\t") + ["", "", "", ""])[:4]
        try: dur = float(dur)
        except ValueError: dur = 0
        if dur and dur > a.max_dur: continue
        score = (2 if ch.endswith("- Topic") else 0) + (1 if re.search(r"official audio|no copyright|sound effect", title, re.I) else 0)
        score += sum(w.lower() in title.lower() for w in re.findall(r"\w+", a.query)) / 5
        cands.append((score, vid, title, ch))
    if not cands: sys.exit("no candidate found")
    cands.sort(reverse=True); _, vid, title, ch = cands[0]
    url = f"https://www.youtube.com/watch?v={vid}"
subprocess.run([PY, "-I", "-m", "yt_dlp", "-q", "--no-warnings", "--ffmpeg-location", FFDIR, "-x", "--audio-format", "mp3",
                "--audio-quality", "0", "-o", str(LIB / f"{safe}.%(ext)s"), url], check=True)
man = LIB / "_downloads_manifest.json"
log = json.loads(man.read_text(encoding="utf-8-sig")) if man.exists() else []
if isinstance(log, dict): log = [log]
log.append({"file": out.name, "kind": a.kind, "query": a.query, "url": url, "downloaded": datetime.datetime.now().isoformat(timespec="seconds")})
man.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
print(out)
