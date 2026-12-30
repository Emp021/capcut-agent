# capcut-agent

**Let your AI coding agent edit videos in CapCut.**

capcut-agent is a skill for **Claude Code, Codex, OpenCode and Antigravity** that edits video inside your own CapCut
desktop project. It finds the moment in a stream, cuts, captions, adds text, flashes, music and sound effects, and
saves everything straight into the CapCut project file. You open CapCut and review, tweak or export. No mouse or keyboard automation, and a
backup before every save.

## 🆕 What's new in version 3 (27 December 2026)

**3.4.1 (30 December):** a quietly recorded streamer is raised to the usual loudness by itself. [All changes](CHANGELOG.md)

**3.4 (30 December):** the slur lock has no holes any more, one full-size picture per piece shows a blurred face before you do, other layouts, drawn jokes, and clips for a second channel. [All changes](CHANGELOG.md)

**It no longer needs somebody else's edit to copy.** Give it a stream, and it finds the moment, writes the cut and opens on the best second.

- **Finds the clips in a stream.** It reads what viewers replayed, laughed at and wrote in chat, and lists 30 places with their words.
- **Makes its own cut.** Every spoken line gets a number, the agent picks and orders them like a script, and the cuts fall between words.
- **Payoff first.** The Short opens with about two seconds of its best moment, then goes back and tells the story.
- **Stops slurs before they reach CapCut.** YouTube leaves them out of its captions without a mark. The skill finds speech that nobody wrote down,
  asks you to listen, and refuses to save while something is open.
- **Copies your style by itself.** Change a font, a colour, a position or a volume in CapCut once, and the next edit starts with it.
- **One compound clip, ready for CapCut's enhance.** No more wrapping by hand.
- **Better captions, faster.** YouTube's own captions checked against speech recognition, player names remembered, text ready to check.
- **Knows what a sound is.** Game noise, a note of the music or a real effect; unknown effects are kept until you name them.
- **Upload check and results.** Is this the right export, is the bitrate high enough, and afterwards: what held a Short back?

**New in 3.3: nothing is forgotten, nothing broken is saved.** Every edit answers a short review of all parts of the skill (story, hook, payoff first, flashes, funny sounds, labels), and `build.py --save` refuses while an answer is missing or
a point of the strict check is neither repaired nor explained. The last export is checked by itself before the next edit, and each Short finds its own results.

**New in 3.2:** a good clip for every day, also without a new stream. Good spares go into a stock, older streams refill it, and your own channel's results
decide which kind comes first. Black seconds at the start of a download are now caught.

**New in 3.1:** it picks one best clip like an editor, with the cut written out first, instead of listing five. It also warns when the first
sentence is weak.

Full list and how to update: **[CHANGELOG.md](CHANGELOG.md)**. New here? Start with **[SETUP.md](SETUP.md)**.

### Before and after

Left: the raw stream. Right: the same second in the finished Short, exported from CapCut. The agent did the cuts, captions, headline, labels,
flashes, sounds and music; a person reviewed each one in CapCut before it went online. These three follow a reference edit; the own cut below does not.

<img src="showcase/version-3/before-after-farex.gif" width="720" alt="Left: raw stream. Right: the finished vertical Short with headline, captions and a red flash when he dies">

<img src="showcase/version-3/before-after-bob.gif" width="720" alt="Left: raw stream. Right: the finished Short with captions and a red flash">

<img src="showcase/version-3/before-after-bakery.gif" width="720" alt="Left: raw stream. Right: the finished Short with the label Shot By Santa typed in as he is shot">

### Our own cut: 111 seconds of stream, 30 seconds of Short

No reference video here. The agent read the spoken lines, chose nine pieces and put the payoff in front:

<img src="showcase/version-3/own-cut.png" width="820" alt="Nine pieces of a 111 second stream part and where they land in the 30 second Short; the payoff comes first">

