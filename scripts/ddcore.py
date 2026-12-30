"""Shared core: paths, media decoding on ONE clock, matching helpers.

Every time in every tool is CONTAINER time (what CapCut plays): t = 0 is the earlier of the first video frame and the
first audio sample. audio() pads late audio and fills holes, frames() repeats the first picture until the video starts,
so sound and picture can never drift apart between tools.
All paths come from settings.py (~/.capcut-agent/config.json). Run the tools with python -X utf8.
"""
import ast, json, os, re, subprocess, sys, time, wave
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as _S

SKILL = Path(_S.SKILL); CFG = _S.CFG
TOOLS, JOBS, LIBRARY, DRAFTS, PROJECT = _S.HOME, _S.JOBS, _S.LIBRARY, _S.DRAFTS, _S.DRAFT
TEST = os.environ.get("CAPCUT_TEST_DRAFTS")                                       # a throw-away drafts folder for tests: checkpoints and corrections go there too
if TEST: DRAFTS = Path(TEST)
CHECKPOINTS = DRAFTS / "_checkpoints" if TEST else _S.CHECKPOINTS
CORRECTIONS = DRAFTS / "_corrections" if TEST else JOBS / "_corrections"
FF, FP, PY, NODE = _S.FF, _S.FFPROBE, _S.PY, _S.NODE
STARTER_BANK, USER_BANK = SKILL / "styles" / "style_bank.json", _S.HOME / "style_bank.json"      # the user's own harvested styles win
expand, contract, draft_name = _S.expand, _S.contract, _S.draft_name
for f in (TOOLS, LIBRARY): f.mkdir(parents=True, exist_ok=True)
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".mp4", ".mov", ".webm")
for s in (sys.stdout, sys.stderr):
    try: s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


CHANNEL = None
def use_channel(job):
    """A job for ANOTHER channel holds a file channel.txt with a name from the settings' "channels": {"clips": {"project": "clips", "hashtags": "...", "credit": "...", "paid": "#ad"}}.
    That channel has its own CapCut project, its own learned style (_corrections_<name>) and its own upload text, so it can never change the main one."""
    global CHANNEL, PROJECT, CORRECTIONS
    job = Path(job); f = next((q / "channel.txt" for q in (job, job.parent) if (q / "channel.txt").is_file()), None)
    if not f: return
    name = f.read_text(encoding="utf-8").strip(); c = (CFG.get("channels") or {}).get(name)
    if c is None: sys.exit(f"{f} says \"{name}\", but the settings have no such channel under \"channels\"")
    CHANNEL = name; CFG.update({k: v for k, v in c.items() if k in ("hashtags", "credit", "paid", "exports")}); PROJECT = c.get("project", PROJECT); CORRECTIONS = CORRECTIONS.with_name("_corrections_" + re.sub(r"[^\w-]", "", name))


for _a in sys.argv[:4]:                                   # the build file, or the job named on the command line, says which channel it is
    if _a and _a != "-c" and not _a.startswith("--"):
        for _p in (Path(_a), Path(_a).parent, JOBS / _a):
            try: use_channel(_p)
            except (OSError, ValueError): pass


def run(cmd, timeout=600, text=False):
    """subprocess.run at below-normal priority with a time limit, so a stuck tool can never hang a job."""
    return subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
                          **(dict(text=True, encoding="utf-8", errors="replace") if text else {}))


def youtube_says_stop(text=None):
    """YouTube answered "confirm you're not a bot" or "too many requests": note it and ask nothing more for 6 hours. Never work around it (no cookies, no other address)
    without the user's word. With text: is this such an answer? Without: is the pause still on? Returns a sentence or None."""
    f = JOBS / "_streams" / "pause.json"
    if text is not None:
        if not re.search(r"not a bot|HTTP Error 429|Too Many Requests", str(text), re.I): return None
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(time.time()))
    if not f.exists(): return None
    left = 6 - (time.time() - json.loads(f.read_text())) / 3600
    return f"YouTube wants a break from this connection (too many questions). No more requests for {left:.1f} hours; delete {f} to try earlier" if left > 0 else None


def probe(p):
    for limit in (60, 240):                               # another render can keep the processor at 100 % for minutes: ask twice before giving up
        try: r = run([FP, "-v", "error", "-show_entries", "format=duration,start_time:stream=codec_type,codec_name,width,height,r_frame_rate,start_time,duration", "-of", "json", p], limit, True); break
        except subprocess.TimeoutExpired:
            if limit == 240: sys.exit(f"the PC is too busy to read {Path(p).name}. The file is there and nothing has to be downloaded again: run the same command once more when the PC is free")
    j = json.loads(r.stdout or "{}")
    f = j.get("format", {}); num = lambda v: float(v) if v not in (None, "N/A", "") else 0.0
    out = {"duration": num(f.get("duration")), "start": num(f.get("start_time")), "width": 0, "height": 0, "fps": 0.0, "vcodec": None, "acodec": None, "v_start": 0.0, "a_start": 0.0}
    for s in j.get("streams", []):
        if s["codec_type"] == "video" and not out["vcodec"]:
            n, d = (s.get("r_frame_rate") or "0/1").split("/")
            out.update(vcodec=s["codec_name"], width=s["width"], height=s["height"], fps=round(int(n) / max(1, int(d)), 3), v_start=num(s.get("start_time")))
        elif s["codec_type"] == "audio" and not out["acodec"]: out.update(acodec=s["codec_name"], a_start=num(s.get("start_time")))
    return out


