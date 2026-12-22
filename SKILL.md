---
name: capcut-agent
description: Lets a coding agent edit videos in the user's own CapCut desktop project (CapCut 9.x, Windows) by writing CapCut's draft files directly, with zero mouse/keyboard control. Three ways - (1) mimic an edit: given a finished edited video and its raw footage, rebuild that edit (cuts, captions, text overlays, flashes, zooms, music and SFX) and check it against the original; (2) edit on its own: given only raw footage, choose the moment, cuts, text, sound and music itself; (3) learn: read the user's corrections in CapCut and keep their styles. Use for any CapCut edit, matching an edit from a reference, editing raw footage alone, a caption/audio fix, or learning from the user's changes.
---

# capcut-agent

You edit video **inside the user's own CapCut project**: you never touch the CapCut window, you write its draft files, and the
user opens CapCut afterwards to review, tweak and export. Everything else runs locally (ffmpeg, faster-whisper, numpy).
**The user's latest reviewed timeline beats everything in this file.** Before every edit read `<jobs_dir>/_corrections/LOG.md`
(what they changed last time). When something breaks: [problems.md](references/problems.md). New computer: [SETUP.md](SETUP.md).

| The user gives | Mode | Section |
|---|---|---|
| a finished edited video (link or file) + its raw footage | **Mimic an edit** | Workflow A |
| only raw footage | **Edit on its own** (experimental) | Workflow B |
| their corrections in CapCut | **Learn** | happens by itself in step 6; details in "Learning" |

`SKILL` = the folder this file is in. Run every script with the Python from the settings: `python -X utf8 SKILL/scripts/<script>.py`.

## Hard rules
1. **One project only:** the draft named in the settings. Never create, clone or duplicate a project. Never regenerate captions or
   re-import media the user placed (it can cost them CapCut credits).
2. **Zero cursor:** only the local scripts (and a capcut MCP server if the user has one). Never drive the CapCut window.
3. **CapCut must be closed before saving.** If it runs, ask the user to close it. Never pass `force=True` on your own.
4. **1.0x speed.** Speed up only a stretch the reference visibly fast-forwards (measure the rate, mute it).
5. **Don't overcut.** Keep short replies, reactions and the full punchline.
6. **No export, no upload** unless the user asks.
7. **Never mute a voice on your own.** Say what you noticed and leave it on.
8. **Honest report.** Say what was not checked: CapCut's own fonts, animations and effects are never visible to the tools. "Not found"
   is not "not there": say when a song search was cut short.
9. **Respect rights.** Edit only footage the user may use. Match a reference's timing and style, never re-upload or publish the
   reference. Music from YouTube can draw a Content ID claim: say so, prefer the user's library or `fetch_audio.py` (Openverse).

## Workflow A: mimic an edit (reference + raw)
The user gives the reference (link or file) and the raw footage it was cut from (link + start/end time, or files). Ask only if a link
fails (a login is needed: ask before `--cookies`) or the moment is not in the raw part.

1. **Analyse, one command:** `scripts/job.py "<title>" --ref URL --stream URL --start T --end T`. With files: put them in the job folder
   as `reference.mp4` and `raw_1.mp4` and leave the links out. It downloads, checks and repairs the files, then finds cuts, words,
   flashes, songs and effects. Every step has a time limit; run the same command again to resume. Read `work/REPORT.md` and look at
   every `work/sheet_*.jpg`.
2. **Settle the doubts it lists.** `LOOK AT` / `flag`: look at those frames in reference and raw. Words marked `??`: trust the
   reference's on-screen words, then the meaning. Songs and effects: "sure" goes in; "check" only with a flash, cut or label on that
   frame; "weak" stays out; an **unexplained loud hit** is reported, never silently dropped. "SHAZAM NOT FINISHED": run again later
   before saying there is no music.
