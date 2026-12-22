"""kit.py : the user's reviewed style as functions, so a build file only holds the decisions of ONE edit (see examples/build_template.py).

    from kit import Kit
    k = Kit("Lost 5000 Viewers Instantly")            # job folder; reads work/cuts.json
    k.base(mute=[(8.1, 9.07)])                        # webcam + gameplay from the cut map
    k.captions("This person might be| cheating ...")  # or k.captions([("This", 0.05), ...])
    k.headline(("Lost", RED), (" 5000 Viewers ", WHITE), ("Instantly", ORANGE), (" (emoji)", WHITE))
    k.annotation(0, 1.3, ("*Catching ", WHITE), ("Cheaters", RED), ("*", WHITE)); k.flash(8.63); k.sfx(8.63, "vine-boom", .38)
    k.song("Chopin Nocturne", start=4.66, song_time=0, volume=.9)
    k.finish()        # writes work/draft.json + preview.mp4 + strict check;   k.finish(save=True) also saves into CapCut
Numbers here come from the user's own reviews (SKILL.md, style table). Change them there and here together.
"""
import json, re, subprocess, sys, zlib
from pathlib import Path
import ddcore as d
from capdraft import Draft, title_case

FACE = dict(scale=4.25, x=3.2472222222222222, y=-0.3458333333333333)
GAME = dict(scale=2.15, x=0.0, y=-0.3182291666666667)
WINDOW = dict(scale=1.0, x=0.0, y=-0.31875)            # a pre-cropped 1080x1308 clip in the gameplay window (canvas y 612-1920)
FULL = dict(scale=1.0, x=0.0, y=0.0)
WHITE, RED, ORANGE, GREEN, YELLOW = "#ffffff", "#ff0000", "#ff8c00", "#00ff00", "#ffff00"


