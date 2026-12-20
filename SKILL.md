---
name: capcut-agent
description: Lets a coding agent edit videos in the user's own CapCut desktop project (CapCut 9.x, Windows) by writing CapCut's draft files directly, with zero mouse/keyboard control. Three ways - (1) mimic an edit: given a finished edited video and its raw footage, rebuild that edit (frame-exact cuts, captions, text overlays, flashes, zooms, music and SFX); (2) edit on its own: given only raw footage, choose the moment, cuts, text, sound and music itself; (3) learn: read the user's corrections in CapCut and keep their styles. Use for any CapCut edit, matching an edit from a reference, editing raw footage alone, a caption/audio fix, or learning from the user's changes.
---

# capcut-agent

You edit video **inside the user's own CapCut project**: you never touch the CapCut window, you write its draft files
with `scripts/capdraft.py`, and the user opens CapCut afterwards to review, tweak and export. Everything else is local:
ffmpeg, faster-whisper, numpy audio/picture matching. **The user's latest reviewed timeline beats everything here.**

Pick the mode from what the user gives you:

| The user gives | Mode | Section |
|---|---|---|
| a finished edited video (link or file) + its raw footage | **Mimic an edit**: rebuild that edit on the raw | Workflow A |
| only raw footage (link + timestamps, or a file) | **Edit on its own**: you make every creative choice | Workflow B |
| their corrections to your edit in CapCut | **Learn**: diff, harvest their styles, write the lesson down | Workflow A step 10 |

Any footage works: gameplay, streams, podcasts, vlogs, tutorials, clips. Any canvas works: capdraft builds on the
draft's own canvas (9:16, 16:9, 1:1). The tools and rules below were proven on vertical gameplay Shorts; for other
formats, say what is untested.

`SKILL` = the folder this file is in. Run scripts with the Python from settings: `python -X utf8 SKILL/scripts/<script>.py`.

## 0. First use on a computer

1. Check: CapCut desktop 9.x (Windows), ffmpeg + ffprobe, Node.js, Python 3.10+. Install anything missing the free,
   official way; ask before anything that needs a password.
2. `pip install -r SKILL/requirements.txt` (numpy, faster-whisper, shazamio, yt-dlp, yt-dlp-ejs). A venv is fine; then set
   `python` in the config to that venv's interpreter.
3. `python SKILL/scripts/settings.py --init`, then fill in `~/.capcut-agent/config.json`:
   - `draft_name`: the ONE CapCut project the agent may edit (ask the user which; offer to have them create an empty one).
   - `media_library`: their folder of music, SFX and overlays (downloads go here).
   - Ask which **style** to start from: their own (edit one video by hand, then `harvest()`), or the example preset
     (`styles/style_bank.json`, see "Example style preset" below).
   - `jobs_dir` (default `~/Videos/capcut-agent-jobs`), `ffmpeg_dir` / `python` / `node` only if not on PATH.
   `python SKILL/scripts/settings.py` prints what every script will use.
4. **First write on a new CapCut version = round-trip test**: save a tiny change, the user opens CapCut, confirms it
   looks right, closes it. capdraft is tested on CapCut 9.8-9.9.

## Hard rules

1. **One project only:** the draft named in settings. Never create, clone or duplicate a project. Never regenerate
   captions or re-import media the user already placed (it can cost them CapCut credits).
2. **Zero cursor:** edit only through capdraft / the capcut MCP tools and local media tools. Never drive the CapCut window
   with mouse, keyboard or computer use.
3. **CapCut must be closed before saving.** capdraft refuses to save while it runs; if it is open, ask the user to close it.
   Never pass `force=True` on your own.
4. **1.0x speed.** Speech, setup and reactions stay at 1.0x. Speed up only a stretch the reference visibly fast-forwards
   (e.g. a `*10X SPEED*` label) and mute it. Trim dead air instead of micro speed changes (they ruin audio and video).