def picture_from(path):
    """second at which a file's PICTURE really starts. A stream part can have sound from 0 but its first picture 9.5 s later, while the file says 0
    for both; everything before it is black (2026-12-28)"""
    r = run([FP, "-v", "error", "-select_streams", "v:0", "-read_intervals", "%+#1", "-show_entries", "packet=pts_time", "-of", "csv=p=0", path], 60, True).stdout.replace(",", " ").split(); r = [x for x in r if x != "N/A"]; return float(r[0]) if r else 0.0


def audio(p, sr=8000, hp=0):
    """mono float32, sample i = container time i / sr"""
    af = "aresample=async=1:min_hard_comp=0.02:first_pts=0:ochl=mono:rematrix_maxval=1.0" + (f",highpass=f={hp}" if hp else "")
    b = run([FF, "-v", "error", "-i", p, "-vn", "-af", af, "-ac", "1", "-ar", sr, "-f", "f32le", "-"]).stdout
    return np.frombuffer(b[:len(b) // 4 * 4], np.float32).copy()


def write_wav(p, x, sr):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1]); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def proxy(p, w, h, fps, cache=None, pix="gray", mini=None):
    """All frames as uint8 [n, h, w(,3)], frame i = container time i / fps. Cached on disk and memory-mapped (low RAM).
    mini=(w, h): the same decode also writes a tiny colour copy next to the cache (<cache>.rgb), used by looks.py."""
    ch = 3 if pix == "rgb24" else 1; shape = (-1, h, w, 3) if ch == 3 else (-1, h, w)
    cache = Path(cache) if cache else None
    small = Path(str(cache) + ".rgb") if cache and mini else None
    if not (cache and cache.exists() and cache.stat().st_mtime >= Path(p).stat().st_mtime and (not small or small.exists())):
        cmd = [FF, "-v", "error", "-y", "-hwaccel", "auto", "-i", p, "-an", "-vf", f"fps={fps}:start_time=0,scale={w}:{h}:flags=area,format={pix}", "-f", "rawvideo"]
        if cache is None: return np.frombuffer(run(cmd + ["-"], 1200).stdout, np.uint8).reshape(shape)
        tmp = cache.with_suffix(".part"); ex = []
        if small: ex = ["-an", "-vf", f"fps={fps}:start_time=0,scale={mini[0]}:{mini[1]}:flags=area,format=rgb24", "-f", "rawvideo", str(small) + ".part"]
        r = run(cmd + [tmp] + ex, 1200)
        if r.returncode or not tmp.exists() or not tmp.stat().st_size: raise RuntimeError(f"could not decode {p}: {r.stderr[-300:]}")
        os.replace(tmp, cache)
        if small: os.replace(str(small) + ".part", small)
    m = np.memmap(cache, np.uint8, "r"); return m[:len(m) // (w * h * ch) * (w * h * ch)].reshape(shape)


def frame(p, t, vf="", pix="rgb24", size=None):
    """one decoded frame at container time t; size=(w, h) of the filter output"""
    w, h = size
    b = run([FF, "-v", "error", "-ss", f"{max(0, t):.4f}", "-i", p, "-frames:v", "1", "-vf", (vf + "," if vf else "") + f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", pix, "-"], 60).stdout
    return np.frombuffer(b, np.uint8).reshape((h, w, 3) if pix == "rgb24" else (h, w))


def xcorr(sig, q, floor=2e-3):
    """normalised cross-correlation of template q along sig (index = start of q in sig); silent stretches cannot fake a hit"""
    m = len(q)
    if len(sig) < m or m < 8: return np.zeros(1, np.float32)
    n = 1 << int(np.ceil(np.log2(len(sig) + m)))
    c = np.fft.irfft(np.fft.rfft(sig, n) * np.conj(np.fft.rfft(q, n)), n)[:len(sig) - m + 1]
    cs = np.concatenate([[0], np.cumsum(sig.astype(np.float64) ** 2)]); e = np.sqrt(np.maximum(cs[m:] - cs[:-m], floor * float(q @ q) + 1e-6))
    return c / (e * np.linalg.norm(q) + 1e-9)


def peaks(c, k, gap):
    c = c.copy(); out = []
    for _ in range(k):
        i = int(c.argmax())
        if c[i] <= 0: break
        out.append((i, float(c[i]))); c[max(0, i - gap):i + gap + 1] = -1
    return out


def db(x): return 10 * np.log10(float(np.mean(np.square(x, dtype=np.float64))) + 1e-12)


def lib_audio(sr=8000):
    """{file name: float32 audio} for the whole media library, decoded once into tools/libcache."""
    d = TOOLS / "libcache2"; d.mkdir(exist_ok=True); out = {}
    for f in sorted(LIBRARY.iterdir()):
        if f.suffix.lower() not in AUDIO_EXT: continue
        c = d / (f.name + f".m{sr}.npy")
        if not c.exists() or c.stat().st_mtime < f.stat().st_mtime:
            x = audio(f, sr)
            if not len(x): continue
            np.save(c, (np.clip(x, -1, 1) * 32767).astype(np.int16))
        out[f.name] = c
    return {k: np.load(v).astype(np.float32) / 32768 for k, v in out.items()}


def load_cuts(p):
    """[(start, end, offset)] from cuts.json or any text holding a CUTS = [...] list."""
    t = Path(p).read_text(encoding="utf-8-sig")
    if str(p).endswith(".json"): return [(c["start"], c["end"], c["offset"]) for c in json.loads(t)["cuts"]]
    m = re.search(r"CUTS\s*=\s*(\[.*?\])\s*$", t, re.S | re.M); return [tuple(c[:3]) for c in ast.literal_eval(m.group(1))]
