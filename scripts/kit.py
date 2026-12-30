"""kit.py : the user's reviewed style as functions, so a build file only holds the decisions of ONE edit (see examples/build_template.py).

    from kit import Kit
    k = Kit("My Short")                               # job folder; reads work/cuts.json
    k.base(mute=[(8.1, 9.07)])                        # webcam + gameplay from the cut map
    k.captions("This person might be| cheating ...")  # or k.captions([("This", 0.05), ...])
    k.headline(("Lost", RED), (" 5000 Viewers ", WHITE), ("Instantly", ORANGE), (" (emoji)", WHITE))
    k.annotation(0, 1.3, ("*Catching ", WHITE), ("Cheaters", RED), ("*", WHITE)); k.flash(8.63); k.sfx(8.63, "vine-boom", .38)
    k.song("Chopin Nocturne", start=4.66, song_time=0, volume=.9)
    k.finish()        # writes work/draft.json + preview.mp4 + strict check;   k.finish(save=True) also saves into CapCut
Numbers here come from the user's own reviews (SKILL.md, style table). Change them there and here together.
"""
import json, math, re, subprocess, sys, zlib
from pathlib import Path
import ddcore as d
from capdraft import Draft, title_case
from mystyle import get as mine, recolour, habits

FACE = dict(scale=mine("face.scale", 4.25), x=mine("face.x", 3.2472222222222222), y=mine("face.y", -0.3458333333333333))
GAME = dict(scale=mine("game.scale", 2.15), x=mine("game.x", 0.0), y=mine("game.y", -0.3182291666666667))
WINDOW = dict(scale=1.0, x=0.0, y=-0.31875)            # a pre-cropped 1080x1308 clip in the gameplay window (canvas y 612-1920)
FULL = dict(scale=1.0, x=0.0, y=0.0)
CAPTION = dict(y=mine("caption.y", -0.6131), scale=mine("caption.scale", 0.7177))      # mine() = the latest value the user left in a reviewed video, else the number here.
                      # the user set all 55 captions of The Bob Incident to this (2026-12-26); before: y -0.46, scale 0.86
LABEL_Y = dict(annotation=mine("annotation.y", -0.435), sfx_label=mine("sfx_label.y", -0.12))     # annotations just above the captions (user, 2026-12-26); sound labels stayed at -0.12
HEADLINE_Y = mine("headline.y", 0.2919)                                    # user, 2026-12-26
WHITE, RED, ORANGE, GREEN, YELLOW = "#ffffff", "#ff0000", "#ff8c00", "#00ff00", "#ffff00"

START_VOLUME = (("knife stab", 1.0), ("gift ping", .30), ("vine", .38), ("suspense", .35), ("typing", 1.33), ("pop", .40), ("ping", .40), ("bonk", 1.0), ("bamboo", 1.0), ("correct", 1.0), ("teleport", .50), ("leave", .70), ("shutter", 1.0), ("click", 1.0), ("crickets", .62), ("record scratch", .37), ("sad violin", .25), ("breaking glass", .75), ("huh voice", .45), ("crowd ooh", .30), ("wow voice", .36), ("oof voice", .52), ("oh no voice", .45), ("metal clang", 1.0), ("air horn", .32), ("piano hit", .46))      # until mystyle.py has learned one


