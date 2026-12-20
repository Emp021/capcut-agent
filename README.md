# capcut-agent

**Let your AI coding agent edit videos in CapCut.**

capcut-agent is a skill for **Claude Code, Codex, OpenCode and Antigravity** that edits video inside your own CapCut
desktop project. It cuts, captions, adds text, flashes, zooms, music and sound effects, and saves everything straight
into the CapCut project file. You open CapCut and review, tweak or export. No mouse or keyboard automation, and a
backup before every save.

## Ways to use it

### 1. Mimic an edit: give it a finished video and the raw footage

Show it an edit you like, and the footage it was cut from. It rebuilds that edit on the raw, in your project:

- **frame-exact cuts**, found by matching the edit's audio and picture against the raw;
- **captions** timed to every word;
- **text, labels, flashes and zooms** at the same moments and in the same style;
- **music and sound effects**: it strips the raw's own audio out of the edit to hear only what was added, then finds
  those tracks in your library (or names them with Shazam).

```
"Rebuild this edit in my CapCut project: <edited video URL>. The raw is <video URL> from 1:02:10 to 1:04:30."
```

### 2. Edit on its own: give it only the raw footage *(experimental)*

No reference? It reads the transcript and the frames, picks the moment, makes its own cuts, writes the title and
captions, places labels, flashes and sound effects, and scores it from your music library. It shows you the plan
before it touches your project.

```
"Make a vertical Short from this video: <video URL> from 2:14:00 to 2:17:30."
```

### 3. Teach it your style

Fix its edit in CapCut. Next time, it reads what you changed, saves your caption, text and flash styles, and writes
the lesson into the skill, so the following edit starts closer to how you like it.

Any footage works (gameplay, streams, podcasts, vlogs, tutorials) on any canvas your CapCut project uses (9:16, 16:9,
1:1).

---

## How we use it

