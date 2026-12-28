# Problems seen, and what to do

**Downloads**
- The sound stopped after 45 s of a 2-minute part while the downloader reported success. `fetch_clips.py` compares sound and picture
  to the end, puts fresh sound back in and proves it is in sync. `fetch_clips.py --check <file>` tests any file.
- "Signature / n challenge solving failed": update with `python -m pip install -U "yt-dlp[default]"` (that brings the matching yt-dlp-ejs), and
  have Node.js installed.
- Clips whose sound and picture start at different times (up to 9.5 s seen) are fine: all tools share one clock. **But before the first picture there is only
  black.** One own cut had 3 black seconds because a line from there was chosen; since 3.2 `owncut.py` refuses it and `selfcheck.py` reports BLACK.
  The file itself claims both start at 0: `ddcore.picture_from` asks for the first real picture.

- **"Sign in to confirm you're not a bot" / "too many requests":** YouTube wants a break from this connection. All tools stop asking for six hours
  (`<jobs_dir>/_streams/pause.json`). Tell the user; do not work around it with cookies or another address unless they decide so. One `moments.py` run asks
  about 35 small questions: do not run it on many streams in a row.
- ffmpeg started in the background can wait for the keyboard and hang: `ddcore.run` closes its input.
- The speech model asked its website at every start and could hang for a minute: `ytwords.speech` loads it from the disk.

**Text**
- Headlines and labels came out on two lines in CapCut, though the preview showed one. Without a text box (`fixed_width` -1) CapCut breaks at
  `line_max_width` of the canvas BEFORE scaling, so making the text smaller changes nothing. With a box it breaks at `fixed_width`, in canvas pixels as
  drawn. `capdraft.one_line` sets the box, `capdraft.breaks` lists texts that would still break, `learn.py` reports a box you had to widen by hand.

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

- "Unexplained loud hits" are nearly always false: of 18 stored ones 9 were the raw's own sound, 5 were notes of a song missing from the library.
  `sfxbank.kind` sorts them. Look at the sound picture before naming a sound: a held note is music, not a beep.

**Slurs**
- YouTube's captions had a 3 s hole where the slur was, without a mark; our recognition wrote "Okay," with probability 0. Told which words to listen for, it
  heard the slur (0.64; 0.37 without the list), left clear sentences alone, and named none at seven harmless unclear places.
- The quick look at the picture reads key frames only and missed 10 of 37 words that stood there for 2 s, so the gate before saving reads every second.
- A check that cannot run must stop the job, never print "nothing found".

**Learning the style**
- Test for every change to `mystyle.py`: change a copy of a reviewed video heavily, run `update()`, build the same job again, compare with
  `learn.py --built --reviewed`. Then the opposite: single exceptions must teach nothing.
- Sizes and music loudness are learned as a factor; a copied look keeps the old size, or the factor would count twice.

**Captions**
- YouTube's captions run on the stream's clock; a raw file starts at the keyframe before the asked second (2-10 s earlier). The shift is found from the words
  themselves (`ytwords.lay`). Where both word lists are more than 0.25 s apart, YouTube was right.
- Repeated words ("Bob! Bob, what is this?") went to the wrong copy; `ytwords.match` weighs order and time together.
- Player names are the weak spot. A word becomes a name only if it was approved AND heard wrongly. Put nothing into `names.json` by guessing.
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
- **Compound clips** are a "video" with `extra_type_option` 2 and a `drafts` material that holds a whole inner draft; the same lies in `subdraft/<id>/` as
  three files. `compound.py` writes exactly this. CapCut 9.9 kept it as written and added its own preview file. A compound inside a compound lists its inner
  draft one level up; `learn.py` opens both.
- **HD enhance** needs CapCut to render the improved picture, so it cannot be switched on by writing the draft. After a change INSIDE the compound the user must
  run it again.
- `Timelines\<id>\template.json` is CapCut's own copy and is not written by the skill. If CapCut ever shows the OLD video after a save:
  close it without editing, then look at that file and ask the user before writing.
- CapCut rewrites asset paths as `##_draftpath_placeholder_..._##/...` = the project folder.
- Times snap to the 30 fps grid, as CapCut does on opening.

**Slow or small PCs**
- When something else fills the processor, the tools (low priority on purpose) take 3-5 times as long. A step that "hangs" may only be starved.
- `job.py` runs at most two steps at once, at low priority. Previews are drawn one slice at a time (drawing a 50-slice edit at once needed
  7.7 GB of memory; now it stays under 1 GB). Run `reg.py` alone.
- Folder names can contain emoji and curly apostrophes: always run Python with `-X utf8`.
