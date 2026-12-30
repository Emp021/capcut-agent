"""publish.py "<job>" [--file <export.mp4>] [--title "..."] : gets a finished Short ready for upload -> work/upload.md. It uploads NOTHING.
Finds the user's own export (settings.json "exports"), proves that it is this very Short (length, and the sound compared with the edit), and looks
for what spoils an upload: wrong size, missing or broken sound, black start, too little data for the picture, open slur places, typing mistakes
in the title. Title, description and pinned comment are suggestions for the user to approve; the steps are in references/upload.md.
"""
import argparse, json, re, sys, time
from pathlib import Path
import numpy as np
import ddcore as d

NEED = 16.0                                               # Mbit/s for 1440x2560 at 60 fps, H.264 (YouTube asks for about 24; CapCut's "recommended" gave 5)
COMMON = [(r"\bdidn'?t expected\b", "didn't expect"), (r"\b(?:didn|doesn|don|can|won|couldn|wouldn)'?t (?!need\b|feed\b|speed\b|bleed\b|breed\b|succeed\b|proceed\b|exceed\b|embed\b|shed\b|seed\b)(\w+)ed\b", "basic verb after didn't / doesn't / can't"), (r"\bmust of\b", "must have"), (r"\byour (?:the|a|so)\b", "you're"), (r"\bits (?:a|the|so)\b", "it's"), (r"  +", "double space")]


def typos(t):
    """mistakes in a title or an on-screen text that a list can find; read it once yourself as well"""
    return [f"\"{m.group(0)}\" -> {fix}?" for rx, fix in COMMON for m in [re.search(rx, t.strip(), re.I)] if m]


EXPORT = "export settings: 2K (1440x2560), 60 fps, H.264, bitrate Higher, or Customized 24000 kbit/s. Never \"Recommended\": it gave 5 to 12 Mbit/s"


def edit_sound(W, sr=4000):
    """the sound of my edit: from the preview, else from the draft's voice"""
    for n in ("preview.mp4", "voice.wav"):
        if (W / n).exists(): x = d.audio(W / n, sr); own = n == "voice.wav" or json.loads((W / "cuts.json").read_text(encoding="utf-8")).get("own"); return x
    return None


def same(a, b, sr=4000):
    """how surely file a holds the edit b: (share of 3 s windows that match, shift in s)"""
    got = []
    for t in np.arange(1, min(len(a), len(b)) / sr - 4, 3):
        q = b[int(t * sr):int((t + 3) * sr)]; p = max(0, int((t - .6) * sr)); w = a[p:int((t + 3.6) * sr)]
        if d.db(q) > -50 and len(w) > len(q): c = d.xcorr(w, q); i = int(c.argmax()); got.append((float(c[i]), (p + i) / sr - t))
    good = [s for r, s in got if r > .5]; return (len(good) / max(1, len(got)), float(np.median(good)) if good else 0.0)


def look(f, W, T):
    bad, note = [], []; P = d.probe(f); size = f.stat().st_size * 8 / max(.1, P["duration"]) / 1e6
    if P["width"] * 16 != P["height"] * 9: bad.append(f"picture is {P['width']}x{P['height']}, not 9:16")
    if P["width"] < 1080: bad.append(f"only {P['width']} pixels wide")
    if not P["acodec"]: bad.append("no sound")
    if abs(P["duration"] - T) > .4: bad.append(f"{P['duration']:.1f} s long, the timeline has {T:.1f} s")
    if P["duration"] > 180: bad.append("longer than 3 minutes: not a Short")
    want = NEED * (P["width"] * P["height"] * min(60, P["fps"])) / (1440 * 2560 * 60) * (.6 if P["vcodec"] in ("hevc", "av1", "vp9") else 1)
    if size < .8 * want: note.append(f"only {size:.1f} Mbit/s for {P['width']}x{P['height']} at {P['fps']:.0f} fps: very low for this size, so fine detail from the HD enhance is probably lost. In CapCut's export window set the bitrate to Higher, or Customized {round(want * 1.5, -1):.0f}000 kbit/s")
    dark = [float(d.frame(f, t, pix="gray", size=(36, 64)).mean()) for t in (0, .1)]
    if max(dark) < 12: bad.append("starts with a black picture")
    x = d.audio(f, 4000); y = edit_sound(W); lev = d.db(x) if len(x) else -99
    if len(x) and lev < -32: note.append(f"very quiet ({lev:.0f} dB)")
    if y is not None and len(x): s, o = same(x, y); (note if s >= .6 else bad).append(f"the sound is this edit ({s * 100:.0f} % of it matches, {o * 1000:+.0f} ms)" if s >= .6 else f"the sound does not match this edit ({s * 100:.0f} %): another video?")
    return bad, note, P, size


