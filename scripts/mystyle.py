"""mystyle.py [--show] [--undo <key>] [--rebuild] : the user's LATEST style, read from the timelines they reviewed -> <jobs>/_corrections/style.json
Runs by itself after learn.py has written down the changes, so the next build starts from the newest video exactly:
  places and sizes of captions, headline and labels; strength and length of flashes; volume of every sound effect;
  webcam and gameplay placement; music loudness (as a factor on the measured volume); label and headline size (factor); recoloured words;
  the look itself (font, colour, outline, shadow, animation) goes into <jobs>/_corrections/style_bank.json, which wins over the skill's own bank.
A value counts when most items of that kind have it: one moved label is an exception, not a style. 16:9 videos are left out.
What the user DELETES is counted over the videos: twice in a row = said loudly in the next build, never dropped silently.
"""
import collections, json, math, os, re, shutil, sys
from pathlib import Path
import ddcore as d


def flat(c, by=None):
    """(track name, segment, all materials by id) of everything, compounds opened"""
    by = {**(by or {}), **{m["id"]: (k, m) for k, a in c["materials"].items() if isinstance(a, list) for m in a if isinstance(m, dict) and "id" in m}}
    for t in c["tracks"]:
        for s in t["segments"]:
            sub = next((by[r][1] for r in s.get("extra_material_refs", []) if by.get(r, ("",))[0] == "drafts"), None)
            if sub and sub.get("draft"): yield from flat(sub["draft"], by)
            else: yield t, s, by


def role(t, s, by, total):
    if re.match(r"Ad$|Overlay|Counter|Meter|Headline Box", t.get("name") or ""): return None      # #ad and drawn pictures have places of their own, they say nothing about labels and flashes
    k, m = by.get(s["material_id"], ("", {})); an = [a.get("name") for r in s.get("extra_material_refs", []) if by.get(r, ("",))[0] == "material_animations" for a in by[r][1].get("animations", [])]
    if k == "text_templates": return "caption"
    if k == "texts": return "headline" if s["target_timerange"]["duration"] > .6 * total else "annotation" if "Type 1" in an else "event_label" if "Fade Out" in an else "sfx_label"
    if k == "videos" and m.get("type") == "photo": n = Path(m.get("path", "")).name.lower(); return "flash_green" if "green" in n else "flash" if s["target_timerange"]["duration"] < 1.2e6 else None      # a longer picture is no flash
    if k == "audios" and s["target_timerange"]["duration"] < 4e6 and m.get("duration", 0) < 6e7: return "sound"      # a short piece of a song is music


def look(s, by, r):
    """what the item looks like, without its words, place and time"""
    k, m = by[s["material_id"]]; m2 = by[m["text_info_resources"][0]["text_material_id"]][1] if k == "text_templates" else m
    if k == "videos": return "flash"
    st = json.loads(m2["content"])["styles"][0]; f = st.get("font", {}); an = sorted((a.get("name"), a.get("resource_id")) for q in s.get("extra_material_refs", []) if by.get(q, ("",))[0] == "material_animations" for a in by[q][1].get("animations", []))
    return json.dumps([Path(f.get("path", "")).name, round(st.get("size", 0), 2), st.get("bold"), st.get("italic"), st.get("strokes"), st.get("shadows"), (st.get("effectStyle") or {}).get("id"), m.get("resource_id") if k == "text_templates" else None, an, st["fill"]["content"].get("solid", {}).get("color") if r == "caption" else None], sort_keys=True)


def most(v, share=.5):
    """the value at least half of the items have (0.003 counts as equal)"""
    if not v: return None
    g = collections.Counter(round(x, 3) for x in v); x, n = g.most_common(1)[0]; near = [y for y in v if abs(y - x) < .003]; return round(sum(near) / len(near), 4) if len(near) >= share * len(v) else None


def read(c):
    """{key: value} of one reviewed timeline"""
    total = c.get("duration") or 1; R = collections.defaultdict(list); out = {}
    for t, s, by in flat(c):
        r = role(t, s, by, total)
        if r: R[r].append((s, by))
    for r in ("caption", "headline", "annotation", "event_label", "sfx_label"):
        L = [s["clip"] for s, _ in R[r] if s.get("clip")]
        if r == "headline": L = L[:1]
        for k, f in (("y", lambda q: q["transform"]["y"]), ("x", lambda q: q["transform"]["x"]), ("scale", lambda q: q["scale"]["x"])):
            v = most([f(q) for q in L]) if len(L) >= (1 if r == "headline" else 2) or k == "y" else None
            if v is not None and not (k == "scale" and r != "caption") and not (k == "x" and r != "caption"): out[f"{r}.{k}"] = v
    F = R["flash"]; a, u = most([s["clip"]["alpha"] for s, _ in F]), most([s["target_timerange"]["duration"] / 1e6 for s, _ in F])
    if a is not None: out["flash.alpha"] = a
    if u is not None: out["flash.dur"] = u
    G = collections.defaultdict(list); [G[Path(by[s["material_id"]][1].get("path", "")).name].append(s) for s, by in R["sound"]]
    for n, L in G.items():
        v = most([s["volume"] for s in L])
        if n and v: out[f"sound.{n}"] = v
    return out, R