5. **Don't overcut.** Keep short replies, reactions and connective beats that complete an exchange, and the full punchline.
6. **No export** unless the user asks. Leave the edit on the timeline for review.
7. **Honest verification.** Never claim to have watched something you only read as metadata. Say what was not visually
   verified (compound clips, animations, effects).
8. **Respect rights.** Edit only footage the user has the right to use (their own, or a creator who allows clipping).
   Match a reference's *timing and style*, never re-upload the reference itself. Music downloaded from YouTube can trigger
   Content ID claims: say so, prefer the user's own library or `fetch_audio.py` (Openverse, openly licensed).

## Tools

- **`scripts/capdraft.py` - the builder.** Clones a plain video-segment template (`styles/video_template.json`) and the
  draft's caption group (or the banked caption if the timeline is empty), then builds video (`add_video`, with `speed=`),
  images (`add_image`), audio (`add_audio`), word-timed captions (`add_caption`), styled text from the style bank
  (`add_styled`) and saves with a timestamped checkpoint (`~/.capcut-agent/checkpoints/<draft>/<time>/`) plus every
  CapCut 9.x mirror (`draft_content.json`, `template-2.tmp`, `Timelines/<main_timeline_id>/...`). Restore = copy a
  checkpoint back with CapCut closed. `save()` refuses compound `drafts` materials and video paths that don't exist.
  `d.clear_tracks()` empties the timeline first (do it every build). `title_case()` gives Title Case without CapCut's
  "I'Ll" bug; times snap to the 30 fps grid. **Worked example: `examples/build_flagged.py`** (copy it per job).
- **Style bank:** `styles/style_bank.json` = a starter set of reviewed looks (caption, headline, annotation = Type 1 in,
  event_label = Fade Out, sfx_label = static, flash_red, flash_green) with every material they use.
  `capdraft.harvest()` copies the user's own reviewed styles from their draft into `~/.capcut-agent/style_bank.json`,
  which then wins over the starter bank: **run it after every user review, before they clear the timeline.**
  `d.add_styled(role, track, at, dur, runs=[(text, '#hex')], x=, y=, scale=, path=)` clones one. Fonts referenced by the
  starter bank (Rubik-Bold, Poffen, the 彩色弹动-2 caption template) come from CapCut's own effect cache: if they are
  missing on this PC, have the user apply them once in CapCut, then harvest.
- **capcut MCP (optional):** an MCP server such as `JmsLdrn/capcut-mcp` gives `capcut_read_timeline`, `capcut_set_props`
  etc. for quick inspection and small tweaks. It has no audio/caption-group support, so full edits go through capdraft.
- **`scripts/fetch_clips.py --ref <url> --stream <url> --start <t> --end <t> [--pad 20] [--cookies <browser>]`** downloads
  the reference edit (with its `.info.json`) and only the needed slice of the raw video
  (`--stream` = any long source video; best resolution, VP9/H.264 over AV1)
  into `<jobs_dir>/<reference title>/`. Files must stay there: the draft points at them. It prints each raw's
  `AUDIO_LEAD`: **add it to every audio-derived raw offset.** Read the printed `ref_description` for the song name first.
  `--cookies` only after the user says the video needs a login. Local files need no download: use their paths.

### Media analysis

- `media_tools.py sheet|cuts|flashes|silences|loud|transcribe|identify`: contact sheets (read them as images), scene cuts,
  colour flashes, silences, loudness peaks, faster-whisper word timings, Shazam per window (`identify` prints
  `[window, song_pos, song_pos_at_ref0]`; a constant last value = the song starts at ref time −value). Whisper's VAD drops
  quiet voice-chat speech: re-run with `vad_filter=False` or take those captions from the reference frames.
- `cutmap.py <ref> <raw>`: **exact cut map** from audio (0.5 s windows, FFT cross-correlation): `ref_start-ref_end -> raw`
  with offset; score > 0.8 = certain. `refine_cuts.py <ref> <raw> <cutmap.json>` turns it into frame-exact `CUTS`.
