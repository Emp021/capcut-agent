"""risk.py : words that sink a Short, looked for BEFORE the edit starts (the one edit that kept a slur was hardly shown to anybody).
  risk.py <job folder> [--no-screen | --full]   scans work/words.json, words_ref.json (speech) and reads the raw picture with Windows OCR (on-screen chat)
  --full                   reads EVERY second of the picture (the quick look reads key pictures and missed 10 of 37 words that stood for 2 s);
                           kit.finish(save=True) does it by itself and does not save while something is open
  risk.py <job> --ok 9.8   the user has heard this place and says it is fine (only on their word)
  scan(text) -> [(level, word)]        used by moments.py on captions and chat
Levels: "stop" = slur, cut that second out or take another clip; "listen" = somebody speaks and nobody wrote a word down: YouTube leaves slurs
out WITHOUT a mark (none in 350,000 caption words), so such a hole must be heard by a human -> work/LISTEN.html; "look" = strong swearing, sex,
self-harm: decide; "masked" = YouTube hid a word ([ __ ]): listen to it.
Every hole and masked word is also heard again by our recognition with a list of slurs to listen for. That is a hint, not a proof, in both directions.
"Nothing found" is not "clean".
"""
import argparse, json, re, subprocess, sys, tempfile, time, unicodedata
from pathlib import Path
import ddcore as d

