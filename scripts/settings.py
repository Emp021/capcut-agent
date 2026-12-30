"""Per-user settings for every script in this skill.

Values come from (first match wins): an environment variable, ~/.capcut-agent/config.json, a default.
Run `python scripts/settings.py --init` once to write a config.json you can edit, and `python scripts/settings.py`
to print what the scripts will use.

    key in config.json   env var                 what it is
    draft_name           CAPCUT_DRAFT            the CapCut project (draft) the agent edits, e.g. "My Shorts"
    capcut_drafts_dir    CAPCUT_DRAFTS_DIR       CapCut's draft folder (default: %LOCALAPPDATA%/CapCut/User Data/Projects/com.lveditor.draft)
    media_library        CAPCUT_MEDIA_LIBRARY    your folder of music, SFX and flash overlays
    jobs_dir             CAPCUT_JOBS_DIR         where downloaded reference + raw clips go, one folder per job
    checkpoints_dir      CAPCUT_CHECKPOINTS_DIR  backups of the draft taken before every save
    ffmpeg_dir           FFMPEG_DIR              folder with ffmpeg/ffprobe (default: whatever is on PATH)
    python               CAPCUT_AGENT_PYTHON     Python with yt-dlp, faster-whisper, shazamio (default: this Python)
    node                 CAPCUT_AGENT_NODE       Node.js, used by yt-dlp for YouTube's JS challenge (default: PATH)
    vocabulary           CAPCUT_VOCABULARY       names and special words in your videos, helps the captions (e.g. "Minecraft: elytra, spawner")
    language             CAPCUT_LANGUAGE         spoken language, two letters (default: en)
    channel              CAPCUT_CHANNEL          link of the channel whose streams you clip (streams.py looks there for new ones)
    my_channel           CAPCUT_MY_CHANNEL       link of your own channel (results.py reads its public numbers)
    exports              CAPCUT_EXPORTS          folder CapCut exports to (publish.py finds the finished file there; default: Desktop)
    hashtags             CAPCUT_HASHTAGS         for the upload text, e.g. "#minecraft #shorts"
    credit               CAPCUT_CREDIT           first line of the description, e.g. "Clip from NAME's stream"
    channels             (config.json only)      other channels you make clips for: {"clips": {"project": "clips", "hashtags": "#x", "credit": "...", "paid": "#ad"}};
                                                 a job folder with a file channel.txt that says "clips" uses that project, its own learned style and its text
    zooms                CAPCUT_ZOOMS            true = follow the reference's punch-ins and slow zooms (default), false = none
"""
import json, os, shutil, sys
from pathlib import Path

_LEGACY = Path.home() / ".capcut-shorts"   # folder name before the rename to capcut-agent
HOME = Path(os.environ.get("CAPCUT_AGENT_HOME") or os.environ.get("CAPCUT_SHORTS_HOME")
            or (_LEGACY if _LEGACY.exists() and not (Path.home() / ".capcut-agent").exists() else Path.home() / ".capcut-agent"))
CONFIG = HOME / "config.json"
_cfg = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}


def _get(key, env, default):
    v = os.environ.get(env) or _cfg.get(key)
    return v if v not in (None, "") else default


CFG = {"vocabulary": _get("vocabulary", "CAPCUT_VOCABULARY", ""), "language": _get("language", "CAPCUT_LANGUAGE", "en"),
       **{k: _get(k, "CAPCUT_" + k.upper(), "") for k in ("channel", "my_channel", "exports", "hashtags", "credit")},
       "channels": _cfg.get("channels") or {},
       "zooms": str(_get("zooms", "CAPCUT_ZOOMS", True)).lower() not in ("false", "0", "no", "off")}
SKILL = str(Path(__file__).resolve().parent.parent).replace("\\", "/")   # this skill's folder
_LOCAL = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
DRAFT = _get("draft_name", "CAPCUT_DRAFT", "")
DRAFTS = Path(_get("capcut_drafts_dir", "CAPCUT_DRAFTS_DIR", Path(_LOCAL) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"))
LIBRARY = Path(_get("media_library", "CAPCUT_MEDIA_LIBRARY", HOME / "library"))
JOBS = Path(_get("jobs_dir", "CAPCUT_JOBS_DIR", Path.home() / "Videos" / "capcut-agent-jobs"))
CHECKPOINTS = Path(_get("checkpoints_dir", "CAPCUT_CHECKPOINTS_DIR", HOME / "checkpoints"))
FFDIR = _get("ffmpeg_dir", "FFMPEG_DIR", "")
PY = _get("python", "CAPCUT_AGENT_PYTHON", os.environ.get("CAPCUT_SHORTS_PYTHON") or sys.executable)


def _tool(name):
    if FFDIR:
        for n in (name + ".exe", name):
            if (Path(FFDIR) / n).exists(): return str(Path(FFDIR) / n)
    return shutil.which(name) or name


FF = _tool("ffmpeg")
FFPROBE = _tool("ffprobe")
NODE = _get("node", "CAPCUT_AGENT_NODE", os.environ.get("CAPCUT_SHORTS_NODE") or shutil.which("node") or "node")


def draft_name(name=None):
    """The draft to edit: the argument, else draft_name from the config. Never guesses."""
    n = name or DRAFT
    if not n: raise SystemExit(f"No CapCut draft set: put \"draft_name\" in {CONFIG} or set CAPCUT_DRAFT")
    return n


def expand(text):
    """Style-bank JSON stores CapCut cache paths as {LOCALAPPDATA}/... and bundled assets as {SKILL}/...;
    turn them into this machine's paths."""
    return text.replace("{LOCALAPPDATA}", _LOCAL.replace("\\", "/")).replace("{SKILL}", SKILL)


def contract(text):
    """Inverse of expand(): store this machine's LOCALAPPDATA as {LOCALAPPDATA} so a bank is portable."""
    local = _LOCAL.replace("\\", "/")
    text = text.replace(SKILL, "{SKILL}")
    return text.replace(local, "{LOCALAPPDATA}").replace(local.replace("/", "\\\\"), "{LOCALAPPDATA}")


if __name__ == "__main__":
    if "--init" in sys.argv:
        HOME.mkdir(parents=True, exist_ok=True)
        if CONFIG.exists(): print(f"{CONFIG} already exists, not overwritten")
        else:
            CONFIG.write_text(json.dumps({"draft_name": "", "media_library": str(LIBRARY), "jobs_dir": str(JOBS),
                                          "ffmpeg_dir": "", "python": "", "node": "", "vocabulary": "", "language": "en",
                                          "channel": "", "my_channel": "", "exports": "", "hashtags": "", "credit": "", "zooms": True}, indent=2), encoding="utf-8")
            print(f"wrote {CONFIG} - fill in draft_name and media_library")
    for k in ("DRAFT", "DRAFTS", "LIBRARY", "JOBS", "CHECKPOINTS", "FF", "FFPROBE", "PY", "NODE"):
        print(f"{k:12} {globals()[k]}")
