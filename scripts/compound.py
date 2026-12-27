"""compound.py : puts webcam + gameplay into ONE compound clip, the way the user does by hand after every edit (so HD enhance is one click on one clip).
Pattern: styles/compound_template.json, taken from a compound CapCut 9.9 made in this project. CapCut keeps every compound twice: inside the timeline
(materials.drafts[].draft) and as files in <project>/subdraft/<id>/. The preview video of a compound (Resources/combination/...) is made by CapCut itself
later; until then its path is empty, which CapCut's own saves show as well.
HD enhance cannot be switched on from here: CapCut renders the improved picture itself, the file only points at the result.
"""
import copy, json, os, time, uuid
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "styles" / "compound_template.json"
HOLD = "##_draftpath_placeholder_0E685133-18CE-45ED-8CB8-2904A212EC80_##"           # CapCut's own name for "this project's folder"


def uid(): return str(uuid.uuid4()).upper()


def wrap(D, names=("Facecam", "Gameplay")):
    """D = capdraft.Draft with a finished build. The named video tracks, and any video layer lying under or between them, become one compound.
    Layers above (flashes, pictures) stay outside. Side files are written by files()."""
    c = D.content; G = json.loads(TEMPLATE.read_text(encoding="utf-8")); own = [i for i, t in enumerate(c["tracks"]) if t.get("name") in names and t["segments"]]; tr = [t for t in c["tracks"][:max(own, default=-1) + 1] if t["type"] == "video" and t["segments"]]      # a background under the webcam must not end up on top of it
    if not tr: raise RuntimeError("nothing to wrap: no Facecam / Gameplay track")
    if c["materials"].get("drafts"): raise RuntimeError("there is a compound on the timeline already")
    pool = {m["id"]: (k, m) for k, a in c["materials"].items() if isinstance(a, list) for m in a if isinstance(m, dict) and "id" in m}; need = {s["material_id"] for t in tr for s in t["segments"]} | {r for t in tr for s in t["segments"] for r in s["extra_material_refs"]}
    other = {i for t in c["tracks"] if t not in tr for s in t["segments"] for i in (s["material_id"], *s["extra_material_refs"])}
    if need & other: raise RuntimeError("webcam / gameplay share materials with another layer")
    begin = min(s["target_timerange"]["start"] for t in tr for s in t["segments"]); end = max(s["target_timerange"]["start"] + s["target_timerange"]["duration"] for t in tr for s in t["segments"]) - begin; k = c.get("config", {}).get("combination_max_index") or 1; name, me = f"Compound clip{k}", uid()
    if "config" in c: c["config"]["combination_max_index"] = k + 1
    inner = G["inner"]; inner.update(id=me, name=name, duration=end, canvas_config=copy.deepcopy(c["canvas_config"]), platform=copy.deepcopy(c.get("platform", inner["platform"])))
    for i, t in enumerate(tr):
        q = copy.deepcopy(t); q.update(id=uid(), name="", is_default_name=True, flag=2 if i else 0, attribute=0); inner["tracks"].append(q)
        for s in q["segments"]: s["track_render_index"] = i; s["render_index"] = i * 100; s["target_timerange"]["start"] -= begin
    for i in need: kind, m = pool[i]; inner["materials"].setdefault(kind, [])
    for kind, a in c["materials"].items():
        if isinstance(a, list) and any(isinstance(m, dict) and m.get("id") in need for m in a): inner["materials"][kind] = [m for m in a if m.get("id") in need]; c["materials"][kind] = [m for m in a if m.get("id") not in need]
    for m in inner["materials"].get("sound_channel_mappings", []): m["type"] = m.get("type") or "none"      # as CapCut writes it
    base = HOLD + "\\subdraft\\" + me + "\\"; w = dict(G["wrap"], id=uid(), combination_id=uid(), draft=inner, draft_file_path=base + "draft_content.json", draft_cover_path=base + "draft_cover.jpg", draft_config_path=base + "sub_draft_config.json")

    def shell(into, at=0):
        refs = [w["id"]]
        for kind, m in G["refs"]: n = dict(copy.deepcopy(m), id=uid()); into.setdefault(kind, []).append(n); refs.append(n["id"])
        m = dict(copy.deepcopy(G["mat"]), id=uid(), material_name=name, duration=end, width=c["canvas_config"]["width"], height=c["canvas_config"]["height"], path=""); into.setdefault("videos", []).insert(0, m); s = copy.deepcopy(G["seg"]); r = {"start": 0, "duration": end}
        s.update(id=uid(), material_id=m["id"], extra_material_refs=refs, target_timerange=dict(r, start=at), source_timerange=dict(r), render_index=0, track_render_index=0); return s
    first = tr[0]; first["segments"] = [shell(c["materials"], begin)]; c["materials"]["drafts"] = [w]; c["tracks"] = [t for t in c["tracks"] if t is first or t not in tr]
    c["tracks"].insert(0, c["tracks"].pop(c["tracks"].index(first)))
    for i, t in enumerate(c["tracks"]):
        for s in t["segments"]: s["track_render_index"] = i
    side = G["file"]; side.update(id=uid(), platform=copy.deepcopy(inner["platform"])); t = {k: v for k, v in first.items() if k != "segments"}; t.update(id=uid(), name="", is_default_name=True, segments=[shell(side["materials"])]); side["tracks"] = [t]; real = lambda p: p.replace(HOLD, D.dir.as_posix())
    side["materials"]["drafts"] = [dict(w, **{q: real(w[q]) for q in ("draft_file_path", "draft_cover_path", "draft_config_path")})]; now = int(time.time() * 1000)
    D.side = dict(folder=D.dir / "subdraft" / me, draft=side, config=dict(G["config"], id=me, project_id=me, name=name, rough_cut_duration=end, create_time=now // 1000, import_time_ms=now), first=next((m.get("path") for m in inner["materials"]["videos"] if m.get("path")), None), src=tr[0] and inner["tracks"][0]["segments"][0]["source_timerange"]["start"] / 1e6)
    D.compound = w["id"]; return name


def files(D):
    """the compound's own folder; written BEFORE the timeline that points at it"""
    import ddcore as d
    S = D.side; S["folder"].mkdir(parents=True, exist_ok=False)
    r = d.run([d.FF, "-v", "error", "-y", "-ss", f"{S['src']:.3f}", "-i", S["first"], "-frames:v", "1", "-vf", "scale=180:320:force_original_aspect_ratio=increase,crop=180:320", S["folder"] / "draft_cover.jpg"], 60, True)
    if r.returncode: raise RuntimeError("compound cover failed: " + r.stderr[-200:])
    for n, x in (("draft_content.json", S["draft"]), ("sub_draft_config.json", S["config"])):
        tmp = S["folder"] / (n + ".tmp_cc"); tmp.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"); os.replace(tmp, S["folder"] / n)
    return S["folder"]
