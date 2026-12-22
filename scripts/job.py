"""job.py <job folder> [--ref URL --stream URL --start T --end T] [--redo step,...] : everything up to the build, in one go.

  get     download + check the reference and the stream part (only with links; files already there and healthy are kept)
  sheets  contact sheets of the reference                cuts    the cut map (sound + picture)
  flashes the reference's screen flashes
  words   exact words on the timeline                    sounds  songs, effects, unexplained hits
Steps that do not need each other run at the same time (at most 2, low priority). Each has a time limit; one that hangs is stopped and
named, the others go on. Finished steps are skipped next time unless their inputs changed. All results: <job>/work, summary: work/REPORT.md
Also puts a build.py (examples/build_template.py) in the job folder when there is none.
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path
import ddcore as d

HERE = Path(__file__).resolve().parent
STEPS = {"sheets": ([], 240, ["looks.py"], "sheet_01.jpg"), "cuts": ([], 600, ["findcuts.py", "ddcore.py"], "cuts.json"), "flashes": (["cuts"], 90, ["looks.py"], "flashes.json"), "words": (["cuts"], 480, ["words.py"], "words.json"), "sounds": (["cuts"], 600, ["sounds.py", "ddcore.py"], "sounds.json")}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("job"); [ap.add_argument("--" + k) for k in ("ref", "stream", "start", "end", "cookies")]; ap.add_argument("--redo", default=""); a = ap.parse_args()
    J = Path(a.job) if Path(a.job).is_absolute() else d.JOBS / a.job; W = J / "work"; W.mkdir(parents=True, exist_ok=True); sf = W / "state.json"; S = json.loads(sf.read_text()) if sf.exists() else {}; t0 = time.time(); env = {**os.environ, "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "3"}
    if a.ref or a.stream:
        r = subprocess.run([d.PY, "-X", "utf8", HERE / "fetch_clips.py", "--out", J.resolve(), *[x for k in ("ref", "stream", "start", "end", "cookies") if getattr(a, k) for x in ("--" + k, getattr(a, k))]], cwd=J, env=env)
        if r.returncode: sys.exit("download step failed, see above")
    ref = next((f for f in sorted(J.glob("reference.*")) if f.suffix in (".webm", ".mp4", ".mkv")), None); raws = sorted(f for f in J.iterdir() if f.suffix in (".webm", ".mp4", ".mkv") and f.name.startswith("raw"))
    part = lambda f: (re.search(r"\d+", f.stem) or [f.stem])[0]; mended = {part(f) for f in raws if f.stem.startswith("rawfix") or f.stem.endswith("_fixed")}
    raws = [f for f in raws if not f.stem.endswith("_audio") and (f.stem.startswith("rawfix") or f.stem.endswith("_fixed") or part(f) not in mended)]      # a repaired file replaces its original
    if not ref or not raws: sys.exit(f"need reference.webm (or .mp4) and raw_*.webm (or .mp4) in {J}")
    if not (S.get("files") == [[f.name, f.stat().st_size] for f in [ref, *raws]]):
        from fetch_clips import check
        for f in [ref, *raws]:
            c = check(f)
            if not c["ok"]: sys.exit(f"{f.name} is damaged: {c['problems']} - run fetch_clips.py again (it repairs or re-downloads)")
        S["files"] = [[f.name, f.stat().st_size] for f in [ref, *raws]]
    for f in raws:
        P = d.probe(f)
        if P["width"] < 1.3 * P["height"]: print(f"  NOTE: {f.name} is {P['width']}x{P['height']}. The cut finder is made for landscape footage: check every cut by eye, and build on capdraft.py instead of kit.py.", flush=True)
    args = {"sheets": [ref, W, "--sheets"], "flashes": [ref, W, "--flashes"], "cuts": [ref, *raws, "--out", W], "words": [W, ref], "sounds": [ref, W]}; run, done, bad = {}, set(), {}; redo = set(filter(None, a.redo.split(",")))

    def key(n): return json.dumps([S["files"], [round((HERE / s).stat().st_mtime) for s in STEPS[n][2]], [S.get(q, {}).get("at") for q in STEPS[n][0]]])
    todo = list(STEPS)
    while todo or run:
        for n in list(todo):
            need, limit, _, out = STEPS[n]
            if any(q in bad for q in need): bad[n] = "not run, needs " + ", ".join(need); todo.remove(n); continue
            if any(q not in done for q in need): continue
            finished = n not in redo and S.get(n, {}).get("key") == key(n) and (W / out).exists()
            if finished and n == "sounds": finished = json.loads((W / out).read_text(encoding="utf-8")).get("shazam_requests", {}).get("state", "complete") in ("complete", "not asked")
            if finished: done.add(n); todo.remove(n); print(f"  {n}: already done", flush=True); continue
            if len(run) >= 2: continue
            f = open(W / f"{n}.log", "w", encoding="utf-8"); p = subprocess.Popen([d.PY, "-X", "utf8", str(HERE / STEPS[n][2][0]), *map(str, args[n])], stdout=f, stderr=subprocess.STDOUT, env=env, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)); run[n] = (p, time.time(), f); todo.remove(n)
        for n, (p, t, f) in list(run.items()):
            if p.poll() is None and time.time() - t < STEPS[n][1]: continue
            late = p.poll() is None
            if late: subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else p.kill(); p.wait()      # our own child only
            f.close(); del run[n]; tail = (W / f"{n}.log").read_text(encoding="utf-8", errors="replace").strip()
            if late or p.returncode: bad[n] = f"stopped after {STEPS[n][1]} s" if late else tail[-400:]; print(f"  {n}: FAILED ({bad[n][-200:]})", flush=True); S.pop(n, None)
            else: S[n] = dict(at=time.time(), took=round(time.time() - t)); S[n]["key"] = key(n); done.add(n); print(f"  {n}: {S[n]['took']} s", flush=True)
            sf.write_text(json.dumps(S, indent=1))
        time.sleep(.3)
    b = J / "build.py"
    if not b.exists(): b.write_text(re.sub(r"sys\.path\.insert\(0, .*", lambda _: f'sys.path.insert(0, r"{HERE}")', (HERE.parent / "examples/build_template.py").read_text(encoding="utf-8"), count=1), encoding="utf-8"); print(f"  build.py: ready to fill in ({b})")
    T = d.probe(ref)["duration"]; R = [f"# {J.name}", f"reference {T:.1f} s, raw: {', '.join(f.name for f in raws)}"]
    if T > 40: R.append(f"NOTE: longer than 40 s. Edits up to 40 s did better on the channel these rules come from (small sample): think about ending at the punchline.")
    for n in STEPS: R += [f"\n## {n}" + (f"  !! {bad[n]}" if n in bad else ""), "```", (W / f"{n}.log").read_text(encoding="utf-8", errors="replace").strip() if (W / f"{n}.log").exists() and n not in bad else "-", "```"]
    (W / "REPORT.md").write_text("\n".join(R), encoding="utf-8"); print(f"\n{W / 'REPORT.md'}  ({time.time() - t0:.0f} s)" + (f"  FAILED: {', '.join(bad)}" if bad else "")); sys.exit(bool(bad))


if __name__ == "__main__": main()
