"""Local media analysis for any video file.

For looking at any finished video (an export, a new reference). Jobs use looks.py / words.py / sounds.py instead.
Commands:
  sheet <video> <outdir> [--fps 2]          contact sheets (6x5 tiles, timestamped) for visual review
  cuts <video> [--th 0.25]                  hard scene cuts (seconds)
  transcribe <video> <out.json> [--model small] [--vad]   word times of uncut footage
  silences <video> [--db -35] [--min 0.35]  silent spans in the audio (dead-air candidates)
  loud <video> [--win 0.1]                  short-term loudness peaks (SFX hit candidates)
"""
import argparse, json, math, re, subprocess
from pathlib import Path

from ddcore import FF, FP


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
    """word times of a file nobody has cut yet (raw footage without a reference); jobs with a reference use words.py"""
    import ddcore as d
    from faster_whisper import WhisperModel
    a.lang = d.CFG.get("language") or "en"; M = WhisperModel(a.model or ("small.en" if a.lang == "en" else "small"), device="cpu", compute_type="int8", cpu_threads=3); out = []
    for g in M.transcribe(d.audio(a.video, 16000), temperature=0.0, no_repeat_ngram_size=4, word_timestamps=True, vad_filter=a.vad, initial_prompt=d.CFG.get("vocabulary") or None, language=a.lang, condition_on_previous_text=False)[0]:
        out += [dict(w=w.word.strip(), s=round(w.start, 2), e=round(w.end, 2), p=round(w.probability, 2)) for w in g.words or []]; print(f"{g.start:7.2f}  {g.text.strip()}")
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")


def main():
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("sheet"); s.add_argument("video"); s.add_argument("outdir"); s.add_argument("--fps", type=float, default=2); s.set_defaults(f=cmd_sheet)
    s = sp.add_parser("cuts"); s.add_argument("video"); s.add_argument("--th", type=float, default=0.25); s.set_defaults(f=cmd_cuts)
    s = sp.add_parser("silences"); s.add_argument("video"); s.add_argument("--db", type=float, default=-35); s.add_argument("--min", type=float, default=0.35); s.set_defaults(f=cmd_silences)
    s = sp.add_parser("transcribe"); s.add_argument("video"); s.add_argument("out"); s.add_argument("--model"); s.add_argument("--vad", action="store_true"); s.set_defaults(f=cmd_transcribe)
    s = sp.add_parser("loud"); s.add_argument("video"); s.add_argument("--win", type=float, default=0.1); s.set_defaults(f=cmd_loud)
    a = p.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
