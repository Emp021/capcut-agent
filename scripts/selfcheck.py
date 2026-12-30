"""selfcheck.py <draft json | "project"> [--work <job>/work] : strict check of an OWN cut (there is no reference to compare with).
Looks for what goes wrong when we choose the cuts ourselves: holes, words cut in half, picture and sound from different seconds, two voices at
once, a silent stretch without music, captions that do not sit on the voice, flashes without a sound, labels back to back, text over text, and
the pace of the approved Shorts. Exit code 1 = something needs a look. It cannot judge whether the story is understood: look at the preview.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
import ddcore as d
from preview import load, end_of, missing

SR = 8000


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("draft"); ap.add_argument("--work"); a = ap.parse_args(); items = load(a.draft); missing(items); T = end_of(items); bad, notes = [], []; CO = Path(a.work) / "cutouts.json" if a.work else None; CO = json.loads(CO.read_text(encoding="utf-8")) if CO and CO.exists() else {}
    def real(z, t): p, o = CO[z["path"]][:2] if z["path"] in CO else (z["path"], 0); return str(p).replace("\\", "/"), z["src"] + o + t - z["at"]      # a cut-out of the raw counts as the raw itself
    drawn = lambda z: any((z["track"] or "").startswith(q) for q in ("Ad", "Overlay", "Counter", "Meter", "Headline Box"))
    base = [z for z in items if z["kind"] == "videos" and not z["photo"] and z["visible"]]; voice = sorted((z for z in base if z["volume"] > 0), key=lambda z: z["at"]); snd = {p: d.audio(p, SR, 100) for p in {z["path"] for z in voice}}; lens = {p: d.probe(p)["duration"] for p in {z["path"] for z in base}}
    marks = sorted({round(z["at"], 3) for z in base} | {round(z["at"] + z["dur"], 3) for z in base} | {0.0, round(T, 3)})
    for s, e in zip(marks, marks[1:]):
        if e - s < .02: continue
        here = [z for z in base if z["at"] <= s + .002 and z["at"] + z["dur"] >= e - .002]
        if len(here) < 2: bad.append(f"{s:.2f}-{e:.2f}: {'no picture (hole)' if not here else 'only one of webcam / gameplay'}")
        R = [real(z, s) for z in here if z["speed"] == 1]
        if len({p for p, _ in R}) > 1 or R and max(t for _, t in R) - min(t for _, t in R) > .02: bad.append(f"{s:.2f}: webcam and gameplay show different seconds")
        if sum(z["volume"] > 0 for z in here) > 1: bad.append(f"{s:.2f}: two clips play the stream's sound at once")
        if here and not any(z["volume"] > 0 for z in here): notes.append(f"{s:.2f}-{e:.2f} is muted: keep only if that is wanted")
    [bad.append(f"{z['at']:.2f}: runs past the end of {Path(z['path']).name}") for z in base if z["src"] + z["dur"] * z["speed"] > lens[z["path"]] + .02]
    first = {p: d.picture_from(p) for p in lens}; [bad.append(f"{z['at']:.2f}: BLACK, {Path(z['path']).name} has no picture before {first[z['path']]:.1f} s") for z in voice if z["src"] < first[z["path"]] - .04]
    lv = lambda x: d.db(x) if len(x) else -90
    for n, z in enumerate(voice):                                     # is somebody speaking right at the edge? then a word was cut in half
        x = snd[z["path"]]; at = lambda t: int(max(0, t) * SR); a0, b0 = z["src"], z["src"] + z["dur"]; body = np.array([lv(x[at(t):at(t + .05)]) for t in np.arange(a0, b0 - .05, .05)]); ref = np.quantile(body, .8) if len(body) else -30; p, q = voice[n - 1] if n else None, voice[n + 1] if n + 1 < len(voice) else None
        joined = lambda u, w: u and w and u["path"] == w["path"] and abs(u["src"] + u["dur"] - w["src"]) < .04
        for t, side, free in ((a0, "starts", joined(p, z)), (b0, "ends", joined(z, q))):
            if free: continue
            i, o = lv(x[at(t):at(t + .04)] if side == "starts" else x[at(t - .04):at(t)]), lv(x[at(t - .04):at(t)] if side == "starts" else x[at(t):at(t + .04)])
            if min(i, o) > ref - 5: bad.append(f"{z['at'] if side == 'starts' else z['at'] + z['dur']:.2f}: the piece {side} inside loud sound (a word cut in half, or loud game noise): listen")
    M = sorted((z for z in items if z["kind"] == "audios" and z["volume"] > 0 and z["dur"] > 5), key=lambda z: z["at"]); t = 0.0
    for a1, b1 in [(z["at"], z["at"] + z["dur"]) for z in M] + [(T, T)]:
        if a1 - t > .4: bad.append(f"{t:.2f}-{a1:.2f}: no music")
        t = max(t, b1)
    caps = sorted((z for z in items if z["kind"] == "text_templates"), key=lambda z: z["at"]); labels = sorted((z for z in items if z["kind"] == "texts" and z["dur"] < .6 * T and not drawn(z)), key=lambda z: z["at"]); fx = [z for z in items if z["kind"] == "audios" and z["volume"] > 0 and z["dur"] <= 5]; fl = [z for z in items if z["photo"] and z["visible"] and not drawn(z)]
    H = json.loads((Path(a.work) / "words.json").read_text(encoding="utf-8")) if a.work and (Path(a.work) / "words.json").exists() else []; off = [f"{c['at']:.2f} \"{c['item'][:20]}\"" for c in caps if H and min(abs(c["at"] - w["s"]) for w in H) > .3]
    if off: bad.append("captions that start away from every heard word: " + ", ".join(off[:6]))
    for u, w in zip(caps, caps[1:]):
        if u["at"] + u["dur"] > w["at"] + .02: bad.append(f"{w['at']:.2f}: two captions at once")
    for w in H:
        if not any(c["at"] - .25 <= w["s"] <= c["at"] + c["dur"] + .1 for c in caps): notes.append(f"{w['s']:.2f} \"{w['w']}\" is heard but has no caption")
    for f in fl:
        if not any(abs(s["at"] - f["at"]) < .07 for s in fx): bad.append(f"{f['at']:.2f}: flash without a sound on the same frame")
    for u, w in zip(labels, labels[1:]):
        if w["at"] - (u["at"] + u["dur"]) < .3: bad.append(f"{w['at']:.2f}: label right after or over another one")
    for l in labels:
        if any("typing" in s["item"].lower() for s in fx) and l["item"].startswith("*") and not any(abs(s["at"] - l["at"]) < .07 for s in fx): bad.append(f"{l['at']:.2f}: label {l['item'][:24]} without a sound")
    if not any(z["kind"] == "texts" and z["dur"] > .6 * T for z in items): bad.append("no headline")
    if T > 40: notes.append(f"{T:.0f} s long; the approved ones ran 20-40 s")
    if caps and caps[0]["at"] > .8: notes.append(f"first caption at {caps[0]['at']:.1f} s: does something happen before it?")
    if caps and T - caps[-1]["at"] - caps[-1]["dur"] > 1.2: notes.append(f"{T - caps[-1]['at'] - caps[-1]['dur']:.1f} s after the last caption")
    big = [(u["at"] + u["dur"], w["at"] - u["at"] - u["dur"]) for u, w in zip(caps, caps[1:]) if w["at"] - u["at"] - u["dur"] > 1.0]; [notes.append(f"{g:.1f} s without words at {t:.1f}: is there something to see?") for t, g in big]
    print(f"{T:.2f} s, {len(voice)} pieces, {len(caps)} captions, {len(labels)} labels, {len(fl)} flashes, {len(fx)} sounds, {len(M)} songs"); print("\nNOTES", *(notes or ["none"]), sep="\n  "); print(f"\nNEEDS A LOOK ({len(bad)})" if bad else "\nNO FAULT FOUND", *bad, sep="\n  "); sys.exit(bool(bad))


if __name__ == "__main__": main()
