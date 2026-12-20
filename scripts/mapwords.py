"""mapwords.py raw_words.json : print raw words that fall inside the cut map, at timeline time."""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
import ast
CUTS = ast.literal_eval(open(sys.argv[2]).read().split('=',1)[1].strip())
W = json.load(open(sys.argv[1], encoding="utf-8"))
W = W.get("words", W) if isinstance(W, dict) else W
out = []
for w in W:
    s, e, t = (w["s"], w["e"], w["w"]) if isinstance(w, dict) else (w[0], w[1], w[2])
    for rs, re_, off in CUTS:
        if rs + off - 0.05 <= s < re_ + off:
            out.append(f"{s - off:.2f}-{min(e - off, re_):.2f}:{t.strip()}"); break
for i in range(0, len(out), 8): print("  ".join(out[i:i + 8]))


