"""preview_layout.py <raw> <raw_t> <out.jpg> : composite the layers the way CapCut places them (fit width, scale, transform),
so a new layout can be compared side by side with the reference BEFORE saving the draft.

Edit L for your layout: (file, width, height, CapCut transform). The example is a 3-layer layout for a browser-game
stream: full gameplay, an ffmpeg-cropped answer box, and an ffmpeg-cropped facecam on top. Cropped layers live in
<draft>/capcut_assets/.
"""
import subprocess, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import settings
FF = settings.FF
if len(sys.argv) < 4: raise SystemExit(__doc__)
RAW = sys.argv.pop(1)
A = str(settings.DRAFTS / settings.draft_name() / "capcut_assets") + os.sep
L = [(RAW, 2560, 1440, dict(scale=3.0898, x=0.3398, y=-0.5136)),
     (A + "answerbox.mp4", 920, 136, dict(scale=0.8024, x=0.0059, y=-0.5127)),
     (A + "facecam.mp4", 556, 312, dict(scale=1.6101, x=0.011, y=0.698))]
t = sys.argv[1]; args = [FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=1080x1920:d=1"]
tmp = []
for i, (p, *_) in enumerate(L):
    f = os.path.join(os.path.dirname(sys.argv[2]), f"_layer{i}.png"); tmp.append(f)
    subprocess.run([FF, "-v", "error", "-y", "-ss", t, "-i", p, "-frames:v", "1", f], check=True)
    args += ["-i", f]
fc, last = [], "0:v"
for i, (p, w, h, g) in enumerate(L):
    W = 1080 * g["scale"]; H = W * h / w
    cx, cy = 540 + g["x"] * 540, 960 - g["y"] * 960
    fc.append(f"[{i+1}:v]scale={int(W)}:{int(H)}[l{i}]")
    fc.append(f"[{last}][l{i}]overlay={int(cx - W / 2)}:{int(cy - H / 2)}[o{i}]"); last = f"o{i}"
args += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-frames:v", "1", "-vf" if False else "-q:v", "3", sys.argv[2]]
subprocess.run(args, check=True)