class Kit:
    def __init__(self, job, project=None):
        self.job = Path(job) if Path(job).is_absolute() else d.JOBS / job; self.work = self.job / "work"; self.J = json.loads((self.work / "cuts.json").read_text(encoding="utf-8")); self.ref = next((f for f in sorted(self.job.glob("reference.*")) if f.suffix in (".webm", ".mp4", ".mkv")), None) if not self.J.get("own") else None      # an own cut has nothing to compare with
        for r in self.J["raws"]:
            P = d.probe(r)
            if P["width"] < 1.3 * P["height"]: raise SystemExit(f"{Path(r).name} is {P['width']}x{P['height']}: kit.py needs landscape raw footage (webcam in a corner over the gameplay). For anything else build on capdraft.py directly.")
        self.cuts = [dict(c) for c in self.J["cuts"]]; self.d = Draft(project or d.PROJECT); self.d.clear_tracks(); self.tr = {}; self.assets = self.d.dir / "capcut_assets"; self.end = round(self.cuts[-1]["end"] * 30) / 30
        self.lib = {p.name: p for p in d.LIBRARY.iterdir() if p.suffix.lower() in d.AUDIO_EXT}

    def track(self, kind, name):
        if name not in self.tr: self.tr[name] = self.d.add_track(kind, name)
        return self.tr[name]

    def on(self, raw_second, nth=0, raw=0):
        """the moment on the timeline where this second of the raw is shown (nth = 1: the second time, when the opening comes back).
        For flashes, sounds and labels on something you SEE: they stay right when the cut changes."""
        got = [round((raw_second - c["offset"]) * 30) / 30 for c in self.cuts if c["raw"] == raw and c["start"] - .001 <= raw_second - c["offset"] < c["end"]]
        if len(got) <= nth: raise SystemExit(f"second {raw_second} of the raw is not in this cut" + (f" {nth + 1} times" if nth else ""))
        return got[nth]

    def file(self, name):
        """library file by the start of its name; must be unambiguous"""
        if Path(name).is_file(): return str(name).replace("\\", "/")
        m = [p for n, p in self.lib.items() if n.lower().startswith(name.lower())] or [p for n, p in self.lib.items() if name.lower() in n.lower()]
        if len(m) != 1: raise SystemExit(f"'{name}' fits {len(m)} library files: {[p.name for p in m][:6]}")
        return m[0].as_posix()

    # ---- picture
    def shot(self, raw_second, raw=0, box=None):
        """one real frame of the raw as a picture (for a poster); box = (left, top, width, height) in raw pixels"""
        from PIL import Image
        r = self.J["raws"][raw]; P = d.probe(r); im = Image.fromarray(d.frame(r, raw_second, size=(P["width"], P["height"]))); return im.crop((box[0], box[1], box[0] + box[2], box[1] + box[3])) if box else im

    def overlay(self, picture, at, dur, layer="Overlays"):
        """a drawn picture over the video, no fade: from overlays.py (arrow, poster, stamp, counter) or the path of a see-through 1080x1920 PNG"""
        if not isinstance(picture, (str, Path)):
            o = self.work / "overlays"; o.mkdir(exist_ok=True); p = o / f"{zlib.crc32(picture.tobytes()):08x}.png"; p.exists() or picture.save(p); picture = p
        free = lambda n: n not in self.tr or all(at + dur <= s["target_timerange"]["start"] / 1e6 + .002 or at >= (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6 - .002 for s in self.tr[n]["segments"])
        name = next(n for n in [layer] + [f"{layer} {i}" for i in range(2, 9)] if free(n)); s = self.d.add_styled("flash_red", self.track("video", name), at, dur, path=Path(picture).as_posix(), **FULL); s["clip"]["alpha"] = 1.0
        an = {m["id"] for m in self.d.content["materials"].get("material_animations", [])}; s["extra_material_refs"] = [r for r in s["extra_material_refs"] if r not in an]; return s

    def boxes(self, face, game, seam=800):
        """another layout than the usual one, measured on a raw frame: face = (left, top, width) of the webcam piece, game = (left, top, width) of the game piece, in raw pixels; seam = canvas y between them.
        The game is cut out with ffmpeg, so nothing outside its box (a logo, the chat, a friends list) can get into the picture. Instead of base()"""
        P = [d.probe(r) for r in self.J["raws"]]; f = 1080 / face[2]; low = 1920 - seam; gw = game[2]; gh = round(gw * low / 1080 / 2) * 2; F, G = self.track("video", "Facecam"), self.track("video", "Gameplay"); CO = {}; self.assets.mkdir(parents=True, exist_ok=True)
        if (seam / f) + face[1] > P[0]["height"] or game[1] + gh > P[0]["height"] or max(game[0] + gw, face[0] + face[2]) > P[0]["width"] or min(*face, *game) < 0: raise SystemExit(f"these boxes leave the raw picture ({P[0]['width']}x{P[0]['height']}): the game box needs {gw}x{gh}, the webcam {face[2]}x{seam / f:.0f}")
        for c in self.cuts:
            raw = str(self.J["raws"][c["raw"]]).replace("\\", "/"); w, h = P[c["raw"]]["width"], P[c["raw"]]["height"]; a, b = (round(c[q] * 30) / 30 for q in ("start", "end")); src = c["start"] + c["offset"]
            self.d.add_video(F, raw, a, b - a, src, volume=1.0, scale=f * w / 1080 if w * 1920 >= h * 1080 else f * h / 1920, x=((w / 2 - face[0]) * f - 540) / 540, y=(960 - (h / 2 - face[1]) * f) / 960)
            out = self.assets / f"game_{zlib.crc32(repr((raw, round(src, 3), round(b - a, 3), game, seam)).encode()):08x}.mp4"
            if not out.exists():
                r = d.run([d.FF, "-v", "error", "-y", "-ss", f"{src:.4f}", "-t", f"{b - a + .3:.3f}", "-i", raw, "-an", "-vf", f"crop={gw}:{gh}:{game[0]}:{game[1]},setpts=PTS-STARTPTS", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", out], 600, True)
                if r.returncode: raise RuntimeError("the game cut-out failed: " + r.stderr[-400:])
            self.d.add_video(G, out.as_posix(), a, b - a, 0.0, volume=0.0, scale=1.0, x=0.0, y=(960 - (seam + low / 2)) / 960); CO[out.as_posix()] = [raw, src]
        (self.work / "cutouts.json").write_text(json.dumps(CO, indent=1), encoding="utf-8")

    def enlarged(self):
        """how many times the raw picture is blown up on each layer. Approved Shorts: 1.8 (1440p) and 2.4; "nearly unwatchable": 3.2 (1080p, 29 Dec 2026)"""
        from learn import timeline
        size, out = {}, {}
        for z in timeline(self.d.content):
            if z["kind"] != "videos" or z["photo"] or not z["visible"]: continue
            if z["path"] not in size: P = d.probe(z["path"]); size[z["path"]] = min(1080 / max(1, P["width"]), 1920 / max(1, P["height"]))
            out[z["track"]] = max(out.get(z["track"], 0), size[z["path"]] * z["scale"])
        return out

    def base(self, mute=(), cuts=None, zoom=None):
        """webcam + gameplay for every slice. mute = [(from, to)] on the timeline: picture stays, the stream's sound is off.
        A slice the reference fast-forwards: k.cuts[i]["speed"] = 11 before base() (measured rate; its sound goes off by itself).
        zoom None = the setting "zooms". Without zooms a shot the cut map split only because the reference zooms is one slice again."""
        zoom = bool(d.CFG.get("zooms")) if zoom is None else zoom
        face, game = self.track("video", "Facecam"), self.track("video", "Gameplay"); marks = sorted({t for m in mute for t in m}); rows = []
        use = [dict(c) for c in cuts or self.cuts]
        if not zoom:
            one = []
            for c in use:
                q = one[-1] if one else None
                if q and (q.get("framing") or c.get("framing")) and q["raw"] == c["raw"] and q.get("speed", 1) == c.get("speed", 1) == 1 and abs(q["offset"] - c["offset"]) < .001 and abs(q["end"] - c["start"]) < .001: q["end"] = c["end"]; q["framing"] = q.get("framing") or c.get("framing")
                else: one.append(c)
            use = one
        for c in use:
            for a, b in zip([c["start"]] + [t for t in marks if c["start"] < t < c["end"]], [t for t in marks if c["start"] < t < c["end"]] + [c["end"]]): rows.append((round(a * 30) / 30, round(b * 30) / 30, c))
        for a, b, c in rows:
            raw = str(self.J["raws"][c["raw"]]).replace("\\", "/"); sp = c.get("speed", 1.0); src = c["start"] + c["offset"] + (a - c["start"]) * sp; vol = 0.0 if sp != 1 or any(x - .02 <= a and b <= y + .02 for x, y in mute) else 1.0
            if vol == 0 and self.d.content["tracks"]: print(f"muted on purpose: {a:.2f}-{b:.2f}")
            self.d.add_video(face, raw, a, b - a, src, volume=vol, speed=sp, **FACE); z = c.get("framing")
            if zoom and z and sp == 1 and abs(c.get("zoom", 1) - 1) > .06:
                clip = self.bake(raw, c, z); self.d.add_video(game, clip, a, b - a, a - c["start"], volume=0.0, **WINDOW)
            else: self.d.add_video(game, raw, a, b - a, src, volume=0.0, speed=sp, **GAME)

    def bake(self, raw, c, z):
        """punch-in / slow zoom as a small window clip (1080x1308, 60 fps), following the measured zoom curve; key times count from the start of the cut"""
        self.assets.mkdir(parents=True, exist_ok=True); P = d.probe(raw); W, H = P["width"], P["height"]; T = c["end"] - c["start"]; keys = [(max(0, k["t"]), k["zoom"]) for k in z["keys"]] or [(0, c["zoom"])]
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

    def flash(self, at, kind="red", dur=None, alpha=None):
        """leave dur and alpha out: the user sets every flash, soft ones too, to the same strength and length by hand"""
        dur = dur or mine("flash.dur", .367); alpha = mine("flash.alpha") if alpha is None else alpha
        t = self.track("video", "Flashes")
        if kind in ("red", "green"): s = self.d.add_styled("flash_" + kind, t, at, dur)
        else:
            p = self.assets / f"flash_{kind}.png"         # any colour name: white, black, teal ... (made once, kept with the project)
            if not p.exists(): from PIL import Image; self.assets.mkdir(parents=True, exist_ok=True); Image.new("RGB", (1080, 1920), kind).save(p)
            s = self.d.add_styled("flash_red", t, at, dur, path=p.as_posix(), **FULL)
        if alpha is not None: s["clip"]["alpha"] = alpha
        for m in self.d.content["materials"].get("material_animations", []):      # the fade lasts as long as the flash, as the user leaves it
            if m["id"] in s["extra_material_refs"]: [q.update(duration=s["target_timerange"]["duration"]) for q in m.get("animations", []) if q.get("name") == "Fade Out"]
        t["segments"].sort(key=lambda s: s["target_timerange"]["start"]); return s

    # ---- text
    def headline(self, *runs, y=None):
        """always ONE line: long titles get 0.64, still too long = smaller letters (capdraft.one_line)"""
        n = sum(len(t) for t, _ in runs); s = self.d.add_styled("headline", self.track("text", "Headline"), 0.0, self.end, runs=list(recolour("headline", runs)), scale=.64 if n > 24 else None, y=HEADLINE_Y if y is None else y); self._grow(s, "headline"); return self.d.one_line(s, "headline")

    @staticmethod
    def _grow(s, role):
        """bigger or smaller, as the user last made this kind of text"""
        f = mine(role + ".factor", 1); s["clip"]["scale"] = {k: v * f for k, v in s["clip"]["scale"].items()}

    def annotation(self, at, dur, *runs, role="annotation", **kw): kw.setdefault("y", LABEL_Y[role]) if role in LABEL_Y else None; runs = recolour(role, self._star(runs)); s = self.d.add_styled(role, self.track("text", "Annotations"), at, dur, runs=list(runs), **kw); self._grow(s, role); return self.d.one_line(s, role)

    def ad(self, text=None, at=0.0, dur=5.0, x=-.78, y=.93, scale=.7207):
        """the paid mark, small in the corner, from the first second. On a layer of its own, so its place is never learned as the place of other labels"""
        return self.d.add_styled("sfx_label", self.track("text", "Ad"), at, dur, runs=[(text or d.CFG.get("paid") or "#ad", WHITE)], x=x, y=y, scale=scale)

    @staticmethod
    def _star(runs):
        """the closing * takes the colour of the word before it (the user recoloured it by hand twice, 2026-12-25 and 26)"""
        return (*runs[:-1], ("*", runs[-2][1])) if len(runs) > 1 and runs[-1][0] == "*" else runs

    def captions(self, words, most=3, gap=.45):
        """words: [("Text", start[, end])] or one string laid over work/words.json. '|' after a word = new caption here, '^' = no break here."""
        if isinstance(words, str):
            open_ = re.findall(r"\{[^}]*\}|\S+\?\?(?=[\s|]|$)", words)
            if open_: raise SystemExit(f"captions still to decide: {', '.join(open_)} - look at the picture or listen, then write the right word")
            words = self.align(words)
        W = [(w[0], w[1], w[2] if len(w) > 2 and w[2] else (words[i + 1][1] if i + 1 < len(words) else self.end)) for i, w in enumerate(words)]; caps, chunk = [], []

        def flush():
            if chunk: a = chunk[0][1]; caps.append((a, max(chunk[-1][2], a + .25), [(t, s - a, e - a) for t, s, e in chunk])); chunk.clear()
        for w, s, e in W:
            t = w.replace("|", "").replace("^", ""); t = t if any(c.isupper() for c in t[1:]) else title_case(t); e = max(min(e, s + 1.2), s + .08)
            if chunk and (len(chunk) >= most or s - chunk[-1][2] > gap): flush()
            chunk.append((t, s, e))
            if "|" in w or re.search(r'[.?!*"]$', t) or (t.endswith(",") and len(chunk) >= 2 and "^" not in w): flush()
        flush(); caps.sort(key=lambda c: c[0]); tr = self.track("text", "Captions")
        for i, (a, b, ws) in enumerate(caps): s = self.d.add_caption(tr, a, min(max(b, a + .3), caps[i + 1][0] if i + 1 < len(caps) else self.end, self.end) - a, ws); s["clip"]["transform"]["y"] = CAPTION["y"]; s["clip"]["scale"] = {"x": CAPTION["scale"], "y": CAPTION["scale"]}
        self.d.fix_caption_overlaps(tr); self.caps = caps; return caps

    def align(self, text):
        """corrected text -> word times from work/words.json; words whisper did not hear get times in between"""
        import difflib
        n = lambda s: re.sub(r"[\W_]", "", s.lower()); T = text.split()

        import ytwords
        starts = [0] + [i + 1 for i, x in enumerate(T[:-1]) if "|" in x or (re.search(r'[.?!*"]$', x) and "^" not in x)]

        def lay(name):
            f = self.work / name; H = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []; got, sure = ytwords.match([x.replace("|", "").replace("^", "") for x in T], starts, H)
            return [None if j is None else (H[j]["s"], H[j]["e"]) for j in got], sure
        (V, vs), (R, rs) = lay("words.json"), lay("words_ref.json"); at = [r if r and (s2 or not (v and s1)) else v for v, s1, r, s2 in zip(V, vs, R, rs)]
        f = self.work / "words.json"
        if f.exists() and any(h.get("yt") for h in json.loads(f.read_text(encoding="utf-8"))): at = [v if v and x and abs(v[0] - x[0]) > .25 else x for v, x in zip(V, at)]      # close together: our own time is finer; far apart: YouTube was right (a shout, 2026-12-27)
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
    def sfx(self, at, name, volume=None, src=None, dur=None, track="SFX"):
        """volume None = what the user left this sound at last time. src None = where work/sounds.json heard it start, else the file's first loud moment"""
        f = self.file(name); volume = mine("sound." + Path(f).name) if volume is None else volume
        if volume is None: volume = next((v for w, v in START_VOLUME if w in Path(f).name.lower()), None)
        if volume is None: raise SystemExit(f"{Path(f).name}: never used before, give a volume (table in SKILL.md)")
        src = self._onset(f, at) if src is None else src; import capdraft; n = min(dur or 1.6, max(.05, capdraft.probe(f)[0] - src)); free = lambda q: q not in self.tr or all(at + n <= s["target_timerange"]["start"] / 1e6 + .001 or at >= (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6 - .001 for s in self.tr[q]["segments"])
        name = next(q for q in [track] + [f"SFX {i}" for i in range(2, 9)] if free(q))
        if name != track: print(f"  {Path(f).name} at {at:.2f} s: another sound still plays there, so it lies on the layer \"{name}\"")
        return self.d.add_audio(self.track("audio", name), f, at, n, src, volume)

    def _onset(self, f, at):
        p = self.work / "sounds.json"; e = next((e for e in json.loads(p.read_text(encoding="utf-8"))["effects"] if e["file"] == Path(f).name and abs(e["at"] - at) < .12), None) if p.exists() else None
        if e: return max(0, e["src"] + at - e["at"])
        import numpy as np
        x = np.abs(d.audio(f, 8000)); return float(np.argmax(x > x.max() * .1)) / 8000

    def song(self, name, start=0.0, end=None, song_time=0.0, volume=.12):
        end = end or self.end; return self.d.add_audio(self.track("audio", "Music"), self.file(name), start, end - start, song_time, volume * mine("music.factor", 1))

    # ---- the stream's own sound
    QUIET, USUAL, TOP = -22.0, -16.5, -1.0            # LUFS, LUFS, dBFS. Dr Donut's streams lie at -16.5 to -21; one at -25 was raised by hand by 8.5 dB: to -16.5, its loudest moment to -1 (30 Dec 2026)

    def voice(self, volume=None):
        """finish() does it by itself: a quietly recorded stream is raised, a usual one stays as it is. k.voice(1.4) = your own number, k.voice(1.0) = leave it alone.
        Only pieces of the raw that still play at 1.0: what a build muted or set by hand is not touched"""
        self.voiced = True; same = lambda p: str(p).replace("\\", "/").lower(); raws = {same(r) for r in self.J["raws"]}; V = {m["id"]: m.get("path", "") for m in self.d.content["materials"].get("videos", [])}
        S = [s for t in self.d.content["tracks"] for s in t["segments"] if same(V.get(s["material_id"], "")) in raws and s.get("volume") == 1.0 and abs(s.get("speed", 1) - 1) < .001]
        if not S: return None
        if volume is None:
            import numpy as np
            X = [np.frombuffer(d.run([d.FF, "-v", "error", "-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{s['target_timerange']['duration'] / 1e6:.3f}", "-i", V[s["material_id"]], "-vn", "-ac", "2", "-ar", "48000", "-f", "f32le", "-"], 120).stdout, np.float32) for s in S]
            f = self.work / "voice.wav"; x = np.concatenate(X); peak = 20 * math.log10(max(float(np.abs(x).max(initial=0)), 1e-6)); d.write_wav(f, x.reshape(-1, 2), 48000)
            m = re.findall(r"I:\s+(-?[\d.]+|-inf|nan) LUFS", d.run([d.FF, "-hide_banner", "-nostats", "-i", f, "-af", "ebur128", "-f", "null", "-"], 120, True).stderr); f.unlink(missing_ok=True); loud = float(m[-1]) if m and m[-1] not in ("nan", "-inf") else -70.0
            if loud >= self.QUIET: print(f"stream sound: {loud:.1f} LUFS, usual, left at 1.0"); return 1.0
            if loud < -45: print(f"!! stream sound: {loud:.1f} LUFS, almost silent. Not raised: is it the right sound track?"); return 1.0
            up = max(0.0, min(self.USUAL - loud, self.TOP - peak, 12.0)); volume = round(10 ** ((up + mine("voice.db", 0)) / 20), 3)
            print(f"stream sound: {loud:.1f} LUFS is quiet (usual {self.QUIET:.0f} or more), raised to volume {volume} (+{20 * math.log10(volume):.1f} dB)" + ("" if loud + up > self.QUIET else f"\n!! still quiet: one loud moment (peak {peak:.1f} dB) allows no more. Listen; k.voice(<number>) before k.finish() sets it by hand"))
        for s in S: s["volume"] = volume; s["last_nonzero_volume"] = volume or 1.0
        return volume

    # ---- done
    def review(self, **say):
        """what you decided on every part of the skill (scripts/parts.json), in the edit's own file: k.review(story="...", hook="...", looked="...", funny="oof at 12.3", event="no: nobody leaves or teleports").
        "no: why" for a part this clip does not need. A new part of the skill is asked for in the next edit by itself"""
        self.said = say

    def fine(self, part_of_line, why):
        """a point of the strict check that is right as it is: k.fine("song is not in the reference", "stand-in, the real one was not found")"""
        self.okay = getattr(self, "okay", []) + [(part_of_line, why)]

    def open_points(self, out=""):
        """what still stops the save: parts nobody decided on, parts that are said and not there, points of the check without an answer"""
        P = json.loads((Path(__file__).parent / "parts.json").read_text(encoding="utf-8")); S = getattr(self, "said", {}); f = self.job / "build.py"; no = lambda s: re.match(r"\s*no\b[:, ]*(.*)", s, re.I | re.S); left = []
        code = ""
        if f.exists():
            import ast
            T = ast.parse(f.read_text(encoding="utf-8")); T.body = [n for n in T.body if not (isinstance(n, ast.Expr) and (isinstance(n.value, ast.Constant) or getattr(getattr(n.value, "func", None), "attr", "") in ("review", "fine")))]; code = ast.unparse(T)      # comments and the answers themselves prove nothing
        for n, what in P["always"].items():
            if len(S.get(n, "").split()) < 5 or no(S.get(n, "")): left.append(f"{n} (always): {what}")
        for n, p in P["when"].items():
            s = S.get(n, ""); m = no(s)
            if n == "length" and self.end <= 40: continue
            if not s: left.append(f"{n}: not decided. When {p['when']}: {p['how']}. Else {n}=\"no: why\"")
            elif m and len(m[1].split()) < 3: left.append(f"{n}: say why this clip does not need it")
            elif not m and p["proof"] and not re.search(p["proof"], code): left.append(f"{n}: you said \"{s[:50]}\", but build.py has nothing of it")
        import publish
        from learn import timeline
        T = timeline(self.d.content); extra = [f"typing mistake on screen: {x}" for z in T if z["kind"] == "texts" for x in publish.typos(z["item"])]; big = self.enlarged(); print("enlarged: " + ", ".join(f"{n} {v:.2f} times" for n, v in big.items()) + ("   (over 2: look at the full-size pictures)" if max(big.values(), default=0) > 2 else ""))
        extra += [f"picture enlarged {v:.1f} times on {n}: it will look blurred. A better copy of the stream (1440p), a wider box, or a smaller window" for n, v in big.items() if v > 2.5]
        s = self.work / "sounds.json"; s = json.loads(s.read_text(encoding="utf-8")).get("shazam_requests", {}).get("state", "complete") if s.exists() else "complete"
        if s not in ("complete", "not asked"): extra.append(f"song search not finished ({s}): run sounds.py again later, a song may have been missed")
        if d.CFG.get("paid") and not any(z["track"] == "Ad" and z["at"] < .5 for z in T): extra.append(f"paid clip without its mark: k.ad() puts {d.CFG['paid']} on screen from the first second")
        ok = getattr(self, "okay", []); bad = [l.strip() for l in out.split("NEEDS A LOOK", 1)[1].splitlines()[1:] if l.strip()] if "NEEDS A LOOK" in out else []; bad += extra
        return left + [f"check: {l}   (repair it, or k.fine(\"part of this line\", \"why it is right\"))" for l in bad if not any(a in l and len(w.split()) >= 3 for a, w in ok)]

    def finish(self, save=False, preview=True, compound=True):
        """webcam + gameplay arrive in CapCut as one compound clip, ready for HD enhance (proven in CapCut 2026-12-27; compound.py). The preview and
        the check run on the open version first. compound=False: two open layers, only if CapCut ever shows the compound empty."""
        if not getattr(self, "voiced", False): self.voice()
        f = self.d.export_json(self.work / "draft.json"); self.silence(); [print(f"!! the user deleted this in {len(v)} videos in a row: {n} - leave it out, or say why it is here") for n, v in habits().items()]; me = Path(__file__).parent; P = []
        if preview: P.append(subprocess.Popen([d.PY, "-X", "utf8", me / "preview.py", f, self.ref or "none", self.work / "preview.mp4", *(["--full"] if "--full" in sys.argv else [])]))
        if preview: P.append(subprocess.Popen([d.PY, "-X", "utf8", me / "preview.py", f, "--stills", self.work / "full"]))
        r = subprocess.run([d.PY, "-X", "utf8", me / "verify_saved.py", f, self.ref, "--work", self.work] if self.ref else [d.PY, "-X", "utf8", me / "selfcheck.py", f, "--work", self.work], capture_output=True, text=True, encoding="utf-8"); [p.wait() for p in P]; print(r.stdout + r.stderr)
        import capdraft
        two = capdraft.breaks(self.d.content)
        if two: raise SystemExit("NOT SAVED, on-screen text would break onto two lines (always one line, make the letters smaller): " + " / ".join(two))
        left = self.open_points(r.stdout)
        if r.returncode and "NEEDS A LOOK" not in r.stdout: left.append("the strict check itself did not finish: read its message above")
        print(f"\nREVIEW: {len(left)} open" if left else "\nREVIEW: every part decided, every point of the check answered", *left, sep="\n  ")
        if save and left: raise SystemExit("NOT SAVED: " + str(len(left)) + " open points above. The project was not touched.")
        if save:
            import risk
            why = risk.gate(self.work)
            if why: raise SystemExit("NOT SAVED, still open:\n  " + "\n  ".join(why) + f"\nLet the user hear {self.work / 'LISTEN.html'}; then cut it out, or on their word: risk.py \"{self.job.name}\" --ok <second>")
        if compound:
            from learn import timeline; import compound as cp
            flat = timeline(self.d.content); cp.wrap(self.d); same = lambda A: sorted((z["kind"], z["at"], z["dur"], z["src"], z["path"], z["item"], z["volume"], z["x"], z["y"], z["scale"], z["alpha"]) for z in A)
            if same(flat) != same(timeline(self.d.content)): raise SystemExit("the compound does not hold exactly the same clips - nothing saved")
            print("webcam + gameplay wrapped in one compound clip: same clips, times and volumes as before")
        if save:
            import time
            print(json.dumps(self.d.save(), ensure_ascii=False)[:500]); (self.work / "READY.md").unlink(missing_ok=True); (self.work / "saved.txt").write_text(time.strftime("%Y-%m-%d %H:%M"), encoding="utf-8")      # no longer waiting to be saved; publish.catch_up() waits for its export
            import publish
            print(publish.EXPORT + "   <- tell the user this with every save"); print(f"next: the user reviews, enhances and exports. Then publish.py \"{self.job.name}\" (job.py also does it by itself before the next edit)")
        return not left

    def silence(self):
        m = sorted((s["target_timerange"]["start"] / 1e6, (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / 1e6) for s in self.tr.get("Music", {"segments": []})["segments"]); t = 0.0
        for a, b in m + [(self.end, self.end)]:
            if a - t > .1: print(f"!! no music {t:.2f}-{a:.2f} (user rule: music from 0.0 to the end, never silence)")
            t = max(t, b)
