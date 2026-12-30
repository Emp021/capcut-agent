"""preview.py <draft json | "project"> <reference | none> <out.mp4> : low-quality video of the edit next to the reference, sound = the edit.
"none" (an own cut): the edit alone, a little larger. --full: 1080x1920, 30 pictures a second, no clock in the corner (about a minute more).
preview.py <draft json> --stills <folder> : one picture per piece at the FULL size of the Short. Only these show whether a face is sharp and what
is really in the corner of the picture; a small preview hid that twice (29 Dec 2026).
Drawn from the draft file itself, so it shows what is really in the timeline (compounds opened, muted clips silent, zooms as set).
Not shown exactly: animations, transitions and emoji (texts have their real font, colours and border, at the right time and place).
"""
import re, sys, tempfile, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import ddcore as d
from learn import timeline

FONT = "C\\:/Windows/Fonts/ariblk.ttf"


def load(p):
    p = d.DRAFTS / d.PROJECT / "draft_content.json" if str(p) == "project" else Path(p); return timeline(json.loads(p.read_text(encoding="utf-8")))


def written(z, W, H):
    """a text as CapCut has it: real font, every word in its own colour, a border only where there is one. None = the font is not on this PC"""
    from PIL import Image, ImageDraw, ImageFont
    import capdraft as c
    m = z.get("draw")
    if not m: return None
    j = json.loads(m["content"]); st = j.get("styles") or [{}]; size = (st[0].get("size") or m.get("font_size") or 18) * z["scale"] * c.EM * W / 1080
    try: f = ImageFont.truetype(c.expand(st[0]["font"]["path"]), max(6, round(size)))
    except (OSError, KeyError): return None
    raw = j["text"].encode("utf-16-le"); clean = lambda s: re.sub(r"[^\u0000-\u052f\u2010-\u2122]", "", s); runs = []
    for q in st:
        a, b = q.get("range", [0, len(raw) // 2]); col = (((q.get("fill") or {}).get("content") or {}).get("solid") or {}).get("color") or [1, 1, 1]; runs.append((clean(raw[a * 2:b * 2].decode("utf-16-le", "ignore")), tuple(round(v * 255) for v in col[:3])))
    text = "".join(t for t, _ in runs)
    if not text.strip(): return None
    edge = (st[0].get("strokes") or [None])[0]; w = max(1, round(edge["width"] * size)) if edge else 0; ink = tuple(round(v * 255) for v in edge["content"]["solid"]["color"][:3]) if edge else None
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(im); x, y = W / 2 * (1 + z["x"]) - f.getlength(text) / 2, H / 2 * (1 - z["y"]); at = 0
    if st[0].get("shadows") or m.get("has_shadow"): g.text((x + size * .05, y + size * .06), text, font=f, fill=(0, 0, 0, 150), anchor="lm")
    for t, col in runs: g.text((x + f.getlength(text[:at]), y), t, font=f, fill=col, anchor="lm", stroke_width=w, stroke_fill=ink); at += len(t)
    return im


def end_of(items): return max((z["at"] + z["dur"] for z in items), default=0)


def missing(items):
    """a file that is not there must stop the tool: skipping it once made a zoom clip vanish from the preview unnoticed"""
    m = sorted({z["path"] for z in items if z["kind"] in ("videos", "audios") and not Path(z["path"]).is_file()})
    if m: sys.exit("FILES MISSING ON DISK (CapCut would show them as offline):\n  " + "\n  ".join(m))


def pieces(items, fps, most=1):
    """(from, to, items) in pieces of at most `most` slices, times moved to the piece's start. One ffmpeg with every slice of a
    70 s edit open needed 7.7 GB and nearly froze the PC."""
    T = end_of(items); snap = lambda t: round(t * fps) / fps; marks = sorted({snap(z["at"]) for z in items if z["kind"] == "videos" and not z["photo"]} | {0.0}); cuts = [0.0]
    for i, m in enumerate(marks):
        if m > cuts[-1] and (len([q for q in marks if cuts[-1] <= q < m]) >= most or m - cuts[-1] > 12): cuts.append(m)
    out = []
    for a, b in zip(cuts, cuts[1:] + [snap(T)]):
        part = []
        for z in items:
            s, e = max(a, z["at"]), min(b, z["at"] + z["dur"])
            if e - s > .001: part.append(dict(z, at=round(s - a, 4), dur=round(e - s, 4), src=round(z["src"] + (s - z["at"]) * z["speed"], 4)))
        if b > a: out.append((a, b, part))
    return out


def picture_graph(items, W, H, fps, first=0, texts=True, photos=True, tmp=None, T=None):
    """(ffmpeg inputs, filter lines, last label) that draw the timeline at W x H"""
    missing(items); T = T or end_of(items); ins, fl, info = [], [f"color=black:s={W}x{H}:r={fps}:d={T:.3f}[b0]"], {}; last, n, k = "b0", 0, first; src_of, uses = {}, {}
    key = lambda z: (z["path"], z["src"], z["dur"], z["speed"], z["at"])
    for z in items: uses[key(z)] = uses.get(key(z), 0) + (z["kind"] == "videos" and z["visible"] and z["alpha"] > 0 and not z["photo"])
    for z in sorted((z for z in items if z["kind"] == "videos" and z["visible"] and z["alpha"] > 0), key=lambda z: (z["order"], z["at"])):
        if z["photo"] and not photos: continue
        if z["path"] not in info: info[z["path"]] = d.probe(z["path"])
        w, h = info[z["path"]]["width"], info[z["path"]]["height"]
        if not w: continue
        f = min(W / w, H / h) * z["scale"]; cx, cy = W / 2 * (1 + z["x"]), H / 2 * (1 - z["y"]); x0, y0 = cx - w * f / 2, cy - h * f / 2
        vx0, vy0, vx1, vy1 = max(0, x0), max(0, y0), min(W, x0 + w * f), min(H, y0 + h * f)           # only the part inside the frame
        if vx1 - vx0 < 2 or vy1 - vy0 < 2: continue
        q = key(z)
        if q in src_of: tap = src_of[q].pop()
        else:                                          # webcam and gameplay come from the same clip: decode it once
            tap = f"{k}:v"
            if uses[q] > 1 and not z["photo"]: fl.append(f"[{k}:v]split={uses[q]}" + "".join(f"[s{k}_{i}]" for i in range(uses[q]))); src_of[q] = [f"s{k}_{i}" for i in range(uses[q])]; tap = src_of[q].pop()
            ins += (["-loop", "1", "-t", f"{z['dur']:.3f}"] if z["photo"] else ["-threads", "2", "-ss", f"{max(0, z['src']):.4f}", "-t", f"{z['dur'] * z['speed'] + .05:.3f}"]) + ["-i", z["path"]]; k += 1
        cw, ch = max(2, round((vx1 - vx0) / f)), max(2, round((vy1 - vy0) / f)); ow, oh = max(2, round(vx1 - vx0)), max(2, round(vy1 - vy0))
        a = f",format=rgba,colorchannelmixer=aa={z['alpha']}" if z["alpha"] < 1 or z["photo"] else ""
        fl.append(f"[{tap}]setpts=PTS/{z['speed']}+{z['at']:.4f}/TB,fps={fps}:start_time={z['at']:.4f},crop={cw}:{ch}:{round((vx0 - x0) / f)}:{round((vy0 - y0) / f)},scale={ow}:{oh}:flags=area,setsar=1{a}[v{n}]")
        fl.append(f"[{last}][v{n}]overlay={round(vx0)}:{round(vy0)}:eof_action=repeat:enable='between(t,{z['at'] - .001:.4f},{z['at'] + z['dur'] - .002:.4f})'[b{n + 1}]"); n += 1; last = f"b{n}"
    if texts:
        for i, z in enumerate(z for z in items if z["kind"] in ("texts", "text_templates")):
            s = re.sub(r"[^\u0000-\u052f\u2010-\u2122]", "", z["item"]).strip()
            if not s: continue
            im = written(z, W, H)
            if im:
                im.save(tmp / f"t{i}.png"); ins += ["-loop", "1", "-framerate", str(fps), "-t", f"{T:.3f}", "-i", str(tmp / f"t{i}.png")]; fl.append(f"[{last}][{k}:v]overlay=0:0:eof_action=repeat:enable='between(t,{z['at'] - .001:.3f},{z['at'] + z['dur'] - .002:.3f})'[x{i}]"); last = f"x{i}"; k += 1; continue
            (tmp / f"t{i}.txt").write_text(s, encoding="utf-8"); size = max(9, min(W * (.085 if z["kind"] == "text_templates" else .1 * z["scale"] / .7), W * 1.45 / max(6, len(s)))); col = "0x" + z["colors"].split("/")[0] if z["colors"] else "white"; tf = str(tmp / f"t{i}.txt").replace("\\", "/").replace(":", "\\:")
            fl.append(f"[{last}]drawtext=fontfile='{FONT}':textfile='{tf}':fontsize={size:.0f}:fontcolor={col}:borderw=2:x=w/2*(1+({z['x']}))-tw/2:y=h/2*(1-({z['y']}))-th/2:enable='between(t,{z['at']:.3f},{z['at'] + z['dur'] - .001:.3f})'[x{i}]"); last = f"x{i}"
    return ins, fl, last


def sound_graph(items, first):
    ins, fl, labs, k, has = [], [], [], first, {}
    for z in items:
        if z["volume"] <= 0 or z["photo"] or z["kind"] not in ("videos", "audios"): continue
        if z["path"] not in has: has[z["path"]] = d.probe(z["path"])["acodec"]
        if not has[z["path"]]: continue
        ins += ["-ss", f"{max(0, z['src']):.4f}", "-t", f"{z['dur'] * z['speed']:.4f}", "-vn", "-i", z["path"]]
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo{',atempo=' + str(min(100, max(.5, z['speed']))) if z['speed'] != 1 else ''},volume={z['volume']},adelay={z['at'] * 1000:.1f}:all=1[a{k}]"); labs.append(f"[a{k}]"); k += 1
    fl.append("".join(labs) + f"amix=inputs={len(labs)}:normalize=0:dropout_transition=0:duration=longest,alimiter=limit=0.97[aout]" if labs else "anullsrc=r=48000:cl=stereo[aout]"); return ins, fl


def stills(items, out):
    """one picture from the middle of every piece, at full size -> [(second, file)]"""
    out = Path(out); out.mkdir(parents=True, exist_ok=True); [f.unlink() for f in out.glob("piece_*.jpg")]; jobs = []
    for n, (a, b, part) in enumerate(pieces(items, 30), 1):
        t = (b - a) / 2; one = [dict(z, at=0.0, dur=.1, src=round(z["src"] + (t - z["at"]) * z["speed"], 4)) for z in part if z["at"] <= t < z["at"] + z["dur"] and z["kind"] != "audios"]; jobs.append((n, a + t, one))

    def draw(j):
        n, t, one = j; f = out / f"piece_{n:02d}_at_{t:05.2f}s.jpg"
        with tempfile.TemporaryDirectory(prefix="ddstill_") as tmp:
            vi, vf, last = picture_graph(one, 1080, 1920, 30, 0, True, True, Path(tmp), .1); (Path(tmp) / "g.txt").write_text(";\n".join(vf + [f"[{last}]format=yuvj420p[o]"]), encoding="utf-8")
            r = d.run([d.FF, "-v", "error", "-y", *vi, "-/filter_complex", Path(tmp) / "g.txt", "-map", "[o]", "-frames:v", "1", "-q:v", "2", f], 120, True)
        if r.returncode or not f.exists(): raise RuntimeError(f"picture at {t:.1f} s failed: {r.stderr[-300:]}")
        return t, f
    with ThreadPoolExecutor(3) as ex: return list(ex.map(draw, jobs))


def main():
    if "--stills" in sys.argv: L = stills(load(sys.argv[1]), sys.argv[sys.argv.index("--stills") + 1]); print(f"{len(L)} full-size pictures, one per piece: {L[0][1].parent if L else '-'}   open every one of them"); return
    full = "--full" in sys.argv; items = load(sys.argv[1]); ref, out = sys.argv[2], sys.argv[3]; own = ref == "none"; W, H, fps = (1080, 1920, 30) if own and full else (540, 960, 15) if own else (360, 640, 15); T = end_of(items); full = full and own
    with tempfile.TemporaryDirectory(prefix="ddprev_") as tmp:
        tmp = Path(tmp)

        def piece(z):
            i, (a, b, part) = z
            sub = tmp / f"p{i}"; sub.mkdir(); vi, vf, last = picture_graph(part, W, H, fps, 0, True, True, sub, b - a); (sub / "g.txt").write_text(";\n".join(vf + [f"[{last}]format=yuv420p[o]"]), encoding="utf-8")
            r = d.run([d.FF, "-v", "error", "-y", *vi, "-/filter_complex", sub / "g.txt", "-map", "[o]", "-frames:v", round((b - a) * fps), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12" if full else "20", tmp / f"p{i}.mkv"], 600, True)
            if r.returncode: raise RuntimeError(f"preview failed at {a:.1f}-{b:.1f} s: " + r.stderr[-900:])
            return f"file 'p{i}.mkv'"
        with ThreadPoolExecutor(3) as ex: names = list(ex.map(piece, enumerate(pieces(items, fps))))      # three small pieces at once: a third of the time, never the whole edit in one go
        (tmp / "all.txt").write_text("\n".join(names)); ai, af = sound_graph(items, 1 if own else 2)
        lab = lambda s: f"drawtext=fontfile='{FONT}':text='{s}':fontsize=16:fontcolor=yellow:box=1:boxcolor=black@.7:x=6:y=6"; tc = f"drawtext=fontfile='{FONT}':text='%{{pts\\:hms}}':fontsize=14:fontcolor=yellow:box=1:boxcolor=black@.7:x=w-tw-6:y=6"
        g = ";\n".join(af + [f"[0:v]setsar=1,{'' if full else tc + ','}format=yuv420p[o]"]) if own else ";\n".join(af + [f"[0:v]fps={fps}:start_time=0,scale={W}:{H},setsar=1,{lab('REFERENCE')}[r]", f"[1:v]setsar=1,{lab('NEW EDIT')},{tc}[m]", "[r][m]hstack=shortest=0,format=yuv420p[o]"]); gf = tmp / "g.txt"; gf.write_text(g, encoding="utf-8")
        r = d.run([d.FF, "-v", "error", "-y", *([] if own else ["-i", ref]), "-f", "concat", "-safe", "0", "-i", tmp / "all.txt", *ai, "-/filter_complex", gf, "-map", "[o]", "-map", "[aout]", "-t", f"{T:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17" if full else "27", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out], 900, True)
    if r.returncode: sys.exit("preview failed: " + r.stderr[-900:])
    print(f"preview {out}  {T:.1f} s, {Path(out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__": main()
