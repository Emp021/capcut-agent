"""shzrate.py <audio> <t0> <dur> rate... : Shazam the snippet resampled (asetrate) to undo slowed/sped edits."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import asyncio, subprocess, sys, os, tempfile
from shazamio import Shazam
sys.stdout.reconfigure(encoding="utf-8")
FF = _S.FF
src, t0, dur = sys.argv[1], sys.argv[2], sys.argv[3]
tmp = tempfile.mkdtemp()
async def go():
    sh = Shazam()
    for r in sys.argv[4:]:
        p = os.path.join(tmp, f"r{r}.wav")
        subprocess.run([FF, "-v", "error", "-y", "-ss", t0, "-t", dur, "-i", src, "-ac", "1",
                        "-af", f"asetrate=44100*{r},aresample=44100,volume=4dB", "-ar", "44100", p])
        for attempt in range(2):
            try:
                res = await asyncio.wait_for(sh.recognize(p), 60); break
            except Exception as e:
                res = None; print(f"rate {r} error {type(e).__name__}", flush=True); await asyncio.sleep(10)
        if res is None: continue
        tr = res.get("track") or {}; m = (res.get("matches") or [{}])[0]
        print(f"rate {r}: {tr.get('title')} - {tr.get('subtitle')}  offset {m.get('offset')}", flush=True)
        await asyncio.sleep(5)
asyncio.run(go())