- `residual.py <ref> <raw> <cuts.txt|build.py> <added.wav>`: subtracts the raw's own audio from the reference, leaving the
  **added layer** (music + SFX). Run `music_scan`, `sfx_scan` and `identify` on `added.wav`, not the full mix: Shazam
  often finds nothing on the full mix but names tracks on the added layer, and SFX scores jump. A hit on the full mix but
  not on the added layer is the raw's own sound: don't add it.
- **Quiet beds:** also run `identify` on `ffmpeg -i added.wav -af loudnorm=I=-14 added_norm.wav`. A bed ~20 dB under the
  voice is invisible to Shazam otherwise. "No music" is only a conclusion after that comes back empty.
- `music_scan.py <ref> <library>`: every library music bed (and long stings) in the reference: start-end, `srcStart`,
  score. Works under speech and finds several tracks/restarts. Run it before Shazam (Shazam names only the loudest song).
- `sfx_scan.py <ref> <library>`: which library SFX occur, when, with lead-in trim. Thresholds: noise-like (risers,
  whooshes) ≥ 0.55, percussive hits ≥ 0.45; lower only if a flash/cut/label is on that frame. `hitfind.py <added.wav> t0-t1`
  = best library SFX for a window. **Find the music before trusting weak (< 0.6) SFX hits**: unknown music makes false hits.
- `fetch_track.py "<title> - <artist>" [--kind sfx] [--url URL]`: downloads a missing track into the library and logs the
  URL in `_downloads_manifest.json`. `verify_track.py <added.wav> <song> <ref_time_of_song_0> <t0> <t1>`: per-second match
  (real ≥ 0.4) - **run it on every download**; YouTube often returns a live/slowed/other recording first (delete it, retry
  with the official upload via `--url`). If a track exists nowhere, bed that stretch from the library and say so.
- `findpos.py` / `locate.py`: where in a song the reference's music starts (findpos `ref0` is ADDED: song = ref + ref0).
  `gain.py` / `songgain.py`: least-squares bed volume in the reference.
- Picture matching where audio can't (fast-forwards, muted or music-covered stretches, repeated sounds):
  `vmatch.py` (frame-by-frame, main-picture crop), `vmatch_crop.py` (your own crops, prints where the offset changes),
  `vfind.py`, `vcheck.py` (per cut ±2 s), `vglobal.py` (every ref frame vs the whole raw). Calibrate crops per
  resolution. Static faces and static scenes give false picture matches: there, trust audio.
- Layout: `reg.py <ref> <t> <raw> <raw_t> <ref patch box> <rmin> <rmax>` registers a reference patch against the raw and
  prints CapCut scale/x/y (check at 2+ moments). `examples/preview_layout.py` composites the layers the way CapCut places
  them, to compare with the reference before saving.
- Colour: `grade.py` / `gradefit.py` (fit an ffmpeg `eq`/`colorbalance` grade to the reference), `satcmp.py` (is a grey
  stretch an effect or the footage itself).
- Long raws (> ~3 min) audit: `refine_cuts` → `vcheck` + `vglobal` → `bref` (picture) + `abound`/`aoff` (audio) on every
  cut → save → `verify_saved.py` reads the SAVED draft back and checks every segment.
- Learning from an export when the draft was cleared: `export_vmatch.py <export> <raw> <outdir>` (video cut points +
  speed), then `residual.py` → `sfx_scan --min 0.2` / `music_scan` on the export. Don't trust audio cut boundaries on an
  export (SFX shift them 0.2-0.5 s); volumes can't be read back exactly.

