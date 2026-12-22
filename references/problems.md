# Problems seen, and what to do

**Downloads**
- The sound stopped after 45 s of a 2-minute part while the downloader reported success. `fetch_clips.py` compares sound and picture
  to the end, puts fresh sound back in and proves it is in sync. `fetch_clips.py --check <file>` tests any file.
- "Signature / n challenge solving failed": update with `python -m pip install -U "yt-dlp[default]"` (that brings the matching yt-dlp-ejs), and
  have Node.js installed.
- Clips whose sound and picture start at different times (up to 4.6 s seen) are fine: all tools share one clock.

**Cuts**
- Repeated sounds fool a sound-only match, static scenes fool a picture-only match; `findcuts.py` uses both. Left for your eyes: jumps of
  a few frames, fast-forwards and still pictures (flagged).
- Several raw parts for one edit: put all of them in the job folder as `raw_*.webm` or `raw_*.mp4`.

**Music and effects**
- A song can sit 20 dB under the voice or be louder than it. What works: take the raw's sound out, find the song, take the song out,
  then look for effects. Weak hits before that were false.
- Shazam answers "too many requests" (HTTP 429) after roughly 20-30 quick questions. `sounds.py` asks at most 10, slowly, stops at the
  first refusal and keeps the answers. Wait and run it again; don't try to get around the limit.
- The first YouTube hit is often another recording (live, slowed, another player). `fetch_track.py` listens before keeping one.
- Loop-based songs match at several places in the file. Harmless: the same loop sounds the same.
- A file is in the library but never found: only the top level of the library folder is read, no subfolders.
- The media library is empty: songs and effects can only be named by Shazam. Fill the library, then `--redo sounds`.

**Captions**
- Speech recognition fails under shouting and loud game noise. The kit names every word that the two recordings place differently, or
  that nobody heard: set those times by hand from the reference's on-screen words.

**Flashes**
- A tint that fades within about 0.6 s is a flash, not a colour grade. A real red flash tints the webcam too; red things in the game don't.

**CapCut files (9.x)**
- Drafts: `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\<draft>\`. `draft_content.json`, `template-2.tmp` and
  `Timelines\<main id>\` hold the same timeline. `capdraft.save()` writes all of them and keeps a checkpoint in
  `~/.capcut-agent/checkpoints/`. Restore = copy those files back with CapCut closed.
- **An edit opened black or empty:** the old video was still on the timeline as a compound clip, and the script copied that clip as the
  pattern for the new ones. Since version 2 all patterns come from `styles/`, `clear_tracks()` removes everything and `save()` reads the
  files back.
- `Timelines\<id>\template.json` is CapCut's own copy and is not written by the skill. If CapCut ever shows the OLD video after a save:
  close it without editing, then look at that file and ask the user before writing.
- CapCut rewrites asset paths as `##_draftpath_placeholder_..._##/...` = the project folder.
- Times snap to the 30 fps grid, as CapCut does on opening.

**Slow or small PCs**
- `job.py` runs at most two steps at once, at low priority. Previews are drawn one slice at a time (drawing a 50-slice edit at once needed
  7.7 GB of memory; now it stays under 1 GB). Run `reg.py` alone.
- Folder names can contain emoji and curly apostrophes: always run Python with `-X utf8`.
