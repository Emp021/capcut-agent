"""learn.py [--built built.json] [--reviewed draft_content.json] : what did the user change in my edit?
Runs by itself inside Draft.clear_tracks(), BEFORE the timeline is emptied: compares the timeline I saved last with the one
that is in the project now, item by item (compound clips are opened), and keeps both plus the list in <jobs>/_corrections.
Read _corrections/LOG.md before every new edit: a change seen in two edits is a rule, add it to SKILL.md.
"""
import argparse, datetime, hashlib, json, os, re, shutil
from pathlib import Path
import ddcore as d

SKIP = ("track", "kind", "nested", "draw")


def timeline(c, at0=0.0, src0=0.0, end=1e9, nested=False, outer=None):
    """flat list of everything on a timeline, compound clips opened, times in seconds on the outer clock"""
    by = {m["id"]: (k, m) for k, a in c["materials"].items() if isinstance(a, list) for m in a if isinstance(m, dict) and "id" in m}; out = []; by = {**(outer or {}), **by}      # a compound inside a compound: its content is listed one level up
    for ti, t in enumerate(c["tracks"]):
        for s in t["segments"]:
            k, m = by.get(s["material_id"], ("?", {})); r = s["target_timerange"]; src = s.get("source_timerange") or {}; refs = [by[x] for x in s.get("extra_material_refs", []) if x in by]
            a, n = r["start"] / 1e6, r["duration"] / 1e6; sub = next((v for q, v in refs if q == "drafts"), None)
            if nested:                                   # clip to the part of the compound that is shown
                b = min(a + n, src0 + end); lead = max(0.0, src0 - a); a += lead; n = b - a
                if n <= 0: continue
            else: lead = 0.0
            if sub and sub.get("draft"): 
                cl = s.get("clip") or {}; o = cl.get("scale", {}).get("x", 1); ox, oy = cl.get("transform", {}).get("x", 0), cl.get("transform", {}).get("y", 0); inner = timeline(sub["draft"], a - src0 + at0, src.get("start", 0) / 1e6, n, True, by)
                for z in inner: z.update(order=ti + z["order"] / 100, volume=round(z["volume"] * s.get("volume", 1), 3), scale=round(z["scale"] * o, 4), x=round(z["x"] * o + ox, 4), y=round(z["y"] * o + oy, 4), alpha=round(z["alpha"] * cl.get("alpha", 1), 2), visible=z["visible"] and s.get("visible", True))
                out += inner; continue
            text, colors, box, draw = None, None, None, None
            if k == "text_templates": text = json.loads(by[m["text_info_resources"][0]["text_material_id"]][1]["content"])["text"]
            elif k == "texts":
                j = json.loads(m["content"]); text = j["text"]; box = round(m.get("fixed_width") or -1)      # the text box: widened by hand = the text had broken onto two lines
                colors = "/".join("%02x%02x%02x" % tuple(int(round(v * 255)) for v in st["fill"]["content"]["solid"]["color"]) for st in j["styles"] if st.get("fill", {}).get("content", {}).get("solid"))
            if k in ("texts", "text_templates"): draw = by[m["text_info_resources"][0]["text_material_id"]][1] if k == "text_templates" else m      # font, colours and border as they are, for preview.py
            cl = s.get("clip") or {}; p = re.sub(r"^##_draftpath_placeholder_[^#]*_##", lambda _: (d.DRAFTS / d.PROJECT).as_posix(), m.get("path") or "")      # CapCut's own way to say "project folder"
            out.append(dict(track=t.get("name") or t["type"], order=ti, kind=k, nested=nested, at=round(a - src0 + at0, 3), dur=round(n, 3), src=round(src.get("start", 0) / 1e6 + lead * s.get("speed", 1), 3), speed=round(s.get("speed", 1) or 1, 3),
                            item=text if text is not None else os.path.basename(p), path=p, photo=m.get("type") == "photo", colors=colors, volume=round(s.get("volume", 1), 3), x=round(cl.get("transform", {}).get("x", 0), 4), y=round(cl.get("transform", {}).get("y", 0), 4),
                            scale=round(cl.get("scale", {}).get("x", 1), 4), alpha=round(cl.get("alpha", 1), 2), rotation=round(cl.get("rotation", 0) or 0, 1), visible=s.get("visible", True), crop=m.get("crop") if k == "videos" else None,
                            anim=str([(z.get("name"), round(z["duration"] / 1e6, 2)) for q, v in refs if q == "material_animations" for z in v.get("animations", [])]) if k != "text_templates" else "",
                            box=box, draw=draw, effects=str(sorted(v.get("name", "") for q, v in refs if q in ("video_effects", "effects", "transitions"))), keyframes=s.get("common_keyframes") or []))
    return out


def curve(keys):
    """keyframes as plain values: CapCut rewrites their ids and order when it saves, that is not a change"""
    return sorted((k.get("property_type", ""), [(round(q["time_offset"] / 1e6, 2), [round(v, 3) for v in q.get("values", [])]) for q in k.get("keyframe_list", [])]) for k in keys)


