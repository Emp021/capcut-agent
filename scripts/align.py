"""Map a finished reference edit back onto the raw clip using word timestamps.

usage: align.py ref_words.json raw_words.json [--gap 0.6]
Prints matched blocks (ref interval -> raw interval, offset) and a proposed cut list:
consecutive matched words whose raw-minus-ref offset stays within --tol seconds form one kept segment.
"""
import json, re, sys, argparse
from difflib import SequenceMatcher

ap = argparse.ArgumentParser(); ap.add_argument("ref"); ap.add_argument("raw"); ap.add_argument("--tol", type=float, default=0.35)
a = ap.parse_args()
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())
R = json.load(open(a.ref, encoding="utf-8"))["words"]; W = json.load(open(a.raw, encoding="utf-8"))["words"]
rn = [norm(x["w"]) for x in R]; wn = [norm(x["w"]) for x in W]
sm = SequenceMatcher(None, rn, wn, autojunk=False)
pairs = []
for b in sm.get_matching_blocks():
    for k in range(b.size):
        pairs.append((b.a + k, b.b + k))
# group by stable offset
segs = []
for i, j in pairs:
    off = W[j]["s"] - R[i]["s"]
    if segs and abs(off - segs[-1]["off"]) <= a.tol and i - segs[-1]["i1"] <= 3:
        s = segs[-1]; s["i1"] = i; s["ref_e"] = R[i]["e"]; s["raw_e"] = W[j]["e"]; s["n"] += 1
        s["off"] = (s["off"] * (s["n"] - 1) + off) / s["n"]
    else:
        segs.append({"i0": i, "i1": i, "ref_s": R[i]["s"], "ref_e": R[i]["e"], "raw_s": W[j]["s"], "raw_e": W[j]["e"], "off": off, "n": 1})
print(f"ref words {len(R)}, raw words {len(W)}, matched {len(pairs)}")
for s in segs:
    words = " ".join(x["w"] for x in R[s["i0"]:s["i1"] + 1])
    print(f"ref {s['ref_s']:6.2f}-{s['ref_e']:6.2f} | raw {s['raw_s']:7.2f}-{s['raw_e']:7.2f} | off {s['off']:7.2f} | n={s['n']:3d} | {words[:90]}")
unmatched = [i for i in range(len(R)) if i not in {p[0] for p in pairs}]
print("unmatched ref words:", " ".join(f"{R[i]['w']}@{R[i]['s']:.1f}" for i in unmatched))