3. **Missing song or effect:** `scripts/fetch_track.py "<title> - <artist>" --added work/added.wav` tries several uploads (also slowed / sped up)
   and keeps only one that really matches. Then `job.py "<title>" --redo sounds`. Nothing matches: use a library song that fits, say so. Openly licensed
   sounds: `fetch_audio.py --requests list.json`, a list like `[{"name": "whoosh", "query": "whoosh", "kind": "sfx"}]`; name CC BY credits in the report.
4. **Build:** fill in the decisions in the job folder's `build.py` (job.py puts it there; finished example:
   [build_mustve.py](examples/build_mustve.py)). Running it draws `work/preview.mp4` (reference left, edit right) and runs the strict
   check. CapCut is not touched.
5. **Look and fix:** look at preview frames at every cut, label and flash. The strict check wants picture AND sound of every slice right,
   within 1.5 frames. Explain or fix each line under NEEDS A LOOK.
6. **Save:** CapCut closed, then `build.py --save`. **The old video may still be on the timeline: the user does not clear it, you do, in
   this order:** read their changes to it into `_corrections/LOG.md`, make a checkpoint, remove everything (compound clips too), write the
   new video, read the files back. The build does all of this and stops, with the project untouched, if the changes cannot be read. Wait
   for "checked on disk: ... hold only the new video", then run `scripts/verify_saved.py project <reference> --work <job>/work`.
7. **Report** in plain words: length, what differs from the reference on purpose, stand-in music, doubtful words, what could not be
   checked. Ask the user to open CapCut and review.

**What kit.py covers:** landscape raw footage turned into a vertical 1080x1920 video with a webcam on top and gameplay below. For another canvas or layout, use the same
analysis, then build on `capdraft.py` directly (see [build_flagged.py](examples/build_flagged.py)); measure a new layout with `reg.py`.

## Workflow B: edit on its own (raw only, experimental)
Ask the target format first if it isn't obvious (a vertical Short, a 16:9 video, a length). Same hard rules.

1. **Read the raw:** `media_tools.py transcribe`, `silences`, `loud`, `cuts`, and `sheet` at 2 fps; look at every sheet.
2. **Find the story:** ONE moment that works without context: a hook in the first 1-2 s, the setup, the escalation, the payoff.
   Shorts: 20-45 s. Skip moments that need earlier context.
3. **Cut it:** remove dead air, false starts and off-topic talk; keep whole exchanges, reactions and the punchline. Tighter in the first
   3 s. End on the reaction, no outro. Result: your own `CUTS` = (timeline_start, timeline_end, raw_offset).
4. **Write the text:** a short title, captions from the transcript (fix names and numbers from the sheets), labels only where a viewer
   would miss something.
5. **Emphasis** (flashes, zooms, effects) only on the big beats, on the stressed word.
6. **Score it** from the user's library: one bed for the setup, a switch at the turn. Never double music already in the raw.
7. **Show the plan first** (title, cut list with each line said, labels, flashes, music) and wait for the user's OK. Then build on
   `capdraft.py` like `examples/build_flagged.py`, and say in the report that every choice was yours, not matched to a reference.

## Learning
- `learn.py` compares the timeline you saved last with the one in the project now, compound clips opened, item by item: deleted,
  added, moved, resized, louder or quieter. It runs by itself before the timeline is emptied and writes `<jobs_dir>/_corrections/LOG.md`.
- A change the user made in two edits is a rule: write it down (in their copy of this file, "The user's own rules").
- If they restyled a text or flash, run `capdraft.harvest()` before saving: it stores their styles in `~/.capcut-agent/style_bank.json`,
  which then wins over the starter bank.
- If the user already emptied the timeline, their changes cannot be read. Offer to compare an export instead:
  `findcuts.py <export> <raw> --out <folder>`. Volumes cannot be read back from an export.

## Building blocks
- **Every pattern comes from `styles/`, never from a clip on the timeline.** Copying the user's compound clip once put the whole old video
  inside every new clip, and the timeline opened black.
