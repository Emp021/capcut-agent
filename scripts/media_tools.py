"""Local media analysis for Shorts edits.

Run with the Python from settings (has faster-whisper + shazamio):  python -X utf8 media_tools.py <cmd> ...
Commands:
  sheet <video> <outdir> [--fps 2]          contact sheets (6x5 tiles, timestamped) for visual review
  cuts <video> [--th 0.25]                  hard scene cuts (seconds)
  flashes <video>                           red/colour flash frames (screen-flash overlays)
  silences <video> [--db -35] [--min 0.35]  silent spans in the audio (dead-air candidates)
  transcribe <video> <out.json> [--model small.en]   word-level timestamps (faster-whisper)
  identify <video> [--step 8]               Shazam lookup per window (music identification)
  loud <video> [--win 0.1]                  short-term loudness peaks (SFX hit candidates)
"""
import argparse, asyncio, json, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import settings as _S
FF = _S.FF
FP = _S.FFPROBE


def duration(v):
    out = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout
    return float(out.strip() or 0)


def run_ff(args):
    return subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True, errors="ignore")


def cmd_sheet(a):
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    dur = duration(a.video); per = 30 / a.fps
    font = "C\\:/Windows/Fonts/arial.ttf"
    for i in range(math.ceil(dur / per)):
        start = i * per
        vf = (f"fps={a.fps},scale=200:-1,drawtext=fontfile='{font}':text='%{{pts\\:hms\\:{start}}}':"
              "x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black,tile=6x5")
        run_ff(["-loglevel", "error", "-y", "-ss", str(start), "-t", str(per), "-i", a.video, "-vf", vf, "-frames:v", "1",
                str(out / f"{Path(a.video).stem}_sheet{i:02d}.jpg")])
    print(json.dumps({"duration": dur, "sheets": sorted(str(p) for p in out.glob(f"{Path(a.video).stem}_sheet*.jpg"))}, indent=1))


def cmd_cuts(a):
    r = run_ff(["-i", a.video, "-vf", f"select='gt(scene,{a.th})',showinfo", "-an", "-f", "null", "-"])
    print(json.dumps([round(float(t), 3) for t in re.findall(r"pts_time:([\d.]+)", r.stderr)]))


def cmd_flashes(a):
    # per-frame mean chroma at 30 fps. The user's flashes are alpha 0.5 and ramp in over 2-3 frames, so compare
    # each frame with the frame 3 back (a 1-frame jump test missed every flash of "Bro Scammed", 2026-12-02).
    # red: V (Cr) rises; green: V and U both fall.
    import statistics
    r = run_ff(["-i", a.video, "-vf", "fps=30,scale=64:-1,signalstats,metadata=print", "-an", "-f", "null", "-"])
    t, vals = None, {}
    for line in r.stderr.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m: t = float(m.group(1)); continue
        m = re.search(r"lavfi\.signalstats\.(VAVG|UAVG)=([\d.]+)", line)
        if m and t is not None:
            vals.setdefault(t, {})[m.group(1)] = float(m.group(2))
    ts = sorted(vals)
    red, green, last = [], [], -9
    for i in range(3, len(ts)):
        dv = vals[ts[i]]["VAVG"] - vals[ts[i - 3]]["VAVG"]; du = vals[ts[i]]["UAVG"] - vals[ts[i - 3]]["UAVG"]
        if ts[i] - last < 0.5: continue
        if dv > a.th: red.append(round(ts[i - 2], 3)); last = ts[i]
        elif dv < -a.th * 0.6 and du < -a.th * 0.6: green.append(round(ts[i - 2], 3)); last = ts[i]
    print(json.dumps({"red_flash_starts": red, "green_flash_starts": green,
                      "note": "reference flashes only; the user also adds flash+SFX on big reaction beats"}))


def cmd_silences(a):
    r = run_ff(["-i", a.video, "-af", f"silencedetect=noise={a.db}dB:d={a.min}", "-vn", "-f", "null", "-"])
    s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    print(json.dumps([[round(x, 3), round(y, 3)] for x, y in zip(s, e)]))


def cmd_loud(a):
    r = run_ff(["-i", a.video, "-af", f"astats=metadata=1:reset={max(1, int(48000 * a.win))},ametadata=print:key=lavfi.astats.Overall.RMS_level", "-vn", "-f", "null", "-"])
    pts = re.findall(r"pts_time:([\d.]+)", r.stderr)
    lv = re.findall(r"RMS_level=(-?[\d.inf]+)", r.stderr)
    series = [(float(t), float(l)) for t, l in zip(pts, lv) if l not in ("-inf", "inf")]
    peaks = [round(t, 2) for i, (t, l) in enumerate(series[1:-1], 1) if l > series[i - 1][1] + 9 and l > -20]
    print(json.dumps({"onset_candidates": peaks}))


def cmd_transcribe(a):
    from faster_whisper import WhisperModel
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segs, info = model.transcribe(a.video, word_timestamps=True, vad_filter=True)
    words = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)} for s in segs for w in (s.words or [])]
    Path(a.out).write_text(json.dumps({"language": info.language, "words": words}, indent=1), encoding="utf-8")
    print(f"{len(words)} words -> {a.out}")


def cmd_identify(a):
    from shazamio import Shazam
    dur = duration(a.video)
    tmp = Path(tempfile.mkdtemp())
    async def go():
        sh = Shazam(); found = {}
        t = 0.0
        while t < dur:
            clip = tmp / f"w{int(t)}.mp3"
            run_ff(["-loglevel", "error", "-y", "-ss", str(t), "-t", "10", "-i", a.video, "-vn", "-ac", "1", "-ar", "44100", str(clip)])
            try:
                res = await sh.recognize(str(clip))
                tr = res.get("track")
                if tr:
                    key = f"{tr.get('title')} - {tr.get('subtitle')}"
                    off = (res.get("matches") or [{}])[0].get("offset")
                    # [window_start, song position at window start, implied song position at ref 0 (srcStart = this + ref_t)]
                    found.setdefault(key, []).append([round(t, 1), off and round(off, 2), off and round(off - t, 2)])
            except Exception as e:
                found.setdefault("error", []).append(f"{t}: {e}")
            t += a.step
        return found
    print(json.dumps(asyncio.run(go()), indent=1))
    shutil.rmtree(tmp, ignore_errors=True)


def main():
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("sheet"); s.add_argument("video"); s.add_argument("outdir"); s.add_argument("--fps", type=float, default=2); s.set_defaults(f=cmd_sheet)
    s = sp.add_parser("cuts"); s.add_argument("video"); s.add_argument("--th", type=float, default=0.25); s.set_defaults(f=cmd_cuts)
    s = sp.add_parser("flashes"); s.add_argument("video"); s.add_argument("--th", type=float, default=10); s.set_defaults(f=cmd_flashes)
    s = sp.add_parser("silences"); s.add_argument("video"); s.add_argument("--db", type=float, default=-35); s.add_argument("--min", type=float, default=0.35); s.set_defaults(f=cmd_silences)
    s = sp.add_parser("loud"); s.add_argument("video"); s.add_argument("--win", type=float, default=0.1); s.set_defaults(f=cmd_loud)
    s = sp.add_parser("transcribe"); s.add_argument("video"); s.add_argument("out"); s.add_argument("--model", default="small.en"); s.set_defaults(f=cmd_transcribe)
    s = sp.add_parser("identify"); s.add_argument("video"); s.add_argument("--step", type=float, default=8); s.set_defaults(f=cmd_identify)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
