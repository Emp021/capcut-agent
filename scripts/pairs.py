"""pairs.py <ref> <raw> <cuts file> <out.jpg> t ... : montage, per t: reference frame | raw full frame at the predicted time."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, sys, ast, os, tempfile
FF = _S.FF
ref, raw, cf, out = sys.argv[1:5]; ts = [float(x) for x in sys.argv[5:]]
CUTS = ast.literal_eval(open(cf).read().split("=", 1)[1].strip())
tmp = tempfile.mkdtemp(); tiles = []
for k, t in enumerate(ts):
    off = next(o for rs, re_, o in CUTS if rs <= t < re_)
    a, b = os.path.join(tmp, f"a{k}.png"), os.path.join(tmp, f"b{k}.png")
    subprocess.run([FF, "-v", "error", "-y", "-ss", str(t), "-i", ref, "-frames:v", "1", "-vf", f"scale=270:480,drawtext=text='ref {t:.2f}':x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black", a])
    subprocess.run([FF, "-v", "error", "-y", "-ss", f"{t + off:.3f}", "-i", raw, "-frames:v", "1", "-vf", f"scale=480:270,pad=480:480:0:105,drawtext=text='raw {t + off:.2f}':x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black", b])
    tiles += [a, b]
args = [FF, "-v", "error", "-y"]
for p in tiles: args += ["-i", p]
n = len(ts); cols = 2
rows = []
fc = ""
for k in range(n): fc += f"[{2*k}:v][{2*k+1}:v]hstack[r{k}];"
fc += "".join(f"[r{k}]" for k in range(n)) + f"vstack=inputs={n}" if n > 1 else "[r0]null"
subprocess.run(args + ["-filter_complex", fc, out])
