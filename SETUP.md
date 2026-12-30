# capcut-agent: complete setup guide

Plan on about half an hour. Most of it is downloads.

## 1. What you need

| | Tested | Notes |
|---|---|---|
| Windows 10 or 11 | Windows 10 Home | The skill writes CapCut's Windows project files. macOS is not supported yet. |
| CapCut desktop 9.x | 9.8 and 9.9 | |
| A coding agent | Claude Code (tested), Codex, OpenCode or Antigravity | |
| Python | 3.11 | 3.10 or newer. |
| ffmpeg + ffprobe | 7 or newer | Older versions cannot draw the previews. |
| Node.js | 20 or newer | Only used by the YouTube downloader. |
| Windows text recognition | your display language | Part of Windows; reads the on-screen chat for the slur check. |
| Computer | 4 processor cores | A few GB of free disk space. No graphics card needed. |

Everything runs on your computer. Only the downloads and the song search (Shazam) go online.

## 2. Install the tools

- **Python:** from python.org, tick "Add python.exe to PATH". If typing `python` opens the Microsoft Store, switch the alias off in
  Settings > Apps > Advanced app settings > App execution aliases.
- **ffmpeg:** a Windows build (for example from gyan.dev). Unzip it and add its `bin` folder to PATH.
- **Node.js:** the LTS from nodejs.org.

## 3. Install the skill

Put the whole `capcut-agent` folder into your agent's skills folder and keep the name:

| Agent | Project folder (this project only) | Global folder (all projects) |
|---|---|---|
| Claude Code | `.claude/skills/capcut-agent/` | `~/.claude/skills/capcut-agent/` |
| Codex | `.agents/skills/capcut-agent/` | `~/.agents/skills/capcut-agent/` |
| OpenCode | `.opencode/skills/capcut-agent/` (also reads `.claude/skills/` and `.agents/skills/`) | `~/.config/opencode/skills/capcut-agent/` |
| Antigravity | `.agents/skills/capcut-agent/` | `~/.gemini/config/skills/capcut-agent/` |

Then, in that folder:

```powershell
python -m pip install -r requirements.txt
python scripts\settings.py --init
```

faster-whisper downloads its speech model (~500 MB) the first time it is used.

## 4. Fill in your settings

Open `C:\Users\<you>\.capcut-agent\config.json`:

```json
{
  "draft_name": "My Edits",
  "media_library": "D:/Editing/library",
  "jobs_dir": "D:/Editing/jobs",
  "vocabulary": "names and special words in your videos",
  "language": "en",
  "channel": "https://www.youtube.com/@the-streamer-you-clip",
  "my_channel": "https://www.youtube.com/@your-channel",
  "exports": "C:/Users/<you>/Desktop",
  "hashtags": "#gaming #shorts",
  "credit": "Clip from the stream of ...",
  "zooms": true
}
```

- `draft_name`: the ONE CapCut project the agent may edit. Create an empty one in CapCut and use its exact name.
- `media_library`: one folder with your music and sound effects. Put the files directly in it: subfolders are not read.
  Clear file names help, the skill finds files by name.
- `jobs_dir`: downloaded clips go here. **Keep them:** your CapCut project points at these files.
- `channel`, `my_channel`, `exports`, `hashtags`, `credit`: optional, for finding new streams and preparing uploads.
- `channels`: optional, for clips you make for ANOTHER channel: `{"clips": {"project": "clips", "hashtags": "#uefn", "credit": "", "paid": "#ad"}}`. Make that CapCut project once yourself; put a file
  `channel.txt` with the word `clips` into a job folder before the first command. The job then has its own project, its own learned style and its own upload text.
- `zooms`: `false` if you never want punch-ins and slow zooms copied from a reference.
- Only if they are not on PATH: `ffmpeg_dir`, `python`, `node`.

This file stays on your computer; never share it.

## 5. Check everything

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_check.ps1
```

Every line should say OK. An empty media library is only a note, but songs and effects can then only be named, not added.

## 6. Your first edit

Restart your agent and say:

> Rebuild this edit in my CapCut project: (link to the edited video). The raw is (link) from 1:02:10 to 1:04:30.

Or without any reference:

> Find the best clip in this stream: (link). Then make a Short from it and open on the payoff.

1. The agent downloads the footage, analyses it and shows you a preview (side by side with the reference if there is one).
2. You close CapCut; the agent saves.
3. You open CapCut, look, and fix what you don't like. The font and animation names in the starter style must exist in your CapCut: if a
   text looks plain, apply the style you want once, and the agent can learn it.
4. **Leave the video on the timeline.** Next time the agent reads your fixes, then clears the timeline itself.

**On a new CapCut version**, let the agent make one tiny change first and check it in CapCut.

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| "CapCut is running" | Close CapCut completely, then let the agent save again. |
| "No CapCut draft set" | Fill in `draft_name` (step 4). |
| The timeline is black or shows the old video | Close CapCut without editing and tell the agent. Every save has a backup in `~/.capcut-agent/checkpoints/`. |
| "SHAZAM NOT FINISHED" | Shazam limits how often you may ask. Run the job again later; it keeps what it has. |
| "YouTube wants a break from this connection" | YouTube got too many questions. The skill stops by itself for six hours; wait. It does not work around this. |
| "NOT SAVED, still open" | The slur check wants you to hear a place: open `work/LISTEN.html` in the job folder and tell the agent "fine" or "cut it". |
| The compound clip opens empty | Close CapCut without changing anything and let the agent save again with `--flat`; please report it. |
| A download asks for a login | The agent asks before it uses your browser's cookies. |
| A name is spelled wrong in the captions | Tell the agent once; it remembers names. |
| Something else | [references/problems.md](references/problems.md) |

## 8. Licences and your responsibilities

- The skill's own files are MIT ([LICENSE](LICENSE)). ffmpeg, faster-whisper, shazamio, yt-dlp and yt-dlp-ejs are installed separately under
  their own terms. CapCut's fonts, animations and caption templates are not included; they come from your own CapCut.
- You are responsible for the rights to the footage, music and effects in your videos. Reference videos are for private analysis only.
