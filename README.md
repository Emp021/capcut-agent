# CapCut Shorts

**An AI-agent skill that edits long stream clips into YouTube Shorts inside your own CapCut project, by matching a
finished reference Short you give it.**

Send your agent two links: a Short whose editing you want to match, and the stream VOD with the start and end of the
moment. It downloads both, works out frame-exact cuts, writes word-timed captions, adds the headline, labels, colour
flashes, sound effects and music beds, and saves it all straight into your CapCut draft. You open CapCut and review.

No mouse or keyboard automation: it writes CapCut's draft files directly, with a backup before every save.

```
"Edit this into a Short like the reference: <reference Short URL>, stream <VOD URL> from 1:02:10 to 1:04:30"
```

**No reference? (experimental)** Give it just the raw clip. It reads the transcript and the frames, picks the moment,
makes its own cuts, writes the headline and captions, places labels, flashes and sound effects, and scores it from your
music library in the same house style. It shows you the plan before it touches your project.

```
"Make a Short from this stream: <VOD URL> from 2:14:00 to 2:17:30, no reference"
```

> Windows + CapCut desktop 9.x. Works with Claude Code and other agents that load `SKILL.md` skills.

---

## What it does

| Step | How |
|---|---|
| **Fetch** | `fetch_clips.py` downloads the reference and only the needed slice of the VOD (yt-dlp) |
| **Cut map** | Audio cross-correlation finds where every reference shot comes from in the raw, frame-exact; picture matching covers fast-forwards and music-covered stretches |
| **Captions** | faster-whisper word timings, Title Case, ≤ 4 words per chunk, in your caption style |
| **Overlays** | Headline, annotation labels with typing sounds, event labels, red/green flashes, all cloned from your reviewed styles |
| **Audio** | Subtracts the raw's own audio from the reference to isolate the added music + SFX, then finds them in your library (or names them with Shazam) |
| **Build** | `capdraft.py` writes video, image, audio and text tracks into your draft, with a checkpoint and every CapCut 9.x mirror file |
| **Learn** | After you fix an edit in CapCut, the agent diffs your changes, saves your styles and writes the lesson into the skill |

## Requirements

- Windows with **CapCut desktop 9.x**
- ffmpeg + ffprobe, Node.js, Python 3.10+
- Python packages: `pip install -r requirements.txt` (numpy, faster-whisper, shazamio, yt-dlp, yt-dlp-ejs)
- An AI agent that loads skills (e.g. Claude Code)

## Install

```bash
git clone https://github.com/Emp021/capcut-shorts.git ~/.claude/skills/capcut-shorts
cd ~/.claude/skills/capcut-shorts
pip install -r requirements.txt
python scripts/settings.py --init      # writes ~/.capcut-shorts/config.json
```

Edit `~/.capcut-shorts/config.json`:

```json
{
  "draft_name": "My Shorts",
  "media_library": "D:/Editing/library",
  "jobs_dir": "C:/Users/you/Videos/capcut-shorts-jobs"
}
```

- `draft_name`: the one CapCut project the agent is allowed to edit (create an empty one for it)
- `media_library`: your music, SFX and overlays
- optional: `ffmpeg_dir`, `python`, `node`, `capcut_drafts_dir`, `checkpoints_dir` (environment variables work too, see `scripts/settings.py`)

Run `python scripts/settings.py` to see what the scripts will use. Then ask your agent for an edit.

**First save on your CapCut version:** let the agent make a tiny change, open CapCut, check it, close it. Keep CapCut
closed whenever the agent saves.

## Repo layout

```
SKILL.md                 the workflow the agent follows (rules, tools, step-by-step, style profile, review log)
scripts/capdraft.py      the CapCut draft builder
scripts/settings.py      per-user paths (config.json / env vars)
scripts/*.py             cut mapping, audio separation, music/SFX search, picture matching, layout, verification
examples/build_flagged.py  a complete, reviewed build script to copy per job
examples/preview_layout.py composite a layout preview before saving
styles/style_bank.json   starter caption / headline / label / flash styles
assets/                  red and green flash overlays
```

## Safety

- Edits only the draft named in your config; never creates or duplicates projects.
- Backs up the draft before every save to `~/.capcut-shorts/checkpoints/` (restore = copy back with CapCut closed).
- Refuses to save while CapCut is running, or if the build would contain missing media.
- Never exports or uploads unless you ask.

## Rights

Only edit footage you have the right to use: your own streams, or creators who allow clipping. Match a reference's
timing and style; don't re-upload the reference. Music downloaded from YouTube can get Content ID claims; the skill logs
every download's source in your library's `_downloads_manifest.json`, and `fetch_audio.py` searches openly licensed
audio (Openverse) instead.

## Contributing

Issues and pull requests are welcome, especially: support for other CapCut versions, macOS draft paths, CapCut
crop/mask/filter fields, and new style-bank roles.

## License

[MIT](LICENSE). CapCut is a trademark of its owner; this project is not affiliated with or endorsed by CapCut or ByteDance.
