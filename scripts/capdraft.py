"""Small CapCut draft builder (CapCut 9.x, Windows). Edits the draft named in settings (draft_name).

Clones the draft's own segments as templates (raw video segment + a 彩色弹动-2 caption group), so the user's
caption style survives. Builds video / image (flash) / audio / caption / plain-text segments, then saves with a
timestamped checkpoint and writes every CapCut 9.x mirror. Refuses to save while CapCut is running.

    from capdraft import Draft
    d = Draft()                      # the draft from settings; needs >=1 auto-caption or a banked caption
    d.clear_tracks()
    tr = d.add_track("video", "Facecam"); d.add_video(tr, path, at, dur, src, scale=4.25, x=3.247, y=-0.346)
    ...
    d.save()
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import copy, json, os, shutil, subprocess, uuid, datetime
from pathlib import Path

US = 1_000_000
DRAFTS = _S.DRAFTS
CHECKPOINTS = _S.CHECKPOINTS
FFPROBE = _S.FFPROBE


FPS = 30
# Style bank: your own harvested styles (~/.capcut-shorts/style_bank.json) win over the starter bank in this repo.
STARTER_BANK = Path(__file__).resolve().parent.parent / "styles" / "style_bank.json"
USER_BANK = _S.HOME / "style_bank.json"
BANK = USER_BANK if USER_BANK.exists() else STARTER_BANK
# Plain raw-video segment template. 2026-12-16: the timeline's first video segment was the user's COMPOUND clip
# (extra_type_option 2 + a "drafts" ref holding the whole previous edit); cloning it put the old edit inside every new
# clip and CapCut dropped all the new media paths (empty timeline). Never clone a compound: use this file.
VTEMPLATE = Path(__file__).resolve().parent.parent / "styles" / "video_template.json"


def uid(): return str(uuid.uuid4()).upper()
def us(sec): return int(round(round(sec * FPS) / FPS * US))   # snapped to the 30 fps frame grid (CapCut does this on open)


def title_case(s):
    """Capitalize each word's first letter only (CapCut's own Title Case gives "I'Ll"/"He'S")."""
    return " ".join(w[:1].upper() + w[1:] if w[:1].isalpha() else (w[:2].upper() + w[2:] if w[:1] in "*/\"(" else w)
                    for w in s.split(" "))


def _collect(byid, root_ids):
    """All materials reachable from root_ids (follows any string value that is a material id)."""
    seen, out, stack = set(), [], list(root_ids)
    while stack:
        i = stack.pop()
        if i in seen or i not in byid: continue
        seen.add(i); kind, m = byid[i]; out.append([kind, m])
        def walk(v):
            if isinstance(v, str):
                if v in byid and v not in seen: stack.append(v)
            elif isinstance(v, dict): [walk(x) for k, x in v.items() if k != "id"]
            elif isinstance(v, list): [walk(x) for x in v]
        walk(m)
    return out


def harvest(draft_name=None, out=USER_BANK):
    """Save the user's reviewed styles (segment + every material it uses) so they survive a cleared timeline.
    Roles: caption, headline, annotation (Type 1 in), event_label (Fade Out), sfx_label (no animation),
    flash_red, flash_green."""
    draft_name = _S.draft_name(draft_name)
    c = json.loads((DRAFTS / draft_name / "draft_content.json").read_text(encoding="utf-8"))
    byid = {m["id"]: (k, m) for k, arr in c["materials"].items() if isinstance(arr, list) for m in arr if isinstance(m, dict) and "id" in m}
    def anims(s):
        return [a.get("name") for r in s.get("extra_material_refs", []) if byid.get(r, ("",))[0] == "material_animations"
                for a in byid[r][1].get("animations", [])]
    src = out if out.exists() else STARTER_BANK
    bank = json.loads(_S.expand(src.read_text(encoding="utf-8"))) if src.exists() else {}
    found = {}
    for t in c["tracks"]:
        for s in t["segments"]:
            kind, m = byid.get(s["material_id"], ("", {}))
            role = None
            if kind == "text_templates": role = "caption"
            elif kind == "texts" and t.get("name") == "Headline" or (kind == "texts" and s["target_timerange"]["duration"] > 20 * US): role = "headline"
            elif kind == "texts" and "Type 1" in anims(s): role = "annotation"
            elif kind == "texts" and "Fade Out" in anims(s): role = "event_label"
            elif kind == "texts" and t.get("name") == "Annotations" and not anims(s): role = "sfx_label"   # static pop label on its SFX frame
            elif kind == "videos" and m.get("type") == "photo":
                role = "flash_green" if "green" in m.get("path", "").lower() else "flash_red"
            if role and role not in found:
                found[role] = {"track": {k: v for k, v in t.items() if k != "segments"}, "seg": s,
                               "mats": _collect(byid, [s["material_id"]] + s.get("extra_material_refs", [])),
                               "from": f"{draft_name} {datetime.date.today()}"}
    bank.update(found); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_S.contract(json.dumps(bank, ensure_ascii=False, indent=0)), encoding="utf-8")
    return sorted(found)


def probe(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_type", "-of", "json", path], capture_output=True, text=True).stdout
    j = json.loads(out or "{}"); w = h = 0
    for s in j.get("streams", []):
        if s.get("codec_type") == "video": w, h = s.get("width", 0), s.get("height", 0)
    return float(j.get("format", {}).get("duration", 0) or 0), w, h


def capcut_running():
    try: return "CapCut.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/NH"], capture_output=True, text=True).stdout
    except Exception: return False


def hex_rgb(h): h = h.lstrip("#"); return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def u16len(s): return len(s.encode("utf-16-le")) // 2


class Draft:
    def __init__(self, name=None):
        name = _S.draft_name(name)
        self.name = name; self.dir = DRAFTS / name
        self.path = self.dir / "draft_content.json"
        self.content = json.loads(self.path.read_text(encoding="utf-8"))
        c = self.content; self.byid = {}
        for k, arr in c["materials"].items():
            if isinstance(arr, list):
                for m in arr:
                    if isinstance(m, dict) and "id" in m: self.byid[m["id"]] = (k, m)
        g = json.loads(VTEMPLATE.read_text(encoding="utf-8"))
        self.t_vtrack, self.t_vseg, self.t_vmat = g["track"], g["seg"], g["mat"]
        self.t_vrefs = [tuple(r) for r in g["refs"]]
        assert all(k != "drafts" for k, _ in self.t_vrefs) and not self.t_vmat.get("extra_type_option"), "compound template"
        tt = next((t for t in c["tracks"] if t["type"] == "text" and t["segments"]), None)
        if tt is None:   # empty timeline (user cleared it): the banked caption carries track + template
            g = json.loads(_S.expand(BANK.read_text(encoding="utf-8"))).get("caption")
            if not g: raise RuntimeError("draft has no caption track and the style bank has no caption")
            self.t_ttrack = g["track"]; tt = None
        else:
            self.t_ttrack = {k: v for k, v in tt.items() if k != "segments"}
            cs = tt["segments"][0]; self.t_cseg = copy.deepcopy(cs)
            tmpl = self.byid[cs["material_id"]][1]; self.t_tmpl = copy.deepcopy(tmpl)
            tir = tmpl["text_info_resources"][0]
            self.t_text = copy.deepcopy(self.byid[tir["text_material_id"]][1])
            self.t_anim = copy.deepcopy(self.byid[cs["extra_material_refs"][0]][1])
        self._ri = {"video": 0, "text": 14000}
        if BANK.exists():   # user-reviewed caption look/position beats whatever auto-caption is on the timeline
            g = json.loads(_S.expand(BANK.read_text(encoding="utf-8"))).get("caption")
            if g:
                mats = {m["id"]: (k, m) for k, m in g["mats"]}
                self.t_cseg = copy.deepcopy(g["seg"]); self.t_tmpl = copy.deepcopy(mats[g["seg"]["material_id"]][1])
                self.t_text = copy.deepcopy(mats[self.t_tmpl["text_info_resources"][0]["text_material_id"]][1])
                self.t_anim = copy.deepcopy(mats[g["seg"]["extra_material_refs"][0]][1])

    # ---------- helpers ----------
    def _mat(self, kind, m): self.content["materials"].setdefault(kind, []).append(m); return m["id"]

    def clear_tracks(self, keep_caption_template=True):
        c = self.content
        c["tracks"] = []
        for k, v in c["materials"].items():
            if isinstance(v, list): c["materials"][k] = []

    def add_track(self, kind, name):
        base = self.t_ttrack if kind == "text" else self.t_vtrack
        t = copy.deepcopy(base); t.update(id=uid(), type=kind, name=name, is_default_name=False, segments=[])
        t["flag"] = 1 if kind == "text" else 0
        self.content["tracks"].append(t); return t

    def _seg(self, track, mat_id, refs, at, dur, src=0.0):
        s = copy.deepcopy(self.t_vseg if track["type"] != "text" else self.t_cseg)
        s.update(id=uid(), material_id=mat_id, extra_material_refs=refs,
                 target_timerange={"start": us(at), "duration": us(at + dur) - us(at)},   # end snapped, no 1 us overlaps
                 speed=1.0, track_render_index=self.content["tracks"].index(track))
        if track["type"] != "text":
            s["source_timerange"] = {"start": us(src), "duration": s["target_timerange"]["duration"]}   # exactly 1.0x
        elif s.get("source_timerange"):
            s["source_timerange"] = {"start": 0, "duration": s["target_timerange"]["duration"]}
        if "render_timerange" in s: s["render_timerange"] = {"start": 0, "duration": 0}
        if "raw_segment_id" in s: s["raw_segment_id"] = ""
        if "keyframe_refs" in s: s["keyframe_refs"] = []
        if "common_keyframes" in s: s["common_keyframes"] = []
        if "caption_info" in s and track["type"] != "text": s["caption_info"] = None
        key = "text" if track["type"] == "text" else "video"
        s["render_index"] = self._ri[key] + self.content["tracks"].index(track) * 100 + len(track["segments"])
        track["segments"].append(s); return s

    def _vrefs(self, speed=1.0):
        ids = []
        for kind, m in self.t_vrefs:
            n = copy.deepcopy(m); n["id"] = uid()
            if kind == "speeds": n["speed"] = speed
            ids.append(self._mat(kind, n))
        return ids

    # ---------- visual ----------
    def add_video(self, track, path, at, dur, src, scale=1.0, x=0.0, y=0.0, volume=1.0, alpha=1.0, speed=1.0):
        """speed != 1 only for a moment the reference visibly fast-forwards (*10X SPEED*); source = dur * speed."""
        m = copy.deepcopy(self.t_vmat); m["id"] = uid(); m["path"] = path.replace("\\", "/")
        for k in ("local_material_id", "local_id", "request_id"): m[k] = m.get(k) and uid()
        if Path(path).resolve() != Path(self.t_vmat.get("path", "")).resolve():   # a different file (e.g. an ffmpeg layer crop)
            d0, w0, h0 = probe(path)
            ha = "audio" in subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                                           capture_output=True, text=True).stdout
            m.update(width=w0, height=h0, duration=us(d0), material_name=Path(path).name, has_audio=ha)
            m["crop"] = {"lower_left_x": 0.0, "lower_left_y": 1.0, "lower_right_x": 1.0, "lower_right_y": 1.0,
                         "upper_left_x": 0.0, "upper_left_y": 0.0, "upper_right_x": 1.0, "upper_right_y": 0.0}
        self._mat("videos", m)
        s = self._seg(track, m["id"], self._vrefs(speed), at, dur, src)
        if speed != 1.0:
            s["speed"] = speed
            s["source_timerange"]["duration"] = int(round(s["target_timerange"]["duration"] * speed))
        s["clip"] = {**s["clip"], "scale": {"x": scale, "y": scale}, "transform": {"x": x, "y": y}, "alpha": alpha}
        s["volume"] = volume; s["last_nonzero_volume"] = volume if volume > 0 else 1.0
        return s

    def add_image(self, track, path, at, dur, scale=1.0, x=0.0, y=0.0, alpha=1.0):
        _, w, h = probe(path)
        m = copy.deepcopy(self.t_vmat)
        m.update(id=uid(), path=path.replace("\\", "/"), type="photo", width=w, height=h, duration=10800 * US,
                 material_name=Path(path).name, has_audio=False, local_material_id=uid())
        self._mat("videos", m)
        s = self._seg(track, m["id"], self._vrefs(), at, dur, 0.0)
        s["clip"] = {**s["clip"], "scale": {"x": scale, "y": scale}, "transform": {"x": x, "y": y}, "alpha": alpha}
        s["volume"] = 0.0
        return s

    # ---------- audio ----------
    def add_audio(self, track, path, at, dur, src=0.0, volume=1.0, name=None):
        total, _, _ = probe(path)
        dur = min(dur, max(0.05, total - src))
        m = {"app_id": 0, "category_id": "", "category_name": "local", "check_flag": 1, "copyright_limit_type": "none",
             "duration": us(total), "effect_id": "", "formula_id": "", "id": uid(), "intensifies_path": "",
             "is_ai_clone_tone": False, "is_text_edit_overdub": False, "is_ugc": False, "local_material_id": uid(),
             "music_id": uid(), "name": name or Path(path).name, "path": path.replace("\\", "/"), "query": "",
             "request_id": "", "resource_id": "", "search_id": "", "source_from": "", "source_platform": 0,
             "team_id": "", "text_id": "", "tone_category_id": "", "tone_category_name": "", "tone_effect_id": "",
             "tone_effect_name": "", "tone_platform": "", "tone_second_category_id": "", "tone_second_category_name": "",
             "tone_speaker": "", "tone_type": "", "type": "extract_music", "video_id": "", "wave_points": []}
        self._mat("audios", m)
        refs = [r for r, (kind, _) in zip(self._vrefs(), self.t_vrefs) if kind in ("speeds", "sound_channel_mappings", "vocal_separations")]
        s = self._seg(track, m["id"], refs, at, dur, src)
        s["clip"] = None; s["hdr_settings"] = None; s["uniform_scale"] = None
        s["volume"] = volume; s["last_nonzero_volume"] = volume
        return s

    # ---------- text ----------
    def _anim(self, dur, keep_caption_anim=True):
        a = copy.deepcopy(self.t_anim); a["id"] = uid()
        if keep_caption_anim:
            for x in a.get("animations", []): x["duration"] = us(dur)
        else:
            a["animations"] = []
        return self._mat("material_animations", a)

    def add_caption(self, track, at, dur, words):
        """words: [(text, start_rel_sec, end_rel_sec)] — one 彩色弹动-2 caption group, word-by-word timing."""
        text = " ".join(w for w, _, _ in words)
        t = copy.deepcopy(self.t_text); t["id"] = uid()
        cont = json.loads(t["content"]); cont["text"] = text
        for st in cont.get("styles", []): st["range"] = [0, u16len(text)]
        cont["styles"] = cont.get("styles", [])[:1]
        t["content"] = json.dumps(cont, ensure_ascii=False)
        wt, ws, we = [], [], []
        for k, (w, s0, e0) in enumerate(words):
            if k:
                wt.append(" "); ws.append(int(s0 * 1000)); we.append(int(s0 * 1000))
            wt.append(w.lower().strip(".,?!")); ws.append(int(s0 * 1000)); we.append(int(e0 * 1000))
        t["words"] = {"start_time": ws, "end_time": we, "text": wt}
        self._mat("texts", t)
        anim = self._anim(dur)
        tm = copy.deepcopy(self.t_tmpl); tm["id"] = uid()
        r = tm["text_info_resources"][0]; r["id"] = uid(); r["text_material_id"] = t["id"]; r["extra_material_refs"] = [anim]
        r["attach_info"]["duration"] = us(dur)
        self._mat("text_templates", tm)
        s = self._seg(track, tm["id"], [anim], at, dur)
        return s

    def add_title(self, track, at, dur, runs, y=0.0, x=0.0, scale=1.0, size=None):
        """Plain styled text: runs = [(text, '#rrggbb'), ...] (Poffen + outline from the caption template)."""
        t = copy.deepcopy(self.t_text); t["id"] = uid()
        cont = json.loads(t["content"]); base = cont["styles"][0]
        text = "".join(r for r, _ in runs); styles = []; pos = 0
        for r, col in runs:
            st = copy.deepcopy(base); n = u16len(r)
            st["range"] = [pos, pos + n]; st["fill"] = {"content": {"render_type": "solid", "solid": {"color": hex_rgb(col)}}}
            if size: st["size"] = size
            styles.append(st); pos += n
        cont["text"] = text; cont["styles"] = styles
        t["content"] = json.dumps(cont, ensure_ascii=False)
        t["words"] = {"start_time": [], "end_time": [], "text": []}
        self._mat("texts", t)
        anim = self._anim(dur, keep_caption_anim=False)
        s = self._seg(track, t["id"], [anim], at, dur)
        s["clip"] = {**(s.get("clip") or {}), "scale": {"x": scale, "y": scale}, "transform": {"x": x, "y": y}}
        s["caption_info"] = None
        return s

    # ---------- user-reviewed styles (style_bank.json, filled by harvest()) ----------
    def add_styled(self, role, track, at, dur, runs=None, x=None, y=None, scale=None, path=None):
        """Clone a user-reviewed segment: font, stroke/shadow, animation, alpha, position all come from the bank.
        runs = [(text, '#rrggbb'), ...] for text roles; path swaps the image for flash roles."""
        bank = json.loads(_S.expand(BANK.read_text(encoding="utf-8")))
        g = bank[role]; blob = json.dumps({"seg": g["seg"], "mats": g["mats"]}, ensure_ascii=False)
        for i in {g["seg"]["id"], *(m["id"] for _, m in g["mats"])}: blob = blob.replace(i, uid())
        g = json.loads(blob); s = g["seg"]
        for kind, m in g["mats"]:
            if kind == "material_animations" and role in ("caption",):
                for a in m.get("animations", []): a["duration"] = us(dur)
            elif kind == "material_animations":   # user rule: Type 1 is 0.5 s on labels <= 1 s; never longer than the clip
                for a in m.get("animations", []):
                    a["duration"] = min(a["duration"], us(0.5) if dur <= 1.0 else a["duration"], us(dur))
            if kind == "text_templates":
                for r in m.get("text_info_resources", []): r.get("attach_info", {}).update(duration=us(dur))
            if kind == "texts" and runs:
                cont = json.loads(m["content"]); base = cont["styles"][0]; styles, pos = [], 0
                for r, col in runs:
                    st = copy.deepcopy(base); n = u16len(r); st["range"] = [pos, pos + n]
                    st["fill"] = {"content": {"render_type": "solid", "solid": {"color": hex_rgb(col)}}}
                    styles.append(st); pos += n
                cont["text"] = "".join(r for r, _ in runs); cont["styles"] = styles
                m["content"] = json.dumps(cont, ensure_ascii=False)
                if role != "caption": m["words"] = {"start_time": [], "end_time": [], "text": []}
            if kind == "videos" and path:
                _, w, h = probe(path); m.update(path=path.replace("\\", "/"), material_name=Path(path).name, width=w, height=h)
            self._mat(kind, m)
        s["target_timerange"] = {"start": us(at), "duration": us(at + dur) - us(at)}
        if s.get("source_timerange"): s["source_timerange"] = {"start": 0, "duration": s["target_timerange"]["duration"]}
        s["track_render_index"] = self.content["tracks"].index(track)
        key = "text" if track["type"] == "text" else "video"
        s["render_index"] = self._ri[key] + self.content["tracks"].index(track) * 100 + len(track["segments"])
        if s.get("clip"):
            if x is not None: s["clip"]["transform"]["x"] = x
            if y is not None: s["clip"]["transform"]["y"] = y
            if scale is not None: s["clip"]["scale"] = {"x": scale, "y": scale}
        track["segments"].append(s); return s

    def fix_caption_overlaps(self, track):
        segs = sorted(track["segments"], key=lambda s: s["target_timerange"]["start"])
        for a, b in zip(segs, segs[1:]):
            ea = a["target_timerange"]["start"] + a["target_timerange"]["duration"]
            if ea > b["target_timerange"]["start"]:
                a["target_timerange"]["duration"] = max(100000, b["target_timerange"]["start"] - a["target_timerange"]["start"])
        track["segments"] = segs

    # ---------- save ----------
    def save(self, force=False):
        if capcut_running() and not force: raise RuntimeError("CapCut is running - close it before saving")
        if (self.dir / ".locked").exists() and not force: raise RuntimeError("draft is locked (open in CapCut)")
        c = self.content
        if c["materials"].get("drafts"): raise RuntimeError("build contains compound 'drafts' materials - old edit would be nested in the new clips")
        for m in c["materials"].get("videos", []):
            if not m.get("path") or not Path(m["path"]).exists(): raise RuntimeError(f"video material without a real file: {m.get('path')!r}")
        c["duration"] = max([s["target_timerange"]["start"] + s["target_timerange"]["duration"] for t in c["tracks"] for s in t["segments"]] or [0])
        targets = [self.path, self.dir / "template-2.tmp"]
        try:
            pj = json.loads((self.dir / "Timelines" / "project.json").read_text(encoding="utf-8"))
            td = self.dir / "Timelines" / pj["main_timeline_id"]
            if td.exists(): targets += [td / "draft_content.json", td / "template-2.tmp"]
        except Exception: pass
        ck = CHECKPOINTS / self.name / datetime.datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        meta = self.dir / "draft_meta_info.json"
        for f in targets + [meta]:
            if f.exists():
                dst = ck / f.relative_to(self.dir); dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, dst)
        body = json.dumps(c, ensure_ascii=False, separators=(",", ":"))
        written = []
        for f in targets:
            if f != self.path and not f.exists(): continue
            tmp = f.with_name(f.name + ".tmp_cc"); tmp.write_text(body, encoding="utf-8"); os.replace(tmp, f); written.append(str(f.relative_to(self.dir)))
        try:
            mj = json.loads(meta.read_text(encoding="utf-8")); mj["tm_duration"] = c["duration"]
            tmp = meta.with_name(meta.name + ".tmp_cc"); tmp.write_text(json.dumps(mj, ensure_ascii=False), encoding="utf-8"); os.replace(tmp, meta)
        except Exception: pass
        return {"saved": self.name, "duration_s": c["duration"] / US, "written": written, "checkpoint": str(ck),
                "tracks": [(t["name"], t["type"], len(t["segments"])) for t in c["tracks"]]}