def diff(built, reviewed):
    A, B = timeline(built), timeline(reviewed); used, out, same = set(), [], 0
    word = lambda z: f"[{z['track']}] {z['at']:.2f}-{z['at'] + z['dur']:.2f} \"{z['item'][:44]}\""
    pairs = sorted((abs(a["at"] - b["at"]) + abs(a["dur"] - b["dur"]) * .5 + (0 if a["item"] == b["item"] else 3) + abs(a["scale"] - b["scale"]), i, j) for i, a in enumerate(A) for j, b in enumerate(B) if a["kind"] == b["kind"]); mate = {}
    for w, i, j in pairs:
        if w > 2.5: break
        if i not in mate and j not in used: mate[i] = j; used.add(j)
    for i, a in enumerate(A):
        if i not in mate: out.append("DELETED " + word(a)); continue
        b = B[mate[i]]; ch = []
        for k in a:
            if k in SKIP + ("order", "path", "crop"): continue
            u, v = (curve(a[k]), curve(b[k])) if k == "keyframes" else (a[k], b[k])
            if k == "box" and u is not None and v is not None:
                if v > 0 and (u < 0 or v > u * 1.05): ch.append(f"text box {u} -> {v}: WIDENED BY HAND, my text had broken onto two lines (rule: always one line)")
                continue
            if u == v or (isinstance(u, float) and isinstance(v, float) and abs(u - v) < (.0021 if k in ("at", "dur", "src") else .003)): continue
            ch.append(f"{k}: {len(u)} -> {len(v)}" if k == "keyframes" else f"{k}: {u} -> {v}")
        if ch: out.append("CHANGED " + word(a) + "  " + "; ".join(ch))
        else: same += 1
    out += ["ADDED   " + word(b) + f"  scale {b['scale']} x {b['x']} y {b['y']} volume {b['volume']} {b['anim']} {b['effects']}" for j, b in enumerate(B) if j not in used]
    n = sum(any(m.get("draft") for m in c["materials"].get("drafts", []) or []) for c in (reviewed,))
    return out, same, len(A), bool(n)


def before_clear(folder, built=None):
    folder = Path(folder); f = folder / "draft_content.json"; ptr = d.CHECKPOINTS / folder.name / "last_built.json"
    if built is None:
        if not ptr.exists(): return "corrections: no saved copy of my last build, nothing to compare"
        built = Path(json.loads(ptr.read_text(encoding="utf-8"))["built"])
    if not Path(built).exists(): return "corrections: my last build is gone, nothing to compare"
    body = f.read_bytes(); now = json.loads(body); was = json.loads(Path(built).read_text(encoding="utf-8")); key = hashlib.sha1(body + Path(built).read_bytes()).hexdigest()[:12]
    if not any(t["segments"] for t in now.get("tracks", [])): return "corrections: the timeline is already empty (cleared by hand?), so the user's changes to the last video cannot be read"
    if json.dumps(now, sort_keys=True) == json.dumps(was, sort_keys=True): return "corrections: my last build has not been opened in CapCut yet, nothing to read"
    out, same, total, comp = diff(was, now); C = d.CORRECTIONS; C.mkdir(parents=True, exist_ok=True); log = C / "LOG.md"; old = log.read_text(encoding="utf-8") if log.exists() else "# What the user changed in my edits (newest last)\n"
    if key in old: return "corrections: already written down for this version"
    head = next((z["item"] for z in timeline(was) if z["track"] == "Headline"), folder.name); stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S"); keep = C / stamp; keep.mkdir()
    shutil.copy2(built, keep / "built.json"); (keep / "reviewed.json").write_bytes(body)
    txt = f"\n## {head} ({stamp}, id {key})\nkept as built: {same} of {total}{'; base clips wrapped in a compound' if comp else ''}\n" + ("\n".join("- " + x for x in out) or "- nothing changed") + "\n"
    log.write_text(old + txt, encoding="utf-8"); import mystyle
    try: new = "\n".join(mystyle.update(was, now, head, stamp))
    except Exception as e: new = f"!! style not updated ({type(e).__name__}: {e}); the changes above are written down, set them by hand"
    try:
        import names
        L = timeline(now); job = next((Path(z["path"]).parent for z in L if z["kind"] == "videos" and not z["photo"] and Path(z["path"]).name.startswith("raw")), None); got = names.learn_from(L, job, job.name) if job else []; new += f"\nnew names learned: {', '.join(got)}" if got else ""
    except Exception as e: new += f"\n(names not learned: {type(e).__name__}: {e})"
    return f"corrections written to {log}:{txt}{new}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--built"); ap.add_argument("--reviewed"); a = ap.parse_args()
    if a.built and a.reviewed:
        o, same, n, comp = diff(*(json.loads(Path(p).read_text(encoding="utf-8")) for p in (a.built, a.reviewed))); print(f"kept {same} of {n}" + ("; compound" if comp else "")); print("\n".join(o))
    else: print(before_clear(d.DRAFTS / d.PROJECT, a.built))