class Kit:
    def __init__(self, job, project=None):
        self.job = Path(job) if Path(job).is_absolute() else d.JOBS / job; self.work = self.job / "work"; self.J = json.loads((self.work / "cuts.json").read_text(encoding="utf-8")); self.ref = next(f for f in sorted(self.job.glob("reference.*")) if f.suffix in (".webm", ".mp4", ".mkv"))
        for r in self.J["raws"]:
            P = d.probe(r)
            if P["width"] < 1.3 * P["height"]: raise SystemExit(f"{Path(r).name} is {P['width']}x{P['height']}: kit.py needs landscape raw footage (webcam in a corner over the gameplay). For anything else build on capdraft.py directly.")
        self.cuts = [dict(c) for c in self.J["cuts"]]; self.d = Draft(project or d.PROJECT); self.d.clear_tracks(); self.tr = {}; self.assets = self.d.dir / "capcut_assets"; self.end = round(self.cuts[-1]["end"] * 30) / 30
        self.lib = {p.name: p for p in d.LIBRARY.iterdir() if p.suffix.lower() in d.AUDIO_EXT}

    def track(self, kind, name):
        if name not in self.tr: self.tr[name] = self.d.add_track(kind, name)
        return self.tr[name]

    def file(self, name):
        """library file by the start of its name; must be unambiguous"""
        if Path(name).is_file(): return str(name).replace("\\", "/")
        m = [p for n, p in self.lib.items() if n.lower().startswith(name.lower())] or [p for n, p in self.lib.items() if name.lower() in n.lower()]
        if len(m) != 1: raise SystemExit(f"'{name}' fits {len(m)} library files: {[p.name for p in m][:6]}")
        return m[0].as_posix()

    # ---- picture
    def base(self, mute=(), cuts=None, zoom=True):
        """webcam + gameplay for every slice. mute = [(from, to)] on the timeline: picture stays, the stream's sound is off.
        A slice the reference fast-forwards: k.cuts[i]["speed"] = 11 before base() (measured rate; its sound goes off by itself)."""
        face, game = self.track("video", "Facecam"), self.track("video", "Gameplay"); marks = sorted({t for m in mute for t in m}); rows = []
        for c in cuts or self.cuts:
            for a, b in zip([c["start"]] + [t for t in marks if c["start"] < t < c["end"]], [t for t in marks if c["start"] < t < c["end"]] + [c["end"]]): rows.append((round(a * 30) / 30, round(b * 30) / 30, c))
        for a, b, c in rows:
            raw = str(self.J["raws"][c["raw"]]).replace("\\", "/"); sp = c.get("speed", 1.0); src = c["start"] + c["offset"] + (a - c["start"]) * sp; vol = 0.0 if sp != 1 or any(x - .02 <= a and b <= y + .02 for x, y in mute) else 1.0
            if vol == 0 and self.d.content["tracks"]: print(f"muted on purpose: {a:.2f}-{b:.2f}")
            self.d.add_video(face, raw, a, b - a, src, volume=vol, speed=sp, **FACE); z = c.get("framing")
            if zoom and z and sp == 1 and abs(c.get("zoom", 1) - 1) > .06:
                clip = self.bake(raw, c, z); self.d.add_video(game, clip, a, b - a, a - c["start"], volume=0.0, **WINDOW)
            else: self.d.add_video(game, raw, a, b - a, src, volume=0.0, speed=sp, **GAME)

    def bake(self, raw, c, z):
        """punch-in / slow zoom as a small window clip (1080x1308, 60 fps), following the measured zoom curve"""
        self.assets.mkdir(parents=True, exist_ok=True); P = d.probe(raw); W, H = P["width"], P["height"]; T = c["end"] - c["start"]; keys = [(max(0, k["t"] - c["start"]), k["zoom"]) for k in z["keys"]] or [(0, c["zoom"])]
        moving = z.get("moving") and max(q for _, q in keys) / min(q for _, q in keys) > 1.04
        if not moving: keys = [(0, sorted(q for _, q in keys)[len(keys) // 2])]
        h0 = H; w0 = h0 * 1080 / 1308                # the usual window: gameplay at 2.15x, centred
        B = self.J["raw_box"]; ox, oy = (B[0] + B[2]) / 2 - W / 2, (B[1] + B[3]) / 2 - H / 2      # the measured spot is not the window's middle: take that distance out
        mid = [(k["centre"][0] - ox / k["zoom"], k["centre"][1] - oy / k["zoom"], k["zoom"]) for k in z["keys"]] or [(W / 2, H / 2, 1.0)]
        cx = sorted(m[0] for m in mid)[len(mid) // 2]; cx = W / 2 if abs(cx - W / 2) < W * .015 else cx; big = max(m[2] for m in mid); up = sorted(m[1] for m in mid if m[2] > .97 * big); up = up[len(up) // 2] - H / 2; up = 0 if abs(up) < H * .015 else up
        dy = f"{up * 1308 / h0 * big / max(.001, big - 1):.2f}*(h/1308-1)"           # 0 at normal size, the full shift at the closest point
        ex = f"{keys[-1][1]:.4f}"                                                    # piecewise linear zoom(t)
        for (t0, a), (t1, b) in reversed(list(zip(keys, keys[1:]))): ex = f"if(lt(t,{t1:.3f}),{a:.4f}+({b - a:.4f})*clip((t-{t0:.3f})/{max(.001, t1 - t0):.3f},0,1),{ex})"
        out = self.assets / f"zoom_{re.sub(r'[^A-Za-z0-9]+', '', self.job.name)[:18]}_{int(c['start'] * 1000):06d}_{zlib.crc32(repr((round(c['offset'], 3), ex, dy)).encode()) % 9999:04d}.mp4"
        # overlay on a fixed canvas instead of a second crop: the picture size changes every frame and crop would keep its first offset
        vf = (f"color=black:s=1080x1308:r=60:d={T + .3:.3f}[bg];[0:v]fps=60,crop={int(w0) // 2 * 2}:{int(h0) // 2 * 2}:{max(0, min(W - w0, cx - w0 / 2)):.0f}:0,setpts=PTS-STARTPTS,"
              f"scale=w='2*trunc(1080*({ex})/2)':h='2*trunc(1308*({ex})/2)':eval=frame:flags=bicubic[z];[bg][z]overlay=x='(W-w)/2':y='(H-h)/2-clip({dy},-(h-H)/2,(h-H)/2)':eval=frame:shortest=1,setsar=1[o]")
        r = d.run([d.FF, "-v", "error", "-y", "-ss", f"{c['start'] + c['offset']:.4f}", "-t", f"{T + .3:.3f}", "-i", raw, "-an", "-filter_complex", vf, "-map", "[o]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", out], 600, True)
        if r.returncode: raise RuntimeError("zoom clip failed: " + r.stderr[-400:])
        return out.as_posix()

    def flash(self, at, kind="red", dur=.367, alpha=None):
        t = self.track("video", "Flashes")
        if kind in ("red", "green"): s = self.d.add_styled("flash_" + kind, t, at, dur)
        else:
            p = self.assets / f"flash_{kind}.png"         # any colour name: white, black, teal ... (made once, kept with the project)
            if not p.exists(): from PIL import Image; self.assets.mkdir(parents=True, exist_ok=True); Image.new("RGB", (1080, 1920), kind).save(p)
            s = self.d.add_styled("flash_red", t, at, dur, path=p.as_posix(), **FULL)
        if alpha is not None: s["clip"]["alpha"] = alpha
        t["segments"].sort(key=lambda s: s["target_timerange"]["start"]); return s

    # ---- text
    def headline(self, *runs, y=None):
        """long titles get 0.64 and never wrap"""
        n = sum(len(t) for t, _ in runs); s = self.d.add_styled("headline", self.track("text", "Headline"), 0.0, self.end, runs=list(runs), scale=.64 if n > 24 else None, y=y); self._nowrap(s); return s

    def _nowrap(self, s):
        for m in self.d.content["materials"]["texts"]:
            if m["id"] == s["material_id"]: m["fixed_width"] = -1.0

    def annotation(self, at, dur, *runs, role="annotation", **kw): s = self.d.add_styled(role, self.track("text", "Annotations"), at, dur, runs=list(runs), **kw); self._nowrap(s); return s

    def captions(self, words, most=4, gap=.45):
        """words: [("Text", start[, end])] or one string laid over work/words.json. '|' after a word = new caption here, '^' = no break here."""
        if isinstance(words, str): words = self.align(words)
        W = [(w[0], w[1], w[2] if len(w) > 2 and w[2] else (words[i + 1][1] if i + 1 < len(words) else self.end)) for i, w in enumerate(words)]; caps, chunk = [], []

        def flush():
            if chunk: a = chunk[0][1]; caps.append((a, max(chunk[-1][2], a + .25), [(t, s - a, e - a) for t, s, e in chunk])); chunk.clear()
        for w, s, e in W:
            t = w.replace("|", "").replace("^", ""); t = t if any(c.isupper() for c in t[1:]) else title_case(t); e = max(min(e, s + 1.2), s + .08)
            if chunk and (len(chunk) >= most or s - chunk[-1][2] > gap): flush()
            chunk.append((t, s, e))
            if "|" in w or re.search(r'[.?!*"]$', t) or (t.endswith(",") and len(chunk) >= 2 and "^" not in w): flush()
        flush(); caps.sort(key=lambda c: c[0]); tr = self.track("text", "Captions")
        for i, (a, b, ws) in enumerate(caps): self.d.add_caption(tr, a, min(max(b, a + .3), caps[i + 1][0] if i + 1 < len(caps) else self.end, self.end) - a, ws)
        self.d.fix_caption_overlaps(tr); self.caps = caps; return caps

    def align(self, text):
        """corrected text -> word times from work/words.json; words whisper did not hear get times in between"""
        import difflib
        n = lambda s: re.sub(r"[\W_]", "", s.lower()); T = text.split()

        def lay(name):
            f = self.work / name; H = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []; at, sure = [None] * len(T), [False] * len(T)
            for tag, i0, i1, j0, j1 in difflib.SequenceMatcher(None, [n(t) for t in T], [n(h["w"]) for h in H], False).get_opcodes():
                if tag == "equal" or (tag == "replace" and i1 - i0 == j1 - j0):
                    for i, j in zip(range(i0, i1), range(j0, j1)): at[i] = (H[j]["s"], H[j]["e"]); sure[i] = tag == "equal"
                elif tag == "replace":
                    a, b = H[j0]["s"], H[j1 - 1]["e"]
                    for q, i in enumerate(range(i0, i1)): at[i] = (round(a + (b - a) * q / (i1 - i0), 2), round(a + (b - a) * (q + 1) / (i1 - i0), 2))
            return at, sure
        (V, vs), (R, rs) = lay("words.json"), lay("words_ref.json"); at = [r if r and (s2 or not (v and s1)) else v for v, s1, r, s2 in zip(V, vs, R, rs)]
        doubt = [f"{T[i]} {V[i][0]:.2f}/{R[i][0]:.2f}" for i in range(len(T)) if V[i] and R[i] and abs(V[i][0] - R[i][0]) > .15]
        if doubt: print("?? two different times heard (stream voice / reference), check on the preview:", ", ".join(doubt))
        for i in range(1, len(T)):                        # times must run forward
            if at[i] and at[i - 1] and at[i][0] < at[i - 1][0]: at[i] = V[i] if V[i] and V[i][0] >= at[i - 1][0] else None
        lost = [T[i] for i in range(len(T)) if at[i] is None]
        for i in range(len(T)):
            if at[i] is None:
                p = at[i - 1][1] if i else 0.0; j = next((q for q in range(i, len(T)) if at[q]), None); z = at[j][0] if j is not None else self.end; k = (j if j is not None else len(T)) - i; step = min(.3, max(.08, (z - p) / k)); at[i] = (round(p, 2), round(p + step, 2))
        if lost: print("!! no heard time for:", " ".join(lost), "- times are guessed, set them by hand")
        return [(t, *x) for t, x in zip(T, at)]

    # ---- sound
    def sfx(self, at, name, volume, src=None, dur=None, track="SFX"):
        """src None = where work/sounds.json heard it start, else the file's first loud moment"""
        f = self.file(name); src = self._onset(f, at) if src is None else src; return self.d.add_audio(self.track("audio", track), f, at, dur or 1.6, src, volume)

    def _onset(self, f, at):
        p = self.work / "sounds.json"; e = next((e for e in json.loads(p.read_text(encoding="utf-8"))["effects"] if e["file"] == Path(f).name and abs(e["at"] - at) < .12), None) if p.exists() else None
        if e: return max(0, e["src"] + at - e["at"])
        import numpy as np
        x = np.abs(d.audio(f, 8000)); return float(np.argmax(x > x.max() * .1)) / 8000

    def song(self, name, start=0.0, end=None, song_time=0.0, volume=.12):
        end = end or self.end; return self.d.add_audio(self.track("audio", "Music"), self.file(name), start, end - start, song_time, volume)

    # ---- done
    def finish(self, save=False, preview=True):
        f = self.d.export_json(self.work / "draft.json"); self.silence(); me = Path(__file__).parent; P = []
        if preview: P.append(subprocess.Popen([d.PY, "-X", "utf8", me / "preview.py", f, self.ref, self.work / "preview.mp4"]))
        r = subprocess.run([d.PY, "-X", "utf8", me / "verify_saved.py", f, self.ref, "--work", self.work], capture_output=True, text=True, encoding="utf-8"); [p.wait() for p in P]; print(r.stdout + r.stderr)
        if save: print(json.dumps(self.d.save(), ensure_ascii=False)[:500])
        return r.returncode == 0

    def silence(self):
        m = sorted((s["target_timerange"]["start"] / 1e6, (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6) for s in self.tr.get("Music", {"segments": []})["segments"]); t = 0.0
        for a, b in m + [(self.end, self.end)]:
            if a - t > .1: print(f"!! no music {t:.2f}-{a:.2f} (user rule: music from 0.0 to the end, never silence)")
            t = max(t, b)