### CapCut 9.x file layout
- Drafts: `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\<draft>\`. `Timelines\project.json` names the
  `main_timeline_id`; root `draft_content.json`, root `template-2.tmp` and `Timelines\<id>\draft_content.json` are mirrors.
  If the timeline reads empty but the user says media is on it, inspect `Timelines\<id>\template.json` and ask first.
- Compound clips: render cache under `<draft>\{GUID}\Resources\combination\*_video.mp4`, nested timelines under
  `subdraft\<id>\draft_content.json` (and `materials.drafts[].draft`). Never use a compound segment as a template.
- Layers that show only part of the raw (a camera only, a UI box moved, a punch-in): cut them with ffmpeg into
  `<draft>\capcut_assets\<name>.mp4` (same length and timing as the raw, `-an`, crf 12). CapCut's own crop/mask/filter
  fields are untested: don't write them. B&W or graded stretches = ffmpeg-processed copies, same timing.

## Workflow A: mimic an edit (reference + raw)

**Intake.** The user sends (a) the finished edit (URL or file) and (b) the raw footage it was cut from: a long video's
URL + start/end timestamps of the moment (several pairs = several raws), or files. Run `fetch_clips.py`. The user only keeps CapCut closed and reviews afterwards.
Ask only if a link fails or the timestamps don't contain the reference's moments. (By hand also works: raw on the
timeline, reference in the media bin.)

1. **Inspect** the draft: tracks, media bin, the user's caption style and position, anything already on the timeline.
2. **Watch the reference.** `media_tools sheet` and read every sheet: canvas and layout, layout changes, zooms, title
   text and colour, labels (text, colours, times), flashes, overlays, transitions, ending.
3. **Cut map (mandatory).** `cutmap` → `refine_cuts` → `CUTS (ref_start, ref_end, raw_offset)`. Timeline time ==
   reference time, 1.0x everywhere. Cuts at the midpoint of overlapping windows; fill low-score gaps from neighbours and
   the picture. Watch for repeated sounds (TTS, game SFX, a jingle) fooling audio: confirm with picture matching.
4. **Framing.** Grab a raw frame and check its layout (e.g. where a camera overlay sits) against the reference. For a new layout use `reg.py`, then
   `preview_layout.py` side by side with the reference **before saving**. Static zooms/punch-ins = ffmpeg crops sized to
   the window, not keyframes.
5. **Captions.** Corrected text per slice (reference captions + transcripts; names and numbers exact; censor as the
   reference does), Title Case, ≤ 4 words per chunk, flush on punctuation. Time words from the reference transcript,
   falling back to the raw transcript shifted through CUTS (`mapwords.py`). Use the banked caption position, not where
   fresh auto-captions land. Don't add a line only the reference's partial on-screen words support.
6. **Overlays** (all `add_styled`, matching the reference's case and wording). Title text (`headline`) as the reference shows it. Annotations (`annotation`, Type 1 in) each get a **Typing SFX on the same frame**; hold ≥ 1.3 s for 2+
   words; don't stack labels back to back. On-screen events (leaves call, disconnects) = `event_label`, starting **on the SFX
   frame**. A label naming a sound with its own SFX (*Teleport*, *Bonk*) = `sfx_label`, same frame as the SFX, no typing.
   An event label with its own SFX gets no flash. Typed commands written as the real command.
7. **Flashes, zooms and SFX.** Copy the reference's (check each `flashes` hit on the sheets: coloured footage and scene
   changes give false hits). SFX start on their frame, lead-in trimmed. House rules of the example preset (flash + SFX
   always paired, flash on the stressed word, no impact hit without a flash) apply when the user uses that style.
8. **Audio.** Keep the raw's own audio on one layer only (others volume 0); never duplicate music already in the raw
   (`identify` the raw too). **Music first, whole video:** `residual` → `identify` + `music_scan` on the
   added layer → `fetch_track` for unknown songs → `verify_track`. Bed the whole edit from 0.0 to the last beat with
   back-to-back beds, switching at scene changes, each from the track's musical start; fill unidentifiable stretches with
   library beds that fit the mood. Gaps only where a flash sting or sound-label SFX carries the moment.
9. **Build + save** with a `build_<name>.py` copied from `examples/build_flagged.py`. `--dry` prints captions first.
   Confirm CapCut is closed. Report the cut map, caption fixes, audio and anything unverified; ask the user to review.
10. **Learn.** When the user corrects the edit: dump their timeline, diff against the checkpoint you saved, run
    `capdraft.harvest()`, and write the concrete values (times, volumes, positions, what they deleted and why) into the
    **Review log** below, newest first. Turn repeated corrections into rules in this file.

## Workflow B: edit on its own (raw only, experimental)

When the user gives only raw footage (a link + timestamps, or a file), you make every creative choice yourself, in the
user's harvested styles or the **Example style preset** below. Ask the target format first if it isn't obvious
(a vertical Short, a 16:9 video, a length). Same hard rules, same builder.

1. **Read the raw.** `media_tools transcribe` (word timings; use `vad_filter=False` if quiet speech is dropped), `silences`,
   `loud`, `cuts`, and `sheet` at 2 fps: read every sheet. Note who speaks, what happens on screen, and every reaction.
2. **Find the story.** Pick ONE moment that works without context: a hook in the first 1-2 s (a question, a claim, a
   surprise), the setup, the escalation, the payoff. Shorts: 20-45 s; longer formats: the length the user asked for.
   Prefer moments with a clear payoff (a reveal, a fail, a punchline, a result); skip ones that need earlier context.
3. **Cut it.** Remove dead air (`silences`), false starts and off-topic chatter; keep whole exchanges, reactions and the
   full punchline (hard rule 5). 1.0x only. Tighter cuts in the first 3 s. End on the reaction, no outro.
   The timeline is now your own `CUTS` = (timeline_start, timeline_end, raw_offset).
4. **Write the text.** Title text = the video's title, short, in the chosen style.
   Captions from the transcript (fix names/numbers from the sheets; censor slurs). Labels only where a viewer would miss
   something: typed commands, someone leaving/joining, teleports, a time skip (`*5 Minutes Later*`), the thing being
   reacted to.
5. **Place emphasis** (flashes, zooms, SFX, labels) on the big beats and the stressed word of the key line, following the
   chosen style's rules; never more than the moment earns.
6. **Score it** from the user's library: one bed for the setup, a switch at the turn, matching the mood (curious for
   setups, suspense for tension, upbeat for wins), at the style's levels.
   Never duplicate music already playing in the raw (`identify` the raw).
7. **Show the plan first** (one screen: title, the cut list with each slice's transcript line, labels, flashes, music)
   and wait for the user's OK. Then build with a `build_<name>.py` copied from `examples/build_flagged.py`, save,
   and say clearly in the report that every cut and sound was your choice, not matched to a reference.

## Example style preset: gameplay-stream Shorts (the starter style bank)

One reviewed channel's look (see the README's "How we use it"). Use it, adapt it, or replace it with the user's own
harvested styles. Canvas 1080x1920, 9:16, 30 fps.
- **House rules:** flash + SFX always on the same frame (red + suspense sting on suspicious beats, red + vine-boom on the
  punchline or a fail, green + a "correct" chime on a "seems legit" beat); flash on the stressed word; no impact hit
  without a flash; music from 0.0 to the last beat; headline ends " 💀".
- **Layout:** facecam top (~38%), gameplay bottom (~62%) for a split stream layout; the end can switch to the whole frame.
- **Headline:** one line on the facecam/gameplay seam, Rubik-Bold, shadow, no outline, one keyword red or yellow, " 💀".
- **Captions:** 彩色弹动-2 template, white, thick black outline, ≤ 4 words, pop-in per chunk, lower third (y ≈ −0.70).
- **Annotations:** asterisk labels (`*Caught*`, `*Thinking*`, `*Teleport*` purple, `*Disconnects*` red), Rubik-Bold,
  black stroke, Type 1 in 0.5-0.6 s, always with typing; commands in green.
- **Flashes:** red overlay 0.367 s, alpha 0.50, Fade Out; green overlay for "correct" beats; ~1 every 5-10 s.
- **Pacing:** jump cuts remove dead air, tighter in the first 3 s, ends on the reaction, no outro. 14-70 s.
- **Levels:** music beds 0.11-0.16; vine-boom 0.27-0.38; suspense sting 0.35; typing 1.33; pop 0.40; cartoon bonk 1.0.

## Review log
(newest first: what the user changed after a build, with exact values)
