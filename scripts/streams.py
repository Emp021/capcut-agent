"""streams.py [--days 4] [--all] : is there a new stream on the channel you clip? Then find its best moments at once.  -> <jobs>/_streams/NEW.md
Looks at the channel's newest streams (settings.json "channel"), runs moments.py on finished ones that were not looked at yet, and lists the reports.
A stream whose captions are not ready yet stays open and is tried again at the next run (up to --days). The first run only remembers what is
there, so nobody gets reports about old streams; --all looks at the newest 3 anyway.
"""
import argparse, json, subprocess, sys, time
import ddcore as d


def newest(n=8):
    if d.youtube_says_stop(): sys.exit(d.youtube_says_stop())
    r = subprocess.run([d.PY, "-I", "-m", "yt_dlp", "--js-runtimes", "node:" + d.NODE, "--flat-playlist", "-I", f"1:{n}", "--socket-timeout", "30", "--print", "%(id)s\t%(duration)s\t%(live_status)s\t%(title)s", (d.CFG.get("channel") or sys.exit('the settings have no "channel" yet: put the link of the channel you clip there')).rstrip("/") + "/streams"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode and not r.stdout.strip(): sys.exit(d.youtube_says_stop(r.stderr) or "YouTube did not answer: " + r.stderr[-300:])
    return [p for p in (l.split("\t") for l in r.stdout.strip().splitlines()) if len(p) == 4]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--days", type=float, default=4); ap.add_argument("--all", action="store_true"); a = ap.parse_args(); D = d.JOBS / "_streams"; D.mkdir(parents=True, exist_ok=True); f = D / "seen.json"; first = not f.exists(); S = {} if first else json.loads(f.read_text(encoding="utf-8")); now = time.time(); L = newest(); done, wait, stop = [], [], None
    for i, (v, dur, live, title) in enumerate(L):
        if live in ("is_live", "is_upcoming") or dur in ("NA", "None") or float(dur) < 1800: continue
        s = S.setdefault(v, dict(first=now, state="old" if first else "new"))
        if a.all and i < 3: s["state"] = "new"
        if s["state"] != "new": continue
        if now - s["first"] > a.days * 86400: s["state"] = "gave up"; continue
        try:
            from moments import ideas
            p, rows, took = ideas(v, redo=True); s["state"] = "done"; done.append((v, title, str(p), len(rows)))
        except SystemExit as e: wait.append((v, title, str(e)))
        except Exception as e: wait.append((v, title, f"{type(e).__name__}: {str(e)[:120]}"))
        f.write_text(json.dumps(S, indent=1), encoding="utf-8"); stop = d.youtube_says_stop()
        if stop: wait = [w if w[0] != v else (v, title, "asked again after the break") for w in wait]; break      # not one more question today
    f.write_text(json.dumps(S, indent=1), encoding="utf-8")
    out = ([stop + "\nThe channel itself is fine. Ask YouTube nothing more in this run."] if stop else []) + [f"NEW STREAM: {t} https://www.youtube.com/watch?v={v}\n  read {p} ({n} places)" for v, t, p, n in done] + [f"not ready yet: {t} {v} ({w})" for v, t, w in wait] or ["no new stream" + (f"; first run, {len(S)} older streams noted" if first else "")]
    (D / "NEW.md").write_text("\n".join(out), encoding="utf-8"); print("\n".join(out))


if __name__ == "__main__": main()
