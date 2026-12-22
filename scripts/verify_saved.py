"""verify_saved.py <draft json | "project"> <reference> [--work <job>/work] : strict check of the timeline that is really on disk.
Every base clip must match the reference in PICTURE **and** SOUND (the old check passed when only one did), at the right moment
(+-1.5 frames), and every effect and song must sit where the reference has it. Exit code 1 = something needs a look.
Allowed differences are named, not hidden: "muted" (volume 0 on purpose), "own choice" (a sound the reference does not have).
"""
import argparse, json, sys, tempfile
from pathlib import Path
import numpy as np
import ddcore as d
from preview import load, picture_graph, pieces, end_of

SR, FPS, W, H = 8000, 30, 136, 240


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("draft"); ap.add_argument("ref"); ap.add_argument("--work"); a = ap.parse_args(); items = load(a.draft); T = end_of(items); bad = []; notes = []
    base = [z for z in items if z["kind"] == "videos" and not z["photo"] and z["visible"]]; J = json.loads((Path(a.work) / "cuts.json").read_text(encoding="utf-8")) if a.work and (Path(a.work) / "cuts.json").exists() else {}
    lagP = J.get("picture_lag", 0) or 0
    with tempfile.TemporaryDirectory(prefix="ddver_") as tmp:                      # draw the timeline without texts and flashes, exactly as placed
        M = []
        for i, (x, y, part) in enumerate(pieces(items, FPS)):
            ins, fl, last = picture_graph(part, W, H, FPS, 0, False, False, None, y - x); g = Path(tmp) / f"g{i}.txt"; g.write_text(";\n".join(fl + [f"[{last}]format=gray[o]"]), encoding="utf-8"); n = round((y - x) * FPS)
            r = d.run([d.FF, "-v", "error", *ins, "-/filter_complex", g, "-map", "[o]", "-frames:v", n, "-f", "rawvideo", "-"], 600)
            if r.returncode or len(r.stdout) != n * W * H: sys.exit(f"could not draw {x:.1f}-{y:.1f} s: " + r.stderr.decode("utf-8", "replace")[-600:])
            M.append(np.frombuffer(r.stdout, np.uint8).reshape(n, H, W))
    M = np.concatenate(M); R = d.proxy(a.ref, W, H, FPS)
    from findcuts import resize, register
    boxes = [(int(W * .08), int(H * .64), int(W * .92), int(H * .93)), (int(W * .12), int(H * .04), int(W * .82), int(H * .27))]; RQ = [resize(R, b) for b in boxes]

    def place(k):                                                                   # where the reference's window sits in my picture: its layout may differ from the user's
        out = []
        for b in boxes:
            got = [register(R[min(j, len(R) - 1)], M[min(j, len(M) - 1)], b, .7, 1.45) for j in {int(k[len(k) // 4]), int(k[len(k) // 2]), int(k[-1 - len(k) // 8])}]; g = max(got); out.append((g[2], g[3], g[2] + (b[2] - b[0]) / g[1], g[3] + (b[3] - b[1]) / g[1], g[1]) if g[0] > .5 else None)
        return out
    A = d.audio(a.ref, SR); snd = {}; w1, w2 = (Path(a.work) / n if a.work else None for n in ("added.wav", "left.wav"))
    if w1 and w1.exists() and w2.exists(): x1, x2 = d.audio(w1, SR), d.audio(w2, SR); n = min(len(A), len(x1), len(x2)); A = A[:n] - x1[:n] + x2[:n]      # take the songs out, so loud music cannot hide a wrong cut
    A[1:] = A[1:] - .97 * A[:-1]; zooms = []                                       # lift the consonants: bass from a boom does not count as a voice match
    marks = sorted({round(z["at"], 3) for z in base} | {round(z["at"] + z["dur"], 3) for z in base})
    print("  start   end    picture (game/face, late by)    sound (match, late by)")
    for s, e in zip(marks, marks[1:]):
        if e - s < .02: continue
        here = [z for z in base if z["at"] <= s + .002 and z["at"] + z["dur"] >= e - .002]
        if not here: bad.append(f"{s:.2f}-{e:.2f}: no picture on the timeline (gap)"); print(f"{s:7.2f} {e:6.2f}  GAP"); continue
        k = np.arange(int(np.ceil((s + .034) * FPS)), max(int(np.ceil((s + .034) * FPS)) + 1, int((e - .034) * FPS))); k = k[k < len(M)]; score = []
        for my_box, rf in zip(place(k), RQ):
            best = (-1, 0)
            if my_box is None: score.append((0.0, 0)); continue
            my = resize(M[k[0]:k[-1] + 1], my_box[:4])
            for l in sorted(range(-9, 10), key=abs):
                j = k + l; ok = (j >= 0) & (j < len(R))
                if ok.any():
                    v = float(np.median((my[ok] * rf[j[ok]]).sum(1)))
                    if v > best[0] + .012: best = (v, l / FPS)
            score.append(best)
        pg, pf = score; late = (pg if pg[0] >= pf[0] else pf)[1] - lagP; pic = pg[0] >= .6 or (pg[0] >= .4 and pf[0] >= .75); moved = abs(late) > .055 and max(pg[0], pf[0]) > .8 and e - s > .4
        loud = [z for z in here if z["volume"] > 0]; msg = []
        if loud:
            z = loud[0]; z["path"] in snd or snd.__setitem__(z["path"], np.append(0, np.diff(d.audio(z["path"], SR)) + .03 * d.audio(z["path"], SR)[:-1]).astype(np.float32)); x = snd[z["path"]]; o = z["src"] + (s - z["at"]) * z["speed"]; y = x[int(o * SR):int((o + e - s) * SR)]; p0 = int((s - .25) * SR)
            sr, sl = None, 0; got = []; covered = False; n = int(min(.8, e - s) * SR)
            if z["speed"] == 1:                                                    # short windows: a tiny clock drift would ruin one long comparison
                for i0 in range(0, max(1, len(y) - n + 1), max(1, n // 2)):
                    v = y[i0:i0 + n]; q0 = max(0, p0 + i0); w = A[q0:max(0, int((s + .25) * SR) + i0 + n)]
                    if len(v) < 400 or d.db(v) < -58 or len(w) <= len(v): continue
                    if d.db(v) < d.db(w) - 16: covered = True; continue             # a boom or loud music sits on top: nothing to compare
                    c = d.xcorr(w, v); i = int(c.argmax()); got.append((float(c[i]), (q0 + i) / SR - s - i0 / SR))
            if got: got.sort(); top = got[len(got) // 2:]; sr = float(np.median([g[0] for g in top])); sl = float(np.median([g[1] for g in top]))
            if sr is None:
                sound = "speed changed" if z["speed"] != 1 else "covered" if covered else "silent here"
                if covered: notes.append(f"{s:.2f}-{e:.2f}: the stream's sound is covered by a loud effect, only the picture could be checked")
            else:
                sound = f"{sr:.2f} {sl * 1000:+4.0f} ms"; need = .3 if e - s > .7 else .22
                if sr < need: msg.append(f"sound does not match (r {sr:.2f})")
                elif abs(sl) > .05: msg.append(f"sound is {sl * 1000:+.0f} ms off")
            if len(loud) > 1: msg.append("two clips play sound at once")
        else: sound = "muted"; notes.append(f"{s:.2f}-{e:.2f} is muted: keep only if that is wanted")
        if not pic: msg.append(f"picture does not match (game {pg[0]:.2f}, face {pf[0]:.2f})")
        if moved: msg.append(f"picture is {late * 1000:+.0f} ms off")
        if any(z["speed"] != 1 for z in here): notes.append(f"{s:.2f}-{e:.2f} has a changed speed")
        print(f"{s:7.2f} {e:6.2f}   {pg[0]:.2f} / {pf[0]:.2f}  {late * 1000:+5.0f} ms          {sound:18s} {'<< ' + '; '.join(msg) if msg else 'ok'}"); bad += [f"{s:.2f}-{e:.2f}: {m}" for m in msg]
    dur = d.probe(a.ref)["duration"]
    if abs(T - dur) > .15: notes.append(f"length {T:.2f} s, reference {dur:.2f} s")
    aw = Path(a.work) / "added.wav" if a.work else None
    if aw and aw.exists():
        X = d.audio(aw, SR); left = Path(a.work) / "left.wav"; L = d.audio(left, SR) if left.exists() else X; lib = {}
        print("added sounds")
        for z in sorted((z for z in items if z["kind"] == "audios" and z["volume"] > 0), key=lambda z: z["at"]):
            s = lib.setdefault(z["path"], d.audio(z["path"], SR)); song = z["dur"] > 5; Y = X if song else L; got = []
            for t in (np.arange(0, z["dur"] - 2.9, 2.0) if song else [0.0]):
                n = 3.0 if song else min(.8, z["dur"]); y = s[int((z["src"] + t) * SR):int((z["src"] + t + n) * SR)]; p0 = max(0, int((z["at"] + t - .3) * SR)); w = Y[p0:int((z["at"] + t + n + .3) * SR)]
                if len(w) > len(y) > 400: c = np.abs(d.xcorr(w, y, 2e-2)); i = int(c.argmax()); got.append((float(c[i]), (p0 + i) / SR - z["at"] - t))
            if not got: v = "at the very end, not measurable"
            else:
                g = max(got); need = .3 if song else .45; v = f"match {g[0]:.2f}, {g[1] * 1000:+.0f} ms" if g[0] >= need else "own choice (the reference does not have this sound here)"
                if g[0] >= need and abs(g[1]) > .05: bad.append(f"{z['at']:.2f} {z['item'][:30]}: {g[1] * 1000:+.0f} ms off"); v += "  <<"
                if song and g[0] < need: bad.append(f"{z['at']:.2f} {z['item'][:30]}: this song is not in the reference here (stand-in?)"); v += "  <<"
            print(f"{z['at']:7.2f} {z['dur']:6.2f}  {z['item'][:44]:44s} {v}")
        f = Path(a.work) / "sounds.json"
        for e in (json.loads(f.read_text(encoding="utf-8"))["effects"] if f.exists() else []):
            if e["verdict"] == "sure" and not any(z["kind"] == "audios" and abs(z["at"] - e["at"]) < .15 for z in items): bad.append(f"{e['at']:.2f}: the reference has {e['file'][:34]}, the timeline does not")
    print("\nNOTES", *(notes or ["none"]), sep="\n  "); print(f"\nNEEDS A LOOK ({len(bad)})" if bad else "\nALL MATCH", *bad, sep="\n  "); sys.exit(bool(bad))


if __name__ == "__main__": main()