We use capcut-agent to make gameplay-stream Shorts for the [Dr Dih](https://www.youtube.com/@Drdihreal) channel. These
five were made in mode 1, each from a reference edit and the matching moment of a stream, then reviewed in CapCut. The
notes are from the build reports. The starter style in `styles/` is this channel's look; replace it with your own.

| Edit | What the skill did |
|:---:|---|
| [![That's Why He's The Owner 💀](https://i.ytimg.com/vi/dDcoi9HwP2g/oardefault.jpg)](https://www.youtube.com/shorts/dDcoi9HwP2g)<br>**[That's Why He's The Owner 💀](https://www.youtube.com/shorts/dDcoi9HwP2g)** | 34.0 s, 13 cuts. A teleport the audio couldn't place was found by picture matching; 5 labels, 3 flashes, music bed matched from the library. **Kept as built.** |
| [![We Officially Lost Him 💀](https://i.ytimg.com/vi/SssFSzKm9-o/oardefault.jpg)](https://www.youtube.com/shorts/SssFSzKm9-o)<br>**[We Officially Lost Him 💀](https://www.youtube.com/shorts/SssFSzKm9-o)** | 37.6 s from two raw slices, handover found to the frame; black-and-white switch on frame 27.97 like the reference. **Kept as built.** |
| [![Dr Donut Learns Japanese 💀](https://i.ytimg.com/vi/Q3evv5iWU3Q/oardefault.jpg)](https://www.youtube.com/shorts/Q3evv5iWU3Q)<br>**[Dr Donut Learns Japanese 💀](https://www.youtube.com/shorts/Q3evv5iWU3Q)** | 21.4 s, 10 cuts. Zoom onto the quiz box, red *FAIL* / green *CORRECT* labels with flashes, a quiet piano bed identified after loudness-normalising. Your fix: buzzers → vine-booms. |
| [![Must've Been The Wind 💀](https://i.ytimg.com/vi/BIBzBWgU2Eg/oardefault.jpg)](https://www.youtube.com/shorts/BIBzBWgU2Eg)<br>**[Must've Been The Wind 💀](https://www.youtube.com/shorts/BIBzBWgU2Eg)** | 20.2 s, 9 cuts. The music sat ~20 dB under the voice; isolating the added audio layer found it. |
| [![DrGreedy Strikes Again 💀](https://i.ytimg.com/vi/fw-PNE2qZko/oardefault.jpg)](https://www.youtube.com/shorts/fw-PNE2qZko)<br>**[DrGreedy Strikes Again 💀](https://www.youtube.com/shorts/fw-PNE2qZko)** | 70.2 s, 47 cuts from a 228 s raw. The reference's static punch-ins and two unlabelled fast-forwards were found frame by frame; 4 music beds. |

The worked example in [`examples/build_flagged.py`](examples/build_flagged.py) is
[Bro's Friend Got Flagged 💀](https://www.youtube.com/shorts/wuGjTDsH2B0). More on
[the channel](https://www.youtube.com/@Drdihreal/shorts).

---

## Requirements

- Windows with **CapCut desktop 9.x** (it writes CapCut's project files directly)
- ffmpeg + ffprobe, Node.js, Python 3.10+
- Python packages: `pip install -r requirements.txt` (numpy, faster-whisper, shazamio, yt-dlp, yt-dlp-ejs)
- An AI coding agent: Claude Code, Codex, OpenCode or Antigravity

## Install

One folder works in every agent: they all read the same Agent Skills format (`SKILL.md` with `name` and
`description`), and every script finds its own folder and reads your settings from `~/.capcut-agent/`, so nothing
depends on where the skill lives. Clone it into your agent's skills folder (keep the name `capcut-agent`):

| Agent | Project folder | Global folder |
|---|---|---|
| Claude Code | `.claude/skills/capcut-agent/` | `~/.claude/skills/capcut-agent/` |
| Codex | `.agents/skills/capcut-agent/` | `~/.agents/skills/capcut-agent/` |
| OpenCode | `.opencode/skills/capcut-agent/` (also reads `.claude/skills/`, `.agents/skills/`) | `~/.config/opencode/skills/capcut-agent/` |
| Antigravity | `.agents/skills/capcut-agent/` | `~/.gemini/config/skills/capcut-agent/` |

```bash
git clone https://github.com/Emp021/capcut-agent.git ~/.claude/skills/capcut-agent   # or your agent's folder above
cd ~/.claude/skills/capcut-agent
pip install -r requirements.txt
python scripts/settings.py --init      # writes ~/.capcut-agent/config.json
```

Edit `~/.capcut-agent/config.json`:

```json
{
  "draft_name": "My Edits",
  "media_library": "D:/Editing/library",
  "jobs_dir": "C:/Users/you/Videos/capcut-agent-jobs"
}
```

- `draft_name`: the one CapCut project the agent is allowed to edit (create an empty one for it)
- `media_library`: your music, SFX and overlays
- optional: `ffmpeg_dir`, `python`, `node`, `capcut_drafts_dir`, `checkpoints_dir` (environment variables work too, see `scripts/settings.py`)

Run `python scripts/settings.py` to see what the scripts will use. Then ask your agent for an edit (Codex:
`$capcut-agent`; restart the agent if a new skill doesn't appear). The optional capcut MCP server works in any agent
that supports MCP.

**First save on your CapCut version:** let the agent make a tiny change, open CapCut, check it, close it. Keep CapCut
closed whenever the agent saves.

## What's tested

- **Tested end to end:** mode 1 on vertical gameplay-stream Shorts in Claude Code (every edit above), CapCut 9.8-9.9.
- **Should work, not yet tried:** other formats (16:9, podcasts, vlogs), since the builder follows your project's own
  canvas; Codex, OpenCode and Antigravity, which load the same folder.
- **Experimental:** mode 2 (raw footage only).

## Repo layout

```
SKILL.md                   the workflow the agent follows: modes, rules, tools, step-by-step, example style, review log
scripts/capdraft.py        the CapCut project builder
scripts/settings.py        per-user paths (config.json / env vars)
scripts/*.py               cut mapping, audio separation, music/SFX search, picture matching, layout, verification
examples/build_flagged.py  a complete, reviewed build script to copy per job
examples/preview_layout.py composite a layout preview before saving
styles/style_bank.json     starter caption / title / label / flash styles (the example channel's look)
assets/                    red and green flash overlays
```

## Safety

- Edits only the project named in your config; never creates or duplicates projects.
- Backs up the project before every save to `~/.capcut-agent/checkpoints/` (restore = copy back with CapCut closed).
- Refuses to save while CapCut is running, or if the build would contain missing media.
- Never exports or uploads unless you ask.

## Rights

Only edit footage you have the right to use: your own, or creators who allow clipping. Match a reference's timing and
style; don't re-upload the reference. Music downloaded from YouTube can get Content ID claims; the skill logs every
download's source in your library's `_downloads_manifest.json`, and `fetch_audio.py` searches openly licensed audio
(Openverse) instead.

## Contributing

Issues and pull requests are welcome, especially: other CapCut versions, macOS project paths, CapCut crop/mask/filter
fields, new style-bank roles, and reports from formats other than vertical Shorts.

## License

[MIT](LICENSE). CapCut is a trademark of its owner; this project is not affiliated with or endorsed by CapCut or ByteDance.
