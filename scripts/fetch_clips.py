"""Fetch both inputs of an edit job from links:
  the finished reference Short (whole video) and the raw slice of the stream VOD around the given timestamps.

usage: fetch_clips.py --ref <short URL> --stream <VOD URL> --start 1:23:45 --end 1:34:10 [--pad 20] [--cookies chrome]

- Raw: highest resolution/fps the VOD offers (1440p if it exists), VP9/H.264 preferred over AV1 (CapCut decode safety),
  only the section start-pad .. end+pad is downloaded (--download-sections, no re-encode, so the slice snaps
  outward to keyframes - harmless, it is padded anyway).
- Reference: best quality, plus its .info.json (title/description often name the music -> check before Shazam).
- Output folder: <jobs_dir>/<reference title>/ (jobs_dir from settings; files must stay there: the CapCut
  draft points at them by path).  Prints a JSON summary with paths, resolution, fps, duration and the raw's
  stream offset (raw t=0 == stream time 'raw_stream_start').
--cookies <browser> only when the user says the VOD needs a login (members-only / age-restricted).
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import settings as _S

PY = _S.PY
FF = Path(_S.FFPROBE).parent   # folder holding ffmpeg + ffprobe
ROOT = _S.JOBS
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def secs(t):
    t = t.strip().lower()
    if re.fullmatch(r"[\d.]+", t): return float(t)
    if ":" in t:
        v = 0.0
        for p in t.split(":"): v = v * 60 + float(p)
        return v
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", t)
    if not m or not any(m.groups()): raise SystemExit(f"bad time: {t}")
    h, mi, s = (float(x) if x else 0.0 for x in m.groups()); return h * 3600 + mi * 60 + s


def ytdlp(args):
    r = subprocess.run([PY, "-I", "-m", "yt_dlp", "--ffmpeg-location", str(FF), "--no-playlist", "--no-progress",
                        # 2026-12-19: YouTube JS challenges need a runtime + yt-dlp-ejs (pinned 0.8.0 for yt-dlp 2026.11.23)
                        "--js-runtimes", "node:" + _S.NODE, *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV)
    if r.returncode: raise SystemExit(f"yt-dlp failed:\n{r.stderr[-2000:]}")
    return r.stdout


def probe(p):
    r = subprocess.run([_S.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,codec_name:format=duration", "-of", "json", str(p)],
                       capture_output=True, text=True, encoding="utf-8")
    j = json.loads(r.stdout); s = j["streams"][0]; n, d = s["r_frame_rate"].split("/")
    # 2026-12-16: a --download-sections slice came out with its audio stream starting 0.388 s after its video.
    # Audio-only tools (cutmap/refine/residual) decode audio from sample 0, so their raw offsets are short by
    # this amount -> add AUDIO_LEAD to every raw offset before writing CUTS (CapCut plays by timestamps).
    st = {}
    for kind in ("v", "a"):
        q = subprocess.run([_S.FFPROBE, "-v", "error", "-select_streams", f"{kind}:0", "-show_entries",
                            "stream=start_time", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
        try: st[kind] = float(q.stdout.strip().splitlines()[0])
        except (ValueError, IndexError): st[kind] = 0.0
    lead = round(st["a"] - st["v"], 3)
    out = {"width": s["width"], "height": s["height"], "fps": round(int(n) / int(d), 3), "codec": s["codec_name"],
           "duration": round(float(j["format"]["duration"]), 3), "AUDIO_LEAD": lead}
    if abs(lead) > 0.001:
        print(f"WARNING {p}: audio starts {lead:+.3f} s after video -> add {lead:+.3f} to every audio-derived raw offset",
              file=sys.stderr)
    return out


ap = argparse.ArgumentParser()
ap.add_argument("--ref", required=True); ap.add_argument("--stream", required=True)
ap.add_argument("--start", required=True); ap.add_argument("--end", required=True)
ap.add_argument("--pad", type=float, default=20.0); ap.add_argument("--cookies")
a = ap.parse_args()
s0, e0 = secs(a.start), secs(a.end)
if e0 <= s0: raise SystemExit("end must be after start")
s, e = max(0.0, s0 - a.pad), e0 + a.pad
ck = ["--cookies-from-browser", a.cookies] if a.cookies else []

title = ytdlp([*ck, "--print", "%(title)s", a.ref]).strip().splitlines()[-1]
safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip(" .") or "job"
out = ROOT / safe; out.mkdir(parents=True, exist_ok=True)

ref_path = ytdlp([*ck, "-f", "bv*+ba/b", "-S", "res,fps", "--write-info-json", "-o", str(out / "reference.%(ext)s"),
                  "--print", "after_move:filepath", a.ref]).strip().splitlines()[-1]
raw_path = ytdlp([*ck, "-f", "bv*+ba/b", "-S", "res,fps,vcodec:vp9", "--download-sections", f"*{s:.2f}-{e:.2f}",
                  "-o", str(out / f"raw_{int(s)}_{int(e)}.%(ext)s"), "--print", "after_move:filepath", a.stream]).strip().splitlines()[-1]

info = json.load(open(next(out.glob("reference*.info.json")), encoding="utf-8"))
print(json.dumps({"folder": str(out), "reference": {"path": ref_path, **probe(ref_path)},
                  "raw": {"path": raw_path, **probe(raw_path), "raw_stream_start": s, "asked": [s0, e0]},
                  "ref_title": info.get("title"), "ref_description": (info.get("description") or "")[:1500]},
                 indent=1, ensure_ascii=False))
