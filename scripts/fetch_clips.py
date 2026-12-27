"""fetch_clips.py [--ref <short URL>] --stream <VOD URL> --start 1:23:45 --end 1:34:10 [--pad 20] [--cookies chrome] [--out <job folder>]
Downloads the reference Short and the raw stream slice side by side, then CHECKS every file and repairs it if needed.
  fetch_clips.py --check <file> [seconds]    only check one file (expected length optional)

Checks: picture and sound both run to the end, no holes over 0.3 s, length as asked. A raw whose sound broke off (it
happened: sound lost after 45 s, "success" reported) gets its sound fetched again, lined up with
what survived and put back (raw_*_fixed.webm); if that is impossible the slice is downloaded once more, else it stops.
Raw: best resolution/fps, VP9/H.264 before AV1. Everything stays in the job folder, by default <jobs>/<title>/ (the draft points at the files).
"""
import argparse, concurrent.futures as cf, json, os, re, subprocess, sys, time
from pathlib import Path
import numpy as np
import ddcore as d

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


def ytdlp(args, timeout=1500):
    try:
        r = subprocess.run([d.PY, "-I", "-m", "yt_dlp", "--ffmpeg-location", str(Path(d.FF).parent), "--no-playlist", "--no-progress", "--socket-timeout", "30", "--retries", "5",
                            "--js-runtimes", "node:" + d.NODE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    except subprocess.TimeoutExpired: raise RuntimeError(f"download took longer than {timeout // 60} min")
    if r.returncode: raise RuntimeError(d.youtube_says_stop(r.stderr) or "yt-dlp failed: " + r.stderr[-1500:])
    return r.stdout.strip().splitlines()[-1]


def packets(p, kind):
    out = d.run([d.FP, "-v", "error", "-select_streams", kind + ":0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", p], 300, True).stdout
    return np.sort(np.array([float(x.strip(",")) for x in out.split() if x.strip(",") not in ("", "N/A")]))


def check(p, want=None):
    """{ok, problems, ...} for one media file; times are container times"""
    P = d.probe(p); v, a = packets(p, "v"), packets(p, "a"); bad = []; st = min([x[0] for x in (v, a) if len(x)] or [0]); v, a = v - st, a - st
    if not len(v): bad.append("no picture")
    if not len(a): bad.append("no sound")
    if len(v) and len(a):
        if v[-1] - a[-1] > .7: bad.append(f"sound stops at {a[-1]:.1f} s, picture runs to {v[-1]:.1f} s")
        if a[-1] - v[-1] > .7: bad.append(f"picture stops at {v[-1]:.1f} s, sound runs to {a[-1]:.1f} s")
        for n, x in (("sound", a), ("picture", v)):
            g = np.diff(x); k = np.flatnonzero(g > .3)
            if len(k): bad.append(f"{n} has {len(k)} hole(s), first at {x[k[0]]:.1f} s ({g[k[0]]:.2f} s long)")
        if v[0] > 15 or a[0] > 1: bad.append(f"late start: picture {v[0]:.2f} s, sound {a[0]:.2f} s")
        if want and max(v[-1], a[-1]) < want - 1.5: bad.append(f"only {max(v[-1], a[-1]):.1f} s of {want:.1f} s")
    return dict(ok=not bad, problems=bad, width=P["width"], height=P["height"], fps=P["fps"], codec=P["vcodec"], duration=round(P["duration"], 3),
                picture=[round(float(v[0]), 3), round(float(v[-1]), 3)] if len(v) else None, sound=[round(float(a[0]), 3), round(float(a[-1]), 3)] if len(a) else None)


def splice_audio(raw, fresh, out):
    """put `fresh` sound under the raw's picture, lined up with whatever sound survived in the raw"""
    A, B = d.audio(raw, 8000, 100), d.audio(fresh, 8000, 100); a = packets(raw, "a"); v = packets(raw, "v")
    if len(a) < 100: return None, "too little of the old sound survived to line the new one up"
    st = min(a[0], v[0]); end = a[-1] - st; got = []
    for t in np.unique(np.r_[np.linspace(.5, max(1, end - 4), 8), max(.5, end - 3.5), max(.5, end - 5)]):      # 3 s windows must agree
        q = A[int(t * 8000):int((t + 3) * 8000)]
        if len(q) < 16000 or d.db(q) < -55: continue
        c = d.xcorr(B, q); i = int(c.argmax()); got.append((float(c[i]), i / 8000 - t))
    good = [o for r, o in got if r > .9]
    if len(good) < 2 or np.ptp(good) > .004: return None, f"new sound does not line up ({[(round(r, 2), round(o, 3)) for r, o in got]})"
    off = float(np.median(good)); why = ""             # fresh time = raw time + off
    for copy in (True, False):                         # stream copy first; if that moves the clock, re-encode with silence in front
        snd = ["-c", "copy"] if copy else ["-c:v", "copy", "-af", "aresample=async=1:first_pts=0", "-c:a", "libopus", "-b:a", "192k"]
        r = d.run([d.FF, "-v", "error", "-y", "-i", raw, "-itsoffset", f"{-off:.4f}", "-i", fresh, "-map", "0:v", "-map", "1:a", *snd, out], 600, True)
        if r.returncode: why = r.stderr[-300:]; continue
        C = d.audio(out, 8000, 100); va, vb = d.probe(raw), d.probe(out); shift = (vb["v_start"] - vb["start"]) - (va["v_start"] - va["start"]); lags = []
        for t in np.linspace(.5, max(1, end - 4), 8):  # prove it: the old sound sits at the same moment, and the picture did not move
            q = A[int(t * 8000):int((t + 2) * 8000)]; s0 = max(0, int((t - .3) * 8000)); c = d.xcorr(C[s0:int((t + 2.3) * 8000)], q); i = int(c.argmax()); lags.append((round(float(c[i]), 3), round(float((s0 + i) / 8000 - t), 4)))
        sure = [l for r2, l in lags if r2 > .8]
        if abs(shift) < .02 and len(sure) >= 2 and max(map(abs, sure)) < .02: return out, f"sound replaced ({'copied' if copy else 're-encoded'}, offset {off:+.3f} s, off by at most {max(map(abs, sure)) * 1000:.1f} ms at {len(sure)} moments)"
        why = f"spliced file out of sync: picture moved {shift:+.3f} s, sound {lags}"
    Path(out).unlink(missing_ok=True); return None, why


def fill_front(raw, out):
    """the picture starts at the keyframe before the asked second, the sound exactly there: put silence in front, so both start at 0 (2026-12-27).
    Picture copied; proven by comparing the old sound with the new one at 6 moments."""
    r = d.run([d.FF, "-v", "error", "-y", "-i", raw, "-map", "0:v", "-map", "0:a", "-c:v", "copy", "-af", "aresample=async=1:first_pts=0", "-c:a", "libopus", "-b:a", "192k", out], 600, True)
    if r.returncode: return None, "silence in front failed: " + r.stderr[-300:]
    A, B = d.audio(raw, 8000, 100), d.audio(out, 8000, 100); va, vb = d.probe(raw), d.probe(out); shift = (vb["v_start"] - vb["start"]) - (va["v_start"] - va["start"]); lags = []
    a = packets(raw, "a"); st = min(a[0], packets(raw, "v")[0])
    for t in np.linspace(a[0] - st + 1, a[-1] - st - 4, 6):
        q = A[int(t * 8000):int((t + 2) * 8000)]
        if d.db(q) < -55: continue
        s0 = max(0, int((t - .3) * 8000)); c = d.xcorr(B[s0:int((t + 2.3) * 8000)], q); i = int(c.argmax()); lags.append((round(float(c[i]), 3), round(float((s0 + i) / 8000 - t), 4)))
    sure = [l for r2, l in lags if r2 > .8]
    if abs(shift) < .02 and len(sure) >= 2 and max(map(abs, sure)) < .02: return out, f"silence put in front of the sound ({a[0] - st:.2f} s), off by at most {max(map(abs, sure)) * 1000:.1f} ms at {len(sure)} moments"
    Path(out).unlink(missing_ok=True); return None, f"silence in front moved something: picture {shift:+.3f} s, sound {lags}"


def get_raw(url, s, e, out, ck):
    sect = ["--download-sections", f"*{s:.2f}-{e:.2f}"]; tpl = f"raw_{int(s)}_{int(e)}"; notes = []
    old = [p for p in out.glob(tpl + "*.*") if p.suffix in (".webm", ".mp4", ".mkv") and "audio" not in p.name]
    for p in sorted(old, key=lambda p: "fixed" not in p.name):
        if check(p, e - s)["ok"]: return p, ["already downloaded, checked"]
    for attempt in (1, 2):
        extra = [] if attempt == 1 else ["--force-overwrites"]
        raw = Path(old[0]) if old and attempt == 1 else Path(ytdlp([*ck, *extra, "-f", "bv*+ba/b", "-S", "res,fps,vcodec:vp9", *sect, "-o", str(out / (tpl + ".%(ext)s")), "--print", "after_move:filepath", url]))
        c = check(raw, e - s)
        if c["ok"]: return raw, notes
        notes.append(f"attempt {attempt}: " + "; ".join(c["problems"]))
        if len(c["problems"]) == 1 and c["problems"][0].startswith("late start") and c["picture"][0] < 1 and c["sound"][0] < 15:
            fixed, why = fill_front(raw, out / (tpl + "_fixed" + raw.suffix)); notes.append(why)
            if fixed and check(fixed, e - s)["ok"]: return fixed, notes
        if c["picture"] and c["picture"][1] > e - s - 1.5 and not any("picture has" in x for x in c["problems"]):
            fresh = Path(ytdlp([*ck, "--force-overwrites", "-f", "ba", *sect, "-o", str(out / (tpl + "_audio.%(ext)s")), "--print", "after_move:filepath", url], 600))
            fixed, why = splice_audio(raw, fresh, out / (tpl + "_fixed" + raw.suffix)); notes.append(why)
            if fixed and check(fixed, e - s)["ok"]: return fixed, notes
    raise RuntimeError("the raw slice is still broken after two tries: " + " | ".join(notes))


def fetch(ref, stream, start, end, pad=20.0, cookies=None, folder=None):
    s0, e0 = secs(start), secs(end)
    if e0 <= s0: raise SystemExit("end must be after start")
    s, e = max(0.0, s0 - pad), e0 + pad; ck = ["--cookies-from-browser", cookies] if cookies else []; t = time.time()
    if not ref:                                        # an own cut: only the stream part
        if not folder: raise SystemExit("without --ref the job needs a name: --out <job folder>")
        out = Path(folder); out.mkdir(parents=True, exist_ok=True); raw, notes = get_raw(stream, s, e, out, ck); return {"folder": str(out), "seconds_taken": round(time.time() - t), "raw": {"path": str(raw), **check(raw, e - s), "stream_start": s, "asked": [s0, e0], "notes": notes}}
    title = ytdlp([*ck, "--print", "%(title)s", ref], 120); out = Path(folder) if folder else d.JOBS / (re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip(" .") or "job"); out.mkdir(parents=True, exist_ok=True)

    def get_ref():
        for i in (1, 2):
            p = next((x for x in out.glob("reference.*") if x.suffix in (".webm", ".mp4", ".mkv")), None) if i == 1 else None
            p = p or Path(ytdlp([*ck, *(["--force-overwrites"] if i == 2 else []), "-f", "bv*+ba/b", "-S", "res,fps", "--write-info-json", "-o", str(out / "reference.%(ext)s"), "--print", "after_move:filepath", ref], 600))
            c = check(p)
            if c["ok"]: return p
        raise RuntimeError("reference download is broken: " + "; ".join(c["problems"]))
    with cf.ThreadPoolExecutor(2) as ex: a, b = ex.submit(get_ref), ex.submit(get_raw, stream, s, e, out, ck); rp = a.result(); raw, notes = b.result()
    info = json.loads(next(out.glob("reference*.info.json")).read_text(encoding="utf-8")) if list(out.glob("reference*.info.json")) else {}
    return {"folder": str(out), "title": title, "seconds_taken": round(time.time() - t), "reference": {"path": str(rp), **check(rp)}, "raw": {"path": str(raw), **check(raw, e - s), "stream_start": s, "asked": [s0, e0], "notes": notes},
            "ref_description": (info.get("description") or "")[:1500], "ref_track": info.get("track"), "ref_artist": info.get("artist")}


if __name__ == "__main__":
    if "--check" in sys.argv:
        i = sys.argv.index("--check"); print(json.dumps(check(sys.argv[i + 1], float(sys.argv[i + 2]) if len(sys.argv) > i + 2 else None), indent=1)); sys.exit()
    ap = argparse.ArgumentParser(); ap.add_argument("--ref"); ap.add_argument("--stream", required=True); ap.add_argument("--start", required=True); ap.add_argument("--end", required=True)
    ap.add_argument("--pad", type=float, default=20.0); ap.add_argument("--cookies"); ap.add_argument("--out"); a = ap.parse_args()
    print(json.dumps(fetch(a.ref, a.stream, a.start, a.end, a.pad, a.cookies, a.out), indent=1, ensure_ascii=False))
