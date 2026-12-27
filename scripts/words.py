"""words.py <workdir with cuts.json> [<reference>] [--model small.en] : exact word times ON THE TIMELINE -> words.json
Transcribes the stream's clean voice put together along the cut map (no music, no effects), so the times are timeline times
and nothing needs mapping. YouTube's own captions of the stream are better than that (see ytwords.py), so with a job.json they come first, our
own words fill the holes and serve as the second opinion (words_ref.json), and the slow pass over the reference is left out.
Without them the reference itself is transcribed too (words_ref.json): each version misses other words, and Kit.captions
uses both and names the words they disagree on. Words that touch a cut are marked, because they may be cut off.
"""
import argparse, json, time
from pathlib import Path
import numpy as np
import ddcore as d


def level(x):
    """even out the loudness (a whispered line next to a shout was skipped before)"""
    n = 1600; e = np.array([np.sqrt(np.mean(x[i:i + n] ** 2) + 1e-9) for i in range(0, len(x), n)]); e = np.convolve(np.pad(e, 5, mode="edge"), np.ones(11) / 11, "valid")
    return (x * np.interp(np.arange(len(x)), np.arange(len(e)) * n + n / 2, np.clip(.1 / np.maximum(e, .004), .5, 8))).astype(np.float32)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("work"); ap.add_argument("ref", nargs="?"); ap.add_argument("--model", default="small.en" if (d.CFG.get("language") or "en") == "en" else "small"); ap.add_argument("--threads", type=int, default=3); a = ap.parse_args(); W = Path(a.work); t0 = time.time()
    J = json.loads((W / "cuts.json").read_text(encoding="utf-8")); SR = 16000; raws = [d.audio(r, SR) for r in J["raws"]]; T = max(c["end"] for c in J["cuts"]); X = np.zeros(int(T * SR) + SR, np.float32)
    for c in J["cuts"]:
        i, n = int(c["start"] * SR), int((c["end"] - c["start"]) * SR); s = int((c["start"] + c["offset"]) * SR); y = raws[c["raw"]][max(0, s):max(0, s) + n]; X[i:i + len(y)] = y
    d.write_wav(W / "voice.wav", X, SR)
    from ytwords import speech, vocabulary
    M = speech(a.model, a.threads); hear = lambda x: M.transcribe(x, temperature=0.0, no_repeat_ngram_size=4, word_timestamps=True, vad_filter=False, initial_prompt=vocabulary(), condition_on_previous_text=False, language=d.CFG.get("language") or "en")[0]
    row = lambda w, t=0.0: dict(w=w.word.strip(), s=round(w.start + t, 2), e=round(w.end + t, 2), p=round(w.probability, 2))

    def listen(x, twice=True):
        """whole recording, then once more on every stretch that has voice but got no words"""
        got = [row(w) for s in hear(x) for w in (s.words or [])]; n = SR // 10; v = np.array([d.db(X[i:i + n]) for i in range(0, len(X) - n, n)]); loud = v > max(-45, np.quantile(v, .6) - 14); marks = [0.0] + [t for w in got for t in (w["s"], min(w["e"], w["s"] + .9))] + [T]; extra = []
        for a, b in zip(marks[::2], marks[1::2]) if twice else ():
            if b - a > 1.0 and loud[int(a * 10):int(b * 10)].mean() > .35:
                a0, b0 = max(0, a - .2), min(T, b + .2); y = np.concatenate([np.zeros(SR // 2, np.float32), x[int(a0 * SR):int(b0 * SR)], np.zeros(SR // 2, np.float32)]); new = [row(w, a0 - .5) for s in hear(y) for w in (s.words or [])]; extra += [dict(w, again=True) for w in new if a - .1 <= w["s"] < b and w["p"] > .25]
        return sorted(got + extra, key=lambda w: w["s"])
    import concurrent.futures as cf, ytwords
    bg = cf.ThreadPoolExecutor(1).submit(ytwords.stream_words, W.resolve().parent)             # fetched while the computer listens
    heard = listen(level(X), False); yt, why = bg.result(); laid, info = ytwords.lay(J, heard, yt) if yt else ([], {})      # YouTube fills the holes, so no second pass
    if laid and all(v[0] is not None for v in info.values()):
        (W / "words_ref.json").write_text(json.dumps(heard, ensure_ascii=False), encoding="utf-8"); heard = ytwords.merge(laid, heard)
        print("words: YouTube's captions, checked against our own: " + ", ".join(f"{k} {v[1]} words agree" for k, v in info.items()))
    else: heard = listen(level(X))
    if a.ref and not (laid and all(v[0] is not None for v in info.values())):
        print("words: our own recognition only, " + (why or f"YouTube's captions do not fit this clip {info}"));  (W / "words_ref.json").write_text(json.dumps(listen(d.audio(a.ref, SR)), ensure_ascii=False), encoding="utf-8")
    edges = [c["start"] for c in J["cuts"][1:]]; out = [dict(w, cut=any(w["s"] - .03 < t < w["e"] + .03 for t in edges)) for w in heard]
    (W / "words.json").write_text(json.dumps(out, indent=0, ensure_ascii=False), encoding="utf-8"); line = []; print(f"{len(out)} words ({time.time() - t0:.0f} s).  ?? = unsure, | = at a cut")
    for w in out:
        if line and (w["s"] - line[-1]["e"] > .5 or len(line) > 11): print(f"{line[0]['s']:7.2f}  " + " ".join(z["w"] + ("??" if z["p"] < .5 else "") + ("|" if z["cut"] else "") for z in line)); line = []
        line.append(w)
    if line: print(f"{line[0]['s']:7.2f}  " + " ".join(z["w"] + ("??" if z["p"] < .5 else "") + ("|" if z["cut"] else "") for z in line))


if __name__ == "__main__": main()
