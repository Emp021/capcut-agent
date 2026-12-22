# Changelog

## Version 2.0.1 (22 December 2026)

Fixes from reading the whole repository again after the release:
- **Jobs started from links work with any job name.** The download went to a folder named after the video, and the job looked in another one.
- **The build step opens the reference video**, not the info file that is downloaded next to it.
- **A repaired clip is used** instead of the damaged original.
- **Other languages:** captions are matched to the spoken words in every alphabet, and raw footage is transcribed in your `language`.
- **`fetch_audio.py` saves into your media library**, where the other scripts can find the files.
- The setup check tests that ffmpeg is new enough (7 or newer). `yt-dlp[default]` installs the matching helper by itself.

## Version 2.0 (22 December 2026)

The biggest update so far: the tools were rebuilt around one shared clock, music and effects are found in the right order, and nothing reaches
CapCut before it has been previewed and checked. A picture of version 1 next to version 2: ["See the difference"](README.md#see-the-difference).

### New: it learns from your corrections by itself
- **`learn.py`** opens the timeline you reviewed (compound clips too) and lists what you deleted, added, moved, resized or made louder. It runs
  before every new edit and writes `<jobs_dir>/_corrections/LOG.md`, which the agent reads first.
- **Changes first, clearing second.** If your changes can't be read, the build stops and the project stays as it was.

### New: the old video never gets in the way
- **You no longer clear the timeline by hand.** Every layer, clip and compound of the last video is removed, and a backup is kept.
- **The black timeline is fixed.** An old compound clip used to be copied into every new clip. All patterns now come from the skill's own styles.
- **The saved files are read back** and must hold only the new video.

### New: better ears
- **`sounds.py`**: raw sound out, songs found (also quiet, restarted or looping ones), songs out, then effects. Each result is "sure", "check" or
  "weak", with volume and exact start. Loud hits that nothing explains are listed.
- **`fetch_track.py` listens before it keeps a song**, so live, slowed or re-recorded versions are thrown out.
- **Shazam** is asked slowly and at most 10 times per run. If it refuses, the report says "not finished" instead of "no music".

### New: preview, check, one command
- **`job.py`**: download, cuts, words, flashes and sounds in one command, two steps at a time, with time limits; it resumes where it stopped.
- **`preview.py`**: reference and edit side by side, drawn from the real project file.
- **`verify_saved.py`**: picture and sound of every slice must match within 1.5 frames, and every song and effect must sit where the original has it.
- **`kit.py`**: the reviewed style as functions, so one edit is a file of about 15 lines (`examples/build_mustve.py`).
- **`SETUP.md`** and **`scripts/setup_check.ps1`**: a full setup guide and a checker.

### Better
- **Cuts** come from sound and picture together, and include punch-ins and slow zooms.
- **Captions** are timed from two recordings; words they disagree on are named.
- **Downloads** are checked to the end; lost sound is fetched again and put back in sync.
- **Flashes** are compared with the raw footage, so red things in the game are not taken for a red flash, and the other way round.
- **Voices are never muted** without asking.

### Changed
- 27 single-purpose scripts are gone; their work is done by `findcuts.py`, `sounds.py`, `looks.py`, `words.py` and `verify_saved.py`. They are still in
  [version 1](https://github.com/Emp021/capcut-agent/tree/70e7cb72fefe2810e7987f708e731fa122b10237/scripts).
- `pillow` is a new requirement, and ffmpeg must be version 7 or newer. New optional settings: `vocabulary` and `language`.

### Updating from version 1
1. In the skill folder: `git pull`, then `python -m pip install -r requirements.txt`.
2. Your `~/.capcut-agent/config.json`, your own style bank and your backups keep working.
3. Your own notes in the old `SKILL.md` ("Review log"): copy them into "The user's own rules" at the end of the new one before you pull.
4. Old build files work if they only used `capdraft.py`. New edits: let `job.py` make the build file.

### Known limits
- No brand-new edit has been delivered with 2.0 yet: two earlier edits were rebuilt with it, and saving was tested on copies of a project.
- Zooms are pre-rendered clips. Real CapCut keyframes are in the code but not confirmed.
- Captions under shouting or loud game noise still need times set by hand.
- `kit.py` covers one layout: landscape footage to a vertical video, webcam on top, gameplay below. Vertical raw footage is not supported by it.
- The preview can't show CapCut's own fonts, animations and effects.

## Version 1.0 (20 December 2026)
The first public version: rebuild an edit from its raw footage, edit raw footage alone (experimental), learn from your corrections, a style bank, and
a CapCut project writer with backups. Works in Claude Code, Codex, OpenCode and Antigravity.