- **Punch-ins and slow zooms** are measured in the reference and pre-rendered as a clip that follows them.
- **Not confirmed in CapCut:** keyframes (`Draft.zoom_keys()` is experimental), crop, masks, filters. Use one only as a test the user
  knows about, with the pre-rendered version ready. Black-and-white or tinted parts: pre-render a copy with ffmpeg.
- Fonts and animations in the starter bank come from CapCut's own effect cache. If one is missing on this PC, have the user apply it once
  in CapCut, then run `harvest()`.
- **First save on a new CapCut version:** save one tiny change, let the user open CapCut and confirm it, then build.

## Example style preset: gameplay-stream Shorts
One reviewed channel's look, held in `kit.py` and `styles/style_bank.json`. Use it, adapt it, or replace it with the user's own.
- **Picture:** 1080x1920, 30 fps, webcam on top (~38 %), gameplay below. Webcam layer scale 4.25, x 3.2472, y -0.3458, carries the sound;
  gameplay layer scale 2.15, x 0, y -0.3182, volume 0 (for a raw with the webcam in the top left corner).
- **Headline**, whole video, on the seam: Title Case, one or two keywords in red, yellow or orange, ends " 💀"; y 0.300-0.308, scale 0.696
  (long titles 0.64, never wrapped).
- **Captions:** at most 4 words, new caption at punctuation, y -0.701, scale 0.730. Exactly what is said; leave out a line only the
  reference's half-visible words support.
- **Annotation** (*Describes The Moment*, one coloured keyword): Type 1 in, held at least 1.3 s, y -0.26 to -0.36, **a typing sound on the
  same frame**. Game commands as the real command. **Event label** (*Leaves Call*): starts on its sound, Fade Out, no flash.
  **Sound label** (*Teleport*, *Bonk*): no animation, same frame as its sound. Never two labels back to back.
- **Flashes:** red alpha 0.50, 0.367 s, fades out. **Every flash has a sound on the same frame, and no boom or sting without a flash.** On the
  stressed word. Suspicious beat = suspense sting; fail or punchline = vine-boom; "seems legit" = green + a "correct" chime.
- **Music** from 0.0 to the end, no silence; where the reference has a gap, let the song run on or use one that fits.
- **Levels:** `gain` from sounds.json where a song is "sure"; else beds 0.11-0.16, vine-boom 0.38, suspense 0.35, typing 1.33, pop 0.40,
  bonk and "correct" 1.0, teleport 0.50, leave-call 0.70. Effects start on their hit (the kit trims the lead-in).
- Longer than 40 s prints a note: shorter edits did better on this channel. A hint, not a rule.

## Tools (`scripts/`)
| Script | What it does |
|---|---|
| `job.py` | everything up to the build in one command; resumes |
| `fetch_clips.py`, `fetch_track.py`, `fetch_audio.py` | download + check + repair the clips; find the right upload of a song; openly licensed audio |
| `findcuts.py` | the cut map from sound AND picture, with zooms |
| `words.py` | exact words on the timeline, heard twice (raw voice and reference) |
| `looks.py` | contact sheets and screen flashes |
| `sounds.py` | takes the raw's own sound out, finds the songs, takes them out, then finds the effects |
| `kit.py`, `capdraft.py` | the style as functions; the CapCut file writer |
| `preview.py`, `verify_saved.py` | side-by-side video; strict check. Both take a draft file or the word `project` |
| `learn.py` | what the user changed |
| `reg.py`, `media_tools.py` | measure a new layout; look at any video |
| `settings.py`, `ddcore.py` | per-user settings; shared decoding and matching |

All times are container times (what CapCut plays), so nothing needs shifting. To try something without touching the project, set
`CAPCUT_TEST_DRAFTS` to a folder that holds a copy of the draft folder.

## The user's own rules
(add what their corrections teach, newest first)