def catch_up():
    """edits saved into CapCut whose export was never checked: check them now (reads only). Called by job.py before the next edit"""
    import subprocess
    for m in sorted(d.JOBS.glob("*/work/saved.txt")):
        if (m.parent / "upload.md").exists(): continue
        r = subprocess.run([d.PY, "-X", "utf8", __file__, m.parents[1].name], capture_output=True, text=True, encoding="utf-8", timeout=180); out = (r.stdout + r.stderr).strip()
        print(f"-- last export, \"{m.parents[1].name}\": " + ("not exported yet" if "no export of" in out else out.split("## To approve")[0].strip()))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("job"); ap.add_argument("--file"); ap.add_argument("--title"); a = ap.parse_args(); J = Path(a.job) if Path(a.job).is_absolute() else d.JOBS / a.job; W = J / "work"; c = json.loads((W / "draft.json").read_text(encoding="utf-8")); T = c["duration"] / 1e6; built = (W / "draft.json").stat().st_mtime
    from learn import timeline
    L = timeline(c); head = next((z["item"] for z in L if z["kind"] == "texts" and z["dur"] > .6 * T), J.name)
    if a.file: files = [Path(a.file)]
    else:
        root = Path(d.CFG.get("exports") or Path.home() / "Desktop"); files = [f for f in [*root.glob("*.mp4"), *root.glob("*/*.mp4")] if f.stat().st_mtime > built - 60 and abs(d.probe(f)["duration"] - T) < .6]; files.sort(key=lambda f: -f.stat().st_mtime)
        if not files: sys.exit(f"no export of {T:.1f} s newer than the build in {root}: export it in CapCut first (or --file)")
    f = files[0]; bad, note, P, size = look(f, W, T); risk = json.loads((W / "risk.json").read_text(encoding="utf-8")) if (W / "risk.json").exists() else None
    if risk is None: bad.append("the slur check never ran")
    else: bad += [f"open place at {x['at']:.1f} s ({x['level']})" for x in risk if x["level"] in ("stop", "listen") and not x.get("ok")]
    t = a.title or re.sub(r"\s+", " ", head).strip(); tags = d.CFG.get("hashtags") or "#shorts"; t = t if "#" in t else t + " " + tags.split()[0]; typo = ["title: " + x for x in typos(t)]; paid = d.CFG.get("paid")
    if paid and not any(z["kind"] == "texts" and paid.lower() in z["item"].lower() and z["at"] < .5 for z in L): bad.append(f"paid clip: {paid} is not on screen from the first second")
    if len(t) > 100: typo.append(f"title has {len(t)} characters, 100 are allowed")
    songs = sorted({z["item"] for z in L if z["kind"] == "audios" and z["dur"] > 5}); s = json.loads((J / "job.json").read_text(encoding="utf-8")) if (J / "job.json").exists() else {}; link = s.get("stream", "").split("&")[0]
    out = [f"# Upload: {J.name}", f"file: {f}", f"{P['width']}x{P['height']}, {P['fps']:.0f} fps, {P['duration']:.1f} s, {size:.1f} Mbit/s, {f.stat().st_size / 1e6:.0f} MB", "", "## FIX FIRST" if bad or typo else "## nothing to fix", *["- " + x for x in bad + typo], "", "## Good to know", *["- " + x for x in note], *(["- music: " + ", ".join(songs) + " (can draw a copyright claim)"] if songs else []), "",
           "## To approve", f"title: {t}", "description:", "  " + (paid + " " if paid else "") + (d.CFG.get("credit") or "Clip from the stream") + (f": {link}" if link else ""), "  " + tags, *(["  music credit: " + ", ".join(songs) + " (write the author and the licence)"] if paid and songs else []), "not made for kids; public; time: ask", *(["PAID: switch on YouTube \"paid promotion\", TikTok \"branded content\", Instagram \"paid partnership\"; send the link in within 30 minutes"] if paid else []), "pinned comment (suggestion): write one question about the moment", "", "steps: references/upload.md. After the upload: results.py --add \"" + J.name + "\" <link>"]
    (W / "upload.md").write_text("\n".join(out), encoding="utf-8"); print("\n".join(out)); sys.exit(bool(bad))


if __name__ == "__main__": main()