def words_of(s, by):
    k, m = by[s["material_id"]]; return json.loads((by[m["text_info_resources"][0]["text_material_id"]][1] if k == "text_templates" else m)["content"])


def what(s, by):
    """name of an item, to find it again in the other version"""
    k, m = by[s["material_id"]]; return Path(m.get("path", "")).name if k in ("videos", "audios") else words_of(s, by)["text"]


def pairs(Q, R, r, near=.8):
    """[(built, reviewed)] of one role, and the built ones that are gone"""
    left = list(R[r]); out, gone = [], []
    for s, by in Q[r]:
        t = s["target_timerange"]["start"] / 1e6; n = what(s, by); c = [(abs(z[0]["target_timerange"]["start"] / 1e6 - t), i) for i, z in enumerate(left) if what(*z) == n]; c = min(c, default=(9, 0))
        if c[0] <= near: out.append(((s, by), left.pop(c[1])))
        else: gone.append(n)
    return out, gone


def factors(was, now, Q, R, S):
    """changes that are a ratio: {key: (new value, text for the user)}"""
    from learn import timeline
    out = {}

    def ratio(key, v, say):
        k = most(v) if v else None                         # most items by the same ratio
        if k and abs(k - 1) > .02: out[key] = (round(S.get(key, {}).get("value", 1) * k, 4), f"{say} x{k:.2f}")
    for r in ("headline", "annotation", "event_label", "sfx_label"):
        P, _ = pairs(Q, R, r); ratio(r + ".factor", [round(b[0]["clip"]["scale"]["x"] / a[0]["clip"]["scale"]["x"], 2) for a, b in P], r + " size")
        C = collections.defaultdict(set)
        for a, b in P:
            u, w = ([st["fill"]["content"].get("solid", {}).get("color") for st in words_of(*z)["styles"]] for z in (a, b))
            if len(u) == len(w): [C["%02x%02x%02x" % tuple(round(x * 255) for x in p)].add("%02x%02x%02x" % tuple(round(x * 255) for x in q)) for p, q in zip(u, w) if p and q]
        for p, q in C.items():
            if len(q) == 1 and q != {p} and (len(P) > 1 or r == "headline"): out[f"{r}.color.{p}"] = (min(q), f"{r}: colour {p} -> {min(q)}")      # every such word was recoloured alike
    A, B = timeline(was), timeline(now); base = lambda L, loud: [z for z in L if z["kind"] == "videos" and not z["photo"] and z["visible"] and z["speed"] == 1 and (z["volume"] > 0) == loud]
    for n, loud in (("face", True), ("game", False)):
        a, b = base(A, loud), base(B, loud)
        for k in ("scale", "x", "y"):
            u, w = most([z[k] for z in a], .7), most([z[k] for z in b], .7)
            if None not in (u, w) and abs(u - w) > .003: out[f"{n}.{k}"] = (w, f"{'webcam' if loud else 'gameplay'} {k}: {u} -> {w}")
    song = lambda L: [z for z in L if z["kind"] == "audios" and z["dur"] >= 4]; v = []
    for z in song(A):
        m = min((q for q in song(B) if q["item"] == z["item"]), key=lambda q: abs(q["at"] - z["at"]), default=None)
        if m and z["volume"] > 0 and m["volume"] > 0: v.append(round(m["volume"] / z["volume"], 2))
    ratio("music.factor", v, "music loudness"); u, w = (most([z["volume"] for z in base(L, True)], .7) for L in (A, B))
    if u and w and u != 1 and abs(w / u - 1) > .02: q = 20 * math.log10(w / u); out["voice.db"] = (round(S.get("voice.db", {}).get("value", 0) + q, 2), f"voice of a quiet stream {q:+.1f} dB")      # only where kit.voice() had raised it: a usual stream teaches nothing about quiet ones
    return out