# matched against the word as people READ it: accents, look-alike letters, digits for letters, dots and spaces between letters are undone first
STOP = r"n+i+[gqb]{2,}(?:h?(?:a+|e+r+|u+h+|a+s|a+z|e+r+s+|a+h+))\w{0,3}|n+i+gh+a+s?|n+i+g+s?(?=$)(?<=gg|gs)|f+a+g+s?|f+a+g+o+t+s?|k+i+k+e+s?|ch+i+n+k+s?|sp+i+c+s?|tr+a+n+(?:y+|i+e+s+)|r+e+t+a+r+d+(?:ed|s)?|c+o{2,}n+s?|wetbacks?|gooks?|beaners?|pakis?"
INSIDE = r"n+i+g{2,}(?:a|er)|f+a+g{2,}o+t"                                        # also in the middle of a name (xX_..._Xx)
FINE = r"s+n+i+g+er\w*|niggl\w*|fagan"
LOOK = r"f+u+c+k+\w*|motherf\w+|sh[i1]t+\w*|b[i1]tch\w*|cunts?|d[i1]ckhead|pussy|wh[o0]res?|sluts?|rap(?:e|ed|ist|ing)|p[o0]rn\w*|kys|kill (?:your|ur|him|her|them) ?sel(?:f|ves)|unalive|suicide|hitler|nazis?|terrorists?|pedo\w*|cocaine|diddy|n[- ]?word|negro\w*"
STOP_RX, IN_RX, FINE_RX = re.compile(rf"(?:{STOP})$"), re.compile(INSIDE), re.compile(FINE); LOOK_RX = re.compile(rf"(?<!\w)(?:{LOOK})(?!\w)", re.I); MASK_RX = re.compile(r"\[\s*__\s*\]")
SAME = str.maketrans({"4": "a", "@": "a", "3": "e", "€": "e", "1": "i", "!": "i", "|": "i", "0": "o", "5": "s", "$": "s", "7": "t", "9": "g", "6": "g", "8": "b",
                      "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "к": "k", "п": "n", "т": "t", "н": "n", "ɡ": "g", "ı": "i"})


def plain(w):
    w = "".join(c for c in unicodedata.normalize("NFKD", w.lower()) if not unicodedata.combining(c)); return w.translate(SAME)


def scan(text):
    """[(level, word as written)]"""
    text = text.replace("\xa0", " "); out = [("masked", m.group(0)) for m in MASK_RX.finditer(text)]; text = MASK_RX.sub(" ", text)
    words = [m.group(0) for m in re.finditer(r"[^\s,;:?()\"<>\[\]{}]+", text)]
    words += [m.group(0) for m in re.finditer(r"(?<![^\s.,_*-])(?:[^\W_][\s._*-]{1,2}){2,}[^\W_](?![^\s.,_*-])", text)]            # n i g g a, f.a.g
    for w in words:
        for part in {w, *re.split(r"[_\d]{1,}(?=[A-Za-z]{3})|(?<=[A-Za-z]{3})[_\d]+", w)}:
            q = re.sub(r"(?<=n)\*(?=g)", "i", plain(part)); q = re.sub(r"[^a-z]", "", q)
            both = {q, q.replace("l", "i")}                             # Il1| all look alike on a screen
            if sum(c.isalpha() for c in part) * 2 < sum(c.isalnum() for c in part): continue      # an amount like 696k, no word
            if len(q) >= 3 and any((STOP_RX.match(z) or IN_RX.search(z)) and not FINE_RX.search(z) for z in both) and not (len(q) == 3 and plain(part) != part.lower() and " " not in part): out.append(("stop", w)); break
    return out + [("look", m.group(0)) for m in LOOK_RX.finditer(text)] + [("look", m.group(0)) for m in re.finditer(r"(?<!\w)k[\s._-]y[\s._-]s(?!\w)", text, re.I)]


def shown(word):
    """never print a slur in full"""
    return word if word.startswith("[") else word[0] + "*" * max(1, len(word) - 2) + word[-1]


LISTEN_FOR = "nigga nigger faggot retard"                                             # a filter list: what must not get into a video


def unheard(W):
    """[(from, to, verdict)] for speech nobody wrote down, and for masked words. verdict: "slur?" when the recognition, told what to listen for, hears one
    clearly better than anything else (on the known slur 0.64 against 0.37; on harmless noises 0.23 against 0.26)"""
    import numpy as np, ytwords
    f, v = W / "words.json", W / "voice.wav"
    if not f.exists() or not v.exists(): return None
    x = d.audio(v, 16000); H = json.loads(f.read_text(encoding="utf-8")); wrote = [w for w in H if not w.get("own") or w.get("p", 1) > .6]; spots = [(a, b) for a, b in ytwords.unwritten(x, wrote)] + [(w["s"], max(w["e"], w["s"] + .5)) for w in H if "__" in w["w"]]; out = []
    if not spots: return out
    model = ytwords.speech("small.en" if (d.CFG.get("language") or "en") == "en" else "small")

    def hear(a, b, words):
        y = np.concatenate([np.zeros(4000, np.float32), x[int(max(0, a - .25) * 16000):int((b + .25) * 16000)], np.zeros(4000, np.float32)]); r = list(model.transcribe(y, language=d.CFG.get("language") or "en", temperature=0.0, condition_on_previous_text=False, without_timestamps=True, max_new_tokens=16, hotwords=words)[0])
        return " ".join(s.text for s in r), float(np.exp(np.mean([s.avg_logprob for s in r]))) if r else 0.0
    for a, b in spots[:8]:
        k = "unclear"
        for a2 in (a - .35, a):                               # the word before may cover its beginning
            t1, p1 = hear(a2, b, LISTEN_FOR); bad = any(l == "stop" for l, _ in scan(t1))
            if not bad and p1 >= .45: break                  # clearly something else
            if bad and p1 >= .45 and p1 > 1.3 * hear(a2, b, None)[1]: k = "slur?"; break
        out.append((a, b, k))
    return out + [(a, b, "unclear") for a, b in spots[8:]]


def page(W, spots):
    """LISTEN.html: the places a human must hear, one second around each"""
    import base64
    v = W / "voice.wav"; rows = []
    for n, (a, b, k) in enumerate(spots, 1):
        t = W / f"listen_{n}.mp3"; d.run([d.FF, "-v", "error", "-y", "-ss", f"{max(0, a - 1):.2f}", "-t", f"{b - a + 2:.2f}", "-i", v, t], 60)
        rows.append(f'<section><h2>{n}. at {a:.1f} seconds</h2><p>{"Probably a bad word." if k == "slur?" else "Somebody speaks, nobody wrote it down."}</p><audio controls src="data:audio/mpeg;base64,{base64.b64encode(t.read_bytes()).decode()}"></audio></section>'); t.unlink()
    out = W / "LISTEN.html"; out.write_text("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Is there a bad word here?</title><style>body{font:17px/1.5 system-ui,sans-serif;max-width:560px;margin:0 auto;padding:32px 20px;background:#f6f5f2;color:#1d1c1a}h1{font-size:25px;margin:0 0 6px}h2{font-size:18px;margin:0}p{margin:2px 0 10px;color:#56534d}section{padding:18px 0;border-top:1px solid #d5d2ca}audio{width:100%}@media(prefers-color-scheme:dark){body{background:#1b1a18;color:#eceae5}p{color:#aaa69e}section{border-color:#3a3833}}</style><h1>Is there a bad word here?</h1><p>Each piece starts one second before the place. Tell Claude the number and "fine" or "cut it".</p>""" + "".join(rows) + "</html>", encoding="utf-8"); return out


def print_of(W):
    """what the check belongs to: these cuts of these files"""
    J = json.loads((W / "cuts.json").read_text(encoding="utf-8")); return [[round(c["start"], 2), round(c["end"], 2), round(c["offset"], 2), c["raw"]] for c in J["cuts"]]


def footage(t, cuts):
    """(raw file, second in it) that is played at t. The lock belongs to the FOOTAGE: after a new cut the same second of the Short can be another moment"""
    c = next((c for c in cuts if c[0] - .02 <= t < c[1] + .02), None); return (c[3], round(t + c[2], 2)) if c else None


def carry(old, was, found, now):
    """what the user already heard stays heard, but only for the same footage and the same word; a place nobody has heard yet stays open while its footage is in the cut.
    old / found = places before and now, was / now = the cuts they belong to"""
    for y in old: y.setdefault("raw", footage(y["at"], was))
    for x in found: x["raw"] = footage(x["at"], now)
    near = lambda x, y: x["raw"] and y["raw"] and x["raw"][0] == y["raw"][0] and abs(x["raw"][1] - y["raw"][1]) < .15 and x["level"] == y["level"] and x["where"] == y["where"]
    for x in found:
        if any(y.get("ok") and near(x, y) and x["word"] == y["word"] for y in old): x["ok"] = True
    for y in old:
        if y.get("ok") or y["level"] not in ("stop", "listen") or not y["raw"] or any(near(x, y) for x in found): continue
        for a, b, o, r in now:
            if r == y["raw"][0] and a - .02 <= y["raw"][1] - o < b: found.append(dict(y, at=round(y["raw"][1] - o, 2), kept="nobody has heard it yet")); break
    return found


def gate(W):
    """before saving into CapCut: [] = free, else the reasons"""
    W = Path(W); f = W / "risk_state.json"; s = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if not s.get("full") or s.get("cuts") != print_of(W):
        print("slur check of every second before saving (about a minute) ...", flush=True); r = subprocess.run([d.PY, "-X", "utf8", Path(__file__), W.resolve().parent, "--full"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200); print(r.stdout.strip())
        if r.returncode: return [f"the slur check failed, nothing was checked: {r.stderr.strip()[-300:]}"]
    R = json.loads((W / "risk.json").read_text(encoding="utf-8")); open_ = [x for x in R if x["level"] in ("stop", "listen") and not x.get("ok")]
    return [f"{x['at']:.1f} s ({x['where']}): " + ("a slur" if x["level"] == "stop" else "speech nobody wrote down") for x in open_]


def screen(job, J, step=2.0, full=False):
    """[(timeline second, level, word, line)] : the raw's key pictures (one every 1-7 s; a line of chat that came and went in between is missed), read by Windows OCR (4 cores: two readers)"""
    ps = Path(__file__).with_name("ocr.ps1"); out = []; t0 = time.time(); seen = set()
    with tempfile.TemporaryDirectory(prefix="ddocr_") as tmp:
        tmp = Path(tmp); n = 0
        part = []                                        # one jump into the file costs 5 s: pieces that lie close together are read in one go
        for c in sorted(J["cuts"], key=lambda c: (c["raw"], c["start"] + c["offset"])):
            a, b = c["start"] + c["offset"], c["end"] + c["offset"]
            if part and part[-1][0] == c["raw"] and a - part[-1][2] < 8: part[-1][2] = max(part[-1][2], b)
            else: part.append([c["raw"], max(0, a), b])
        for q, (w, a, b) in enumerate(part):
            r = d.run([d.FF, "-v", "error", *([] if full else ["-skip_frame", "nokey"]), "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", J["raws"][w], "-an", "-vf", f"fps={1 / step}:start_time=0,scale=1920:-2", "-compression_level", "1", tmp / f"{q:03d}_%04d.png"], 900 if full else 280, True)
            if r.returncode or not list(tmp.glob(f"{q:03d}_*.png")): raise RuntimeError("the stream's picture could not be read, the on-screen chat is NOT checked: " + r.stderr[-200:])
        twin = set()                                     # only key pictures are decoded (1440p at 60 fps took minutes); between two of them the picture repeats
        for f in sorted(tmp.glob("*.png")):
            h = (f.name[:3], hash(f.read_bytes())); f.unlink() if h in twin else twin.add(h)
        t1 = time.time(); ps_run = [subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-Dir", str(tmp), "-Out", str(tmp / f"o{i}.txt"), "-Part", str(i), "-Of", "2"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) for i in (0, 1)]
        for i, p in enumerate(ps_run):
            _, err = p.communicate(timeout=900 if full else 280)
            if p.returncode or not (tmp / f"o{i}.txt").exists(): raise RuntimeError("Windows OCR failed: " + (err or "")[-300:])
            for l in (tmp / f"o{i}.txt").read_text(encoding="utf-8-sig").splitlines():
                name, _, text = l.partition("\t"); n += 1; at, k = name.split("_"); w, a, _ = part[int(at)]; raw_t = a + (int(k) - 1) * step; at = next((raw_t - c["offset"] for c in J["cuts"] if c["raw"] == w and c["start"] - step <= raw_t - c["offset"] <= c["end"] + step), None)
                if text.startswith("ERR"): raise RuntimeError("Windows OCR failed: " + text[:200])
                if at is None: continue                       # a second the edit does not use
                seen.update(text.split(" | "))
                for line in text.split(" | "): out += [(max(0, at), lvl, bad, line) for lvl, bad in scan(line)]
    (Path(job) / "work" / "screen.txt").write_text("\n".join(sorted(seen)), encoding="utf-8")      # names.py looks for player names in it
    print(f"  pictures {t1 - t0:.0f} s, reading them {time.time() - t1:.0f} s"); return sorted(out), n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("job"); ap.add_argument("--no-screen", action="store_true"); ap.add_argument("--full", action="store_true"); ap.add_argument("--ok", nargs="+", type=float); a = ap.parse_args(); W = Path(a.job) if Path(a.job).is_absolute() else d.JOBS / a.job; W = W if W.name == "work" else W / "work"; found = []
    old = json.loads((W / "risk.json").read_text(encoding="utf-8")) if (W / "risk.json").exists() else []
    if a.ok:
        for t in a.ok:
            hit = [x for x in old if abs(x["at"] - t) < .3 and x["level"] in ("stop", "listen")]; [x.update(ok=True) for x in hit]; print(f"{t}: " + (f"{len(hit)} place(s) marked as heard and fine" if hit else "nothing open there"))
        (W / "risk.json").write_text(json.dumps(old, indent=1, ensure_ascii=False), encoding="utf-8"); return
    was = json.loads((W / "risk_state.json").read_text(encoding="utf-8")).get("cuts", []) if (W / "risk_state.json").exists() else []
    (W / "risk_state.json").unlink(missing_ok=True)
    for name in ("words.json", "words_ref.json"):
        f = W / name
        if not f.exists(): print(f"  {name}: missing, not checked"); continue
        H = json.loads(f.read_text(encoding="utf-8"))
        for h in H: found += [dict(at=round(h["s"], 2), level=lvl, word=w, where="voice" if name == "words.json" else "reference") for lvl, w in scan(h["w"].strip(".,?!\"'"))]
    U = unheard(W)
    for x, y, k in U or []: found.append(dict(at=x, to=y, level="stop" if k == "slur?" else "listen", word="[slur?]" if k == "slur?" else "[not written down]", where="voice"))
    (W / "LISTEN.html").unlink(missing_ok=True); lp = page(W, U) if U else None
    n = 0
    if not a.no_screen:
        hits, n = screen(W.parent, json.loads((W / "cuts.json").read_text(encoding="utf-8")), 1.0 if a.full else 2.0, a.full)
        found += [dict(at=round(t, 2), level=lvl, word=w, where="on screen", line=re.sub(re.escape(w), shown(w), line)[:80]) for t, lvl, w, line in hits]
    now = print_of(W); found = carry(old, was, found, now)
    (W / "risk_state.json").write_text(json.dumps(dict(full=bool(a.full) and U is not None, cuts=now)), encoding="utf-8")      # speech that was never written down = not checked, however often it is tried
    (W / "risk.json").write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"checked: speech{f' and {n} pictures of the stream' if n else ' only'}")
    for lvl, say in (("stop", "STOP, a slur: tell the user before building, offer a version without that second"), ("listen", f"LISTEN, somebody speaks and nobody wrote it down (YouTube leaves slurs out without a mark); send the user {lp}"), ("look", "look at / listen to"), ("masked", "hidden word, listen")):
        g = {}
        for x in found:
            if x["level"] == lvl: g.setdefault((shown(x["word"]), x["where"]), []).append(x["at"])
        if g: print(f"{say}:"); [print(f"  {w} ({where}) at " + ", ".join(f"{t:.1f}" for t in sorted(set(ts))[:12])) for (w, where), ts in g.items()]
    if U is None: sys.exit("!! unwritten speech NOT checked: work/words.json or work/voice.wav is missing, run words.py first")
    if not found: print("no risky words found (shouted words and tiny chat can be missed)")


if __name__ == "__main__": main()
