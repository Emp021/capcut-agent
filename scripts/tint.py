"""tint.py <job folder> : the REAL added flashes, also soft ones. Compares the webcam's colour in reference and raw, 15 times a second: game light is in
both, an added flash only in the reference. All three ratios up alike = white, red up more = coral / warm, green and blue down = red. About 20 s.
Needs work/cuts.json. The raw webcam box fits the usual layout (top left)."""
import subprocess, json, sys, numpy as np
import ddcore as d
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
J=str(Path(sys.argv[1]) if Path(sys.argv[1]).is_absolute() else d.JOBS/sys.argv[1]); F=d.FF
C=json.load(open(J+r'\work\cuts.json',encoding='utf-8')); fps=15
def get(f,ss,t,crop):
    o=subprocess.run([F,'-v','error','-ss',f'{ss:.3f}','-t',f'{t:.3f}','-i',f,'-vf',f'fps={fps},{crop},scale=8:8:flags=area','-pix_fmt','rgb24','-f','rawvideo','-'],capture_output=True).stdout
    return np.frombuffer(o,'u1').reshape(-1,64,3).mean(1)
REF=str(next(f for f in Path(J).glob('reference.*') if f.suffix in ('.webm','.mp4','.mkv')))
def one(c):
    a=get(REF,c['start'],c['end']-c['start'],'crop=iw*.9:ih*.33:iw*.05:0'); b=get(str(C['raws'][c['raw']]),c['start']+c['offset'],c['end']-c['start'],'crop=iw*.21:ih*.23:iw*.012:0'); return c,a,b
with ThreadPoolExecutor(2) as ex: R=list(ex.map(one,C['cuts']))
base=np.median(np.vstack([ (a[:min(len(a),len(b))]+1)/(b[:min(len(a),len(b))]+1) for c,a,b in R]),0); print('usual ratio',base.round(2))
for c,a,b in R:
    n=min(len(a),len(b)); q=(a[:n]+1)/(b[:n]+1)/base
    for i in range(n):
        if abs(q[i]-1).max()>.10: print(f"{c['start']+i/fps:6.2f} ref {a[i].round()} raw {b[i].round()} ratio r{q[i][0]:.2f} g{q[i][1]:.2f} b{q[i][2]:.2f}")