How it opens (the skill's preview drawing, so its fonts look simpler than in CapCut):

<img src="showcase/version-3/own-cut.gif" width="290" alt="The Short opens on the death, then shows One Minute Earlier and the bakery">

In CapCut the owner kept 66 of its 67 items and only moved the headline a little.

**A second own cut, before and after.** The agent also picked this clip itself, from its stock. Left: the raw stream. Right: the same seconds in the
finished Short, exported from CapCut:

<img src="showcase/version-3/before-after-wrong-guy.gif" width="720" alt="Left: raw stream. Right: the finished Short with headline and captions, and a red flash when the base blows up">

The owner kept 91 of its 94 items. The other three were texts that broke onto two lines; version 3.2.1 fixes that.

### Version by version

| | Version 1 | Version 2 | Version 3 |
|---|---|---|---|
| Needs a finished edit to copy | yes (without one: experimental) | yes (without one: experimental) | **no**, a stream is enough |
| Clips a person had really picked, found in the stream (12 clips) | - | - | 11 in a list of 30 (chance: 4) |
| Captions starting more than 0.25 s off (134 approved captions, 4 Shorts) | not measured | 27 | **6**, five of them no words of the stream |
| A slur in a clip | no check | no check | found in the one real case we had, saving refused |
| Mistakes planted in an own cut (holes, half words, late sound ...) | - | - | 7 of 7 found |
| Your style changes (14 made on a copy of an edit) | read by hand | written down | **all 67 items of the rebuilt edit matched** |
| Webcam + gameplay as a compound clip | by hand | by hand | done, HD enhance worked on it |

<details><summary>What version 2 brought</summary>

**The same moment, version 1 and version 2.** The original edit has a red flash and a boom here. Version 1 took the red for players in the
game and left both out, and that is how the Short was published. Version 2 found them by itself (slowed down):

<img src="showcase/version-2/missed-flash.gif" width="480" alt="Left, version 1: no flash. Right, version 2: a red flash over the same moment">

<sub>Left: the published Short. Right: version 2's preview drawing, so its fonts look simpler than in CapCut.</sub>

**Measured on real edits:**

| | Version 1 | Version 2 |
|---|---|---|
| Cut position against the real sound change | up to 67 ms early (1 edit) | typically within 10 ms, worst 35 ms (23 cuts, 3 edits) |
| Mistakes planted in a finished edit (wrong clip, shifted sound, missing boom) | - | 3 of 3 found |
| Old video still on the timeline as a compound clip | could turn the new edit black | removed; saved files checked |
| What you changed in the last edit | read by hand | found and written down by itself |
| Analysing a 20-26 s Short (4-core PC, without downloads) | many separate steps | one command, 2.5-4 minutes |

**What the strict check tells you** (shortened, real output):

```
  start   end    picture (game/face, late by)    sound (match, late by)
   8.90  10.20   0.98 / 0.98    +33 ms          1.00   +9 ms       ok
  10.20  20.23   0.96 / 0.98    +33 ms          0.83   -7 ms       ok
added sounds
   0.00  20.23  Chopin Nocturne Op. 9 No. 2              match 0.41, -9 ms
  17.80   1.13  vine-boom                                match 0.93, -4 ms

ALL MATCH
```

</details>

---

## Ways to use it

### 1. Mimic an edit: give it a finished video and the raw footage

Show it an edit you like, and the footage it was cut from. It rebuilds that edit on the raw, in your project:

- **exact cuts**, punch-ins and slow zooms, found by matching the edit's sound and picture against the raw;
- **captions** timed to every word;
- **text, labels, flashes and zooms** at the same moments and in the same style;
- **music and sound effects**: it strips the raw's own audio out of the edit to hear only what was added, then finds
  those tracks in your library (or names them with Shazam);
- **a side-by-side preview and a strict check** before anything reaches CapCut.

```
"Rebuild this edit in my CapCut project: <edited video URL>. The raw is <video URL> from 1:02:10 to 1:04:30."
```

### 2. Our own cut: give it only a stream or raw footage

It finds the moments (or takes yours), writes every spoken line into a numbered plan, chooses and orders the lines, and builds the Short with
its own headline, captions, labels, flashes, sounds and music. You see a preview before anything touches your project.

```
"Find the best clip in this stream: <stream URL>."
"No new stream today: what is the best clip in stock? Prepare it, but don't save it yet."
"Make a Short from this stream: <stream URL> from 2:21:40 to 2:22:50. Open on the payoff."
```

### 3. Teach it your style

Fix its edit in CapCut and leave it on the timeline. Next time it reads what you changed, item by item, takes your places, sizes, fonts, colours,
flashes and volumes as the new starting point, and then clears the timeline itself. One moved caption stays an exception; a change to most of them
becomes your style.

Best tested on vertical gameplay-stream Shorts. Other footage and formats are possible but untried: see [What's tested](#whats-tested).

---

## Made with this skill

**Made with version 2** (rebuilt from a reference edit, reviewed in CapCut):

| Edit | What the skill did |
|:---:|---|
| [![Farex Fell Off](https://i.ytimg.com/vi/qfQWdHH0zC0/oardefault.jpg)](https://www.youtube.com/shorts/qfQWdHH0zC0)<br>**[Farex Fell Off 😂](https://www.youtube.com/shorts/qfQWdHH0zC0)** | 25.0 s, 5 pieces, two songs found, red flash and boom on the death. **37 of 38 items kept in review.** |
| [![The Bob Incident](https://i.ytimg.com/vi/naD9al8nM7A/oardefault.jpg)](https://www.youtube.com/shorts/naD9al8nM7A)<br>**[The Bob Incident 💀](https://www.youtube.com/shorts/naD9al8nM7A)** | 39.7 s, 8 pieces. The owner moved and resized all captions in review; since version 3 the skill takes over such a change by itself. |
| [![Donut Is Evil For That](https://i.ytimg.com/vi/prdZA3UiOCg/oardefault.jpg)](https://www.youtube.com/shorts/prdZA3UiOCg)<br>**[Donut Is Evil For That 💀](https://www.youtube.com/shorts/prdZA3UiOCg)** | 19.8 s, 7 pieces, 3 flashes with their booms. **45 of 49 items kept in review.** |

**Made with version 1:**

We use capcut-agent to make gameplay-stream Shorts for the [Dr Dih](https://www.youtube.com/@Drdihreal) channel. The
five below were made in mode 1, each from a reference edit and the matching moment of a stream, then reviewed in CapCut. The
notes are from the build reports. The starter style in `styles/` is this channel's look; replace it with your own.

| Edit | What the skill did |
|:---:|---|
| [![That's Why He's The Owner 💀](https://i.ytimg.com/vi/dDcoi9HwP2g/oardefault.jpg)](https://www.youtube.com/shorts/dDcoi9HwP2g)<br>**[That's Why He's The Owner 💀](https://www.youtube.com/shorts/dDcoi9HwP2g)** | 34.0 s, 13 cuts. A teleport the audio couldn't place was found by picture matching; 5 labels, 3 flashes, music bed matched from the library. **Kept as built.** |
| [![We Officially Lost Him 💀](https://i.ytimg.com/vi/SssFSzKm9-o/oardefault.jpg)](https://www.youtube.com/shorts/SssFSzKm9-o)<br>**[We Officially Lost Him 💀](https://www.youtube.com/shorts/SssFSzKm9-o)** | 37.6 s from two raw slices, handover found to the frame; black-and-white switch on frame 27.97 like the reference. **Kept as built.** |
| [![Dr Donut Learns Japanese 💀](https://i.ytimg.com/vi/Q3evv5iWU3Q/oardefault.jpg)](https://www.youtube.com/shorts/Q3evv5iWU3Q)<br>**[Dr Donut Learns Japanese 💀](https://www.youtube.com/shorts/Q3evv5iWU3Q)** | 21.4 s, 10 cuts. Zoom onto the quiz box, red *FAIL* / green *CORRECT* labels with flashes, a quiet piano bed identified after loudness-normalising. The fix in review: buzzers → vine-booms. |
| [![Must've Been The Wind 💀](https://i.ytimg.com/vi/BIBzBWgU2Eg/oardefault.jpg)](https://www.youtube.com/shorts/BIBzBWgU2Eg)<br>**[Must've Been The Wind 💀](https://www.youtube.com/shorts/BIBzBWgU2Eg)** | 20.2 s, 9 cuts. The music sat ~20 dB under the voice; isolating the added audio layer found it. |
| [![DrGreedy Strikes Again 💀](https://i.ytimg.com/vi/fw-PNE2qZko/oardefault.jpg)](https://www.youtube.com/shorts/fw-PNE2qZko)<br>**[DrGreedy Strikes Again 💀](https://www.youtube.com/shorts/fw-PNE2qZko)** | 70.2 s, 47 cuts from a 228 s raw. The reference's static punch-ins and two unlabelled fast-forwards were found frame by frame; 4 music beds. |

Worked examples: [`examples/build_own_cut.py`](examples/build_own_cut.py) (the own cut above, version 3),
[`examples/build_mustve.py`](examples/build_mustve.py) (Must've Been The Wind, version 2) and
[`examples/build_flagged.py`](examples/build_flagged.py) ([Bro's Friend Got Flagged 💀](https://www.youtube.com/shorts/wuGjTDsH2B0), version 1).
More on [the channel](https://www.youtube.com/@Drdihreal/shorts).

---

## Requirements

- Windows with **CapCut desktop 9.x** (it writes CapCut's project files directly)
- ffmpeg + ffprobe 7 or newer, Node.js, Python 3.10+
- Python packages: `pip install -r requirements.txt` (numpy, pillow, faster-whisper, shazamio, yt-dlp)
- An AI coding agent: Claude Code, Codex, OpenCode or Antigravity

## Install

**[SETUP.md](SETUP.md) has the complete step-by-step guide.** `scripts/setup_check.ps1` checks the install. The short version:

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
- `media_library`: your music and sound effects, all directly in this folder (subfolders are not read)
- optional: `ffmpeg_dir`, `python`, `node`, `capcut_drafts_dir`, `checkpoints_dir` (environment variables work too, see `scripts/settings.py`)
- also useful: `vocabulary` (names and special words, for better captions) and `language`
- for clips from a channel: `channel` (whose streams you clip), `my_channel`, `exports`, `hashtags`, `credit`; `zooms`: `false` for none

Run `python scripts/settings.py` to see what the scripts will use. Then ask your agent for an edit. **In Codex, start with
`$capcut-agent`:** newer versions (0.176 and up) show the agent only skill names. Restart the agent if a new skill doesn't appear.

**First save on your CapCut version:** let the agent make a tiny change, open CapCut, check it, close it. Keep CapCut
closed whenever the agent saves.

## What's tested

- **Version 3:** in Claude Code on Windows with CapCut 9.9. One own cut was made from start to finish, saved as a compound clip, opened, enhanced and
  approved in CapCut. The other new parts were tested on earlier edits and on copies of a real project. A second own cut went
  from a stream link to the saved project with 3.2. **Not yet tested:** uploading.
- **The clip stock** was filled from six older streams of one channel: 9 clips passed. That its choices do better is not proven yet.
- **The clip finder** was tested on eight streams of one channel. Without the most-replayed curve (new streams) it leans on captions and chat only.
- **The slur check** was tested on one real case. It can miss words under loud noise and tiny chat: listen to your video before you publish it.
- **Version 2:** four Shorts made with it are online. **Version 1:** the older showcase, CapCut 9.8-9.9.
- **The automatic style (`kit.py`)** and the cut finder are made for landscape footage turned into a vertical video, webcam on top and gameplay
  below. Other formats (16:9 results, podcasts, vlogs) need a build on `capdraft.py` and have not been tried.
- **Codex, OpenCode and Antigravity** load the same folder; no full edit has been made in them yet.
- **Zooms** are pre-rendered clips; keyframes written by the skill did not work in CapCut. Set `"zooms": false` to leave them out.

## Repo layout

```
SKILL.md                    what the agent follows: modes, rules, step by step, example style
SETUP.md                    complete setup guide           CHANGELOG.md   what changed in each version
references/problems.md      everything that went wrong once, and the fix
references/upload.md        before and after an upload
scripts/job.py              the whole analysis in one command
scripts/findcuts.py, words.py, looks.py, sounds.py    cuts, words, flashes, songs and effects
scripts/kit.py, capdraft.py the style as functions; the CapCut project builder
scripts/preview.py, verify_saved.py    side-by-side preview; strict check
scripts/learn.py, mystyle.py   what you changed; your newest style for the next edit
scripts/moments.py, streams.py the best places of a stream; is there a new one?
scripts/stock.py            clips kept ready for days without a stream; what does well on your channel
scripts/owncut.py, selfcheck.py   our own cut from numbered lines; strict check without a reference
scripts/risk.py             slurs and risky words, the gate before saving
scripts/compound.py, sfxbank.py, names.py   compound clip; unknown sounds; player names
scripts/publish.py, results.py   checks the export, writes the upload text; what held a Short back
scripts/settings.py         your paths (config.json / environment variables)
scripts/setup_check.ps1     checks the install
examples/                   a blank build file, an own cut, a version 2 edit, a build without kit.py, a layout preview
styles/style_bank.json      starter caption / title / label / flash styles (the example channel's look)
assets/                     red and green flash overlays
```

## Safety

- Edits only the project named in your config; never creates or duplicates projects.
- Backs up the project before every save to `~/.capcut-agent/checkpoints/` (restore = copy back with CapCut closed).
- Before it clears the timeline it writes down your changes; if it can't read them, it stops and leaves the project as it was.
- Refuses to save while CapCut is running, or if the build would contain missing media. Reads the saved files back afterwards.
- Refuses to save while a slur or an unheard place is open.
- Asks YouTube as little as possible and stops for six hours when it asks for a break; it never works around such a stop.
- Never exports or uploads unless you ask.

## Rights

Only edit footage you have the right to use: your own, or creators who allow clipping. A reference is there to learn
a style; don't re-upload it. Clips without a contribution of your own can lose monetization on YouTube. Music downloaded from YouTube can get Content ID claims; the skill logs every
download's source in your library's `_downloads_manifest.json`, and `fetch_audio.py` searches openly licensed audio
(Openverse) instead.

## Contributing

Issues and pull requests are welcome, especially: other CapCut versions, macOS project paths, CapCut crop/mask/filter
fields, new style-bank roles, and reports from formats other than vertical Shorts.

## License

[MIT](LICENSE). CapCut is a trademark of its owner; this project is not affiliated with or endorsed by CapCut or ByteDance.