def update(was, now, name, stamp):
    """was / now = built and reviewed timeline. Returns lines for the user."""
    cv = now.get("canvas_config") or {}
    if cv.get("width", 0) > cv.get("height", 1): return ["style: 16:9 video, not used for the Shorts style"]
    f = d.CORRECTIONS / "style.json"; S = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}; say = []; new, R = read(now); old, Q = read(was)
    mine = [r for r in Q if r in ("caption", "headline", "annotation", "event_label", "sfx_label")]; total = sum(len(Q[r]) for r in mine); found = sum(len(pairs(Q, R, r, 3)[0]) for r in mine)
    if total and found < .3 * total: return [f"style: only {found} of {total} texts of my build are still there: another video, or cleared? Nothing learned"]
    for k, v in new.items():
        p = S.get(k, {}).get("value")
        if p is not None and abs(p - v) < .003: S[k]["seen"] = S[k].get("seen", 1) + 1; S[k]["at"] = stamp; continue
        S[k] = dict(value=v, frm=name, at=stamp, seen=1, by="user" if k in old and abs(old[k] - v) >= .003 else "kept as built")
        if S[k]["by"] == "user": say.append(f"{k}: {old[k]} -> {v}")
    for k, (v, txt) in factors(was, now, Q, R, S).items(): S[k] = dict(value=v, frm=name, at=stamp, seen=1, by="user"); say.append(txt)
    H = S.setdefault("_deleted", {})
    for r in ("caption", "annotation", "event_label", "sfx_label", "flash", "flash_green", "sound"):
        P, gone = pairs(Q, R, r); names = collections.Counter(gone) if r == "sound" else {r: len(gone)} if len(gone) > len(Q[r]) / 2 else {}
        for n, c in names.items():
            total = sum(what(*z) == n for z in Q[r]) if r == "sound" else len(Q[r])
            if c > total / 2: H.setdefault(n, []).append(name); say.append(f"you deleted {c} of {total}: {n[:40]}")
        for n in ({what(*z) for z in Q[r]} if r == "sound" else {r}):
            if Q[r] and n not in names: H.pop(n, None)                # kept this time: no habit
    changed = []
    for r in ("caption", "headline", "annotation", "event_label", "sfx_label"):
        a, b = [look(s, by, r) for s, by in Q[r]], [look(s, by, r) for s, by in R[r]]
        if a and b: x, n = collections.Counter(b).most_common(1)[0]; changed += [(r, x)] if n > len(b) / 2 and x not in a else []
    if changed: say += copy_look(R, changed, name, stamp)
    f.write_text(json.dumps(S, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8"); return ["style for the next video: " + ("; ".join(say) if say else "nothing new, same as this one")]


def copy_look(R, changed, name, stamp):
    import capdraft as cd
    out = d.CORRECTIONS / "style_bank.json"; full = cd.load_bank(); bank = json.loads(cd.expand(out.read_text(encoding="utf-8"))) if out.exists() else {}; say = []
    if out.exists(): shutil.copy2(out, d.CORRECTIONS / f"style_bank_before_{stamp}.json")
    for r, x in changed:
        s, by = next((s, by) for s, by in R[r] if look(s, by, r) == x); s = json.loads(json.dumps(s)); s["clip"]["scale"] = (full.get(r) or {"seg": s})["seg"]["clip"]["scale"]; bank[r] = {"track": (full.get(r) or full["annotation"])["track"], "seg": s, "mats": cd._collect(by, [s["material_id"]] + s.get("extra_material_refs", [])), "from": f"reviewed edit {name} {stamp}"}; say.append(f"{r}: new look copied")
    out.write_text(cd.contract(json.dumps(bank, ensure_ascii=False, indent=0)), encoding="utf-8"); return say


def get(key, default=None):
    f = d.CORRECTIONS / "style.json"
    if not hasattr(get, "S"): get.S = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    v = get.S.get(key); return v["value"] if isinstance(v, dict) and "value" in v else default


def recolour(role, runs):
    return tuple((t, "#" + get(f"{role}.color.{c.lstrip('#').lower()}", c.lstrip("#"))) for t, c in runs)


def habits():
    """things deleted in at least the last two videos that had them"""
    get("x"); return {n: v for n, v in get.S.get("_deleted", {}).items() if len(v) >= 2}


def undo(key):
    f = d.CORRECTIONS / "style.json"; S = json.loads(f.read_text(encoding="utf-8")); b = d.CORRECTIONS / "style_bank.json"
    if key in S: S.pop(key); f.write_text(json.dumps(S, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8"); print(f"{key}: back to the skill's own value")
    elif b.exists() and key in (B := json.loads(b.read_text(encoding="utf-8"))): B.pop(key); b.write_text(json.dumps(B, ensure_ascii=False), encoding="utf-8"); print(f"{key}: back to the skill's own look")
    else: print(f"nothing learned under '{key}'")


def rebuild():
    """from every reviewed video so far, oldest first"""
    (d.CORRECTIONS / "style.json").unlink(missing_ok=True); global copy_look; keep = copy_look; copy_look = lambda *a: []                # looks are only copied from a fresh review
    for p in sorted(d.CORRECTIONS.glob("*/reviewed.json")):
        was, now = (json.loads((p.parent / n).read_text(encoding="utf-8")) for n in ("built.json", "reviewed.json")); print(p.parent.name, *update(was, now, p.parent.name, p.parent.name))
    copy_look = keep


if __name__ == "__main__":
    if "--rebuild" in sys.argv: rebuild()
    if "--undo" in sys.argv: undo(sys.argv[sys.argv.index("--undo") + 1])
    f = d.CORRECTIONS / "style.json"; [print(f"{k:58s} {v['value']:<8} {v['by']:14s} seen {v['seen']}  {v['frm'][:30]}") for k, v in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}).items() if k != "_deleted"]; [print(f"deleted again and again: {n} ({len(v)} videos)") for n, v in habits().items()]
