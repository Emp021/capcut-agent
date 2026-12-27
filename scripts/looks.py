"""looks.py <reference> <workdir> [--sheets | --flashes] : contact sheets (2 per second, with the time) and screen flashes.
Red and teal are reliable (measured on 3 jobs); white, green and black are marked "check": bright game moments look alike.
Flashes (need cuts.json): the reference's gameplay colour is compared with the RAW clip at the same moment, so cuts, explosions
and bright scenes in the game itself cannot look like an added flash. -> sheet_*.jpg, flashes.json
"""
import json, sys
from pathlib import Path
import numpy as np
import ddcore as d


def sheets(ref, W):
    for f in W.glob("sheet_*.jpg"): f.unlink()
    d.run([d.FF, "-v", "error", "-y", "-i", ref, "-vf", "fps=2:start_time=0,scale=240:-1,drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':text='%{pts\\:hms}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black,tile=8x3", "-fps_mode", "passthrough", W / "sheet_%02d.jpg"], 300)
    print(f"{d.probe(ref)['duration']:.1f} s, {len(list(W.glob('sheet_*.jpg')))} contact sheets")


def flashes(ref, W):
    J = json.loads((W / "cuts.json").read_text(encoding="utf-8")); fps = 30

    def tiny(name, w, h, box):                            # mean colour of `box` (fractions) per frame, from the copy findcuts.py saved
        f = W / (name + ".proxy.rgb")
        if not f.exists(): sys.exit(f"{f.name} is missing: run findcuts.py first")
        m = np.memmap(f, np.uint8, "r"); m = m[:len(m) // (w * h * 3) * w * h * 3].reshape(-1, h, w, 3); x0, y0, x1, y1 = box; return np.asarray(m[:, int(y0 * h + .5):max(int(y0 * h + .5) + 1, int(y1 * h + .5)), int(x0 * w + .5):max(int(x0 * w + .5) + 1, int(x1 * w + .5))]).astype(np.float32).mean((1, 2))
    Q = tiny("ref", 36, 64, (.08, .62, .92, .93)); raws = []
    for r in J["raws"]: p = d.probe(r); x0, y0, x1, y1 = J["raw_box"]; raws.append(tiny(Path(r).stem, 64, 36, (x0 / p["width"], y0 / p["height"], x1 / p["width"], y1 / p["height"])))
    D = np.zeros((len(Q), 3), np.float32)
    for c in J["cuts"]:
        a, b = int(round(c["start"] * fps)), min(int(round(c["end"] * fps)), len(Q)); o = int(round(a + c["offset"] * fps)); m = raws[c["raw"]][max(0, o):max(0, o) + b - a]; k = min(b - a, len(m))
        if k > 1: D[a:a + k] = Q[a:a + k] - m[:k]
    calm = np.abs(D - np.median(D, 0)).max(1) < 25
    for c in J["cuts"]:                                   # the editor's colour grade: usual difference of this cut (or of the whole video for short cuts)
        a, b = int(round(c["start"] * fps)), min(int(round(c["end"] * fps)), len(Q)); q = calm[a:b]; D[a:b] -= np.median(D[a:b][q], 0) if q.sum() > 20 and q.mean() > .5 else np.median(D[calm], 0) if calm.any() else 0
    found, i = [], 0; COL = dict(red=(255, 0, 0), green=(0, 255, 0), teal=(0, 210, 210), white=(255, 255, 255), black=(0, 0, 0))
    while i < len(D):
        w = D[i:i + 4].mean(0); x = Q[i:i + 4].mean(0) - w; kind = None      # overlay of colour C at strength a: change = a * (C - picture)
        if np.abs(w).max() > 15:
            fit = {k: (float(w @ (np.array(c) - x) / (np.linalg.norm(w) * np.linalg.norm(np.array(c) - x) + 1e-6)), float(w @ (np.array(c) - x) / ((np.array(c) - x) @ (np.array(c) - x) + 1e-6))) for k, c in COL.items()}
            k = max(fit, key=lambda q: fit[q][0]); kind = k if fit[k][0] > dict(red=.78, teal=.84, green=.95, white=.6, black=.97)[k] and np.abs(w).max() > (25 if k == 'black' else 15) else None
        if not kind: i += 1; continue
        u = w / np.linalg.norm(w); top = float((D[i:i + 8] @ u).max()); j = i
        while j < len(D) and D[j] @ u > .3 * top: j += 1
        s = i
        while s < j and D[s] @ u < .3 * top: s += 1
        if j - s >= 3: found.append(dict(at=round(s / fps, 3), dur=round((j - s) / fps, 2), kind=kind if j - s < 45 else kind + " (long: a tint or a wrong cut, look)", strength=round(top), verdict="sure" if kind in ("red", "teal") else "check"))
        i = max(j, i + 3)
    (W / "flashes.json").write_text(json.dumps(found, indent=1)); print("FLASHES", *([f"  {z['at']:6.2f}  {z['kind']:6s} {z['dur']:.2f} s  strength {z['strength']:3d}  {z['verdict']}" for z in found] or ["  none"]), sep="\n")


if __name__ == "__main__":
    ref, W = sys.argv[1], Path(sys.argv[2])      # with an own cut "ref" is the raw part; W.mkdir(parents=True, exist_ok=True)
    if "--flashes" not in sys.argv: sheets(ref, W)
    if "--sheets" not in sys.argv: flashes(ref, W)
