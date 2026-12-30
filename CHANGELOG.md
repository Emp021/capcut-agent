# Changelog

## Version 3.4.1 (30 December 2026)

- **A quiet stream no longer stays quiet.** `k.finish()` measures the stream's own sound in your cut. Under -22 LUFS it is raised towards -16.5, and never so far that its loudest moment distorts. Usual streams stay exactly as they were. `k.voice(1.4)` sets your own number, `k.voice(1.0)` leaves it alone.
- What you then change on such a voice in CapCut is learned for the next quiet stream.
- The kit knows starting volumes for a knife sound (`S_knife stab`) and a gift ping (`S_gift ping`), if your library has them.

Measured on 12 finished edits: 2 were quiet. In one of them a person had set 2.667 by hand; the tool finds 2.65. **Known limit:** one very loud moment in a quiet recording leaves little room; the tool says so and leaves the rest to your ear.

**To update:** replace `scripts/kit.py`, `scripts/mystyle.py`, `scripts/parts.json` and `SKILL.md`.

## Version 3.4 (30 December 2026)

Repairs from real edits: two holes in the lock that stops slurs, and everything that let a blurred picture through.

**Fixed**
- **The slur lock could open by itself.** Speech that was never written down stopped only the first save, not the second. A place you had approved by ear stayed approved by its second in the Short, so after a new
  cut other footage could pass. A place nobody had heard could vanish after a new cut. Now every approval belongs to the footage and the word, and an unheard place stays open while its footage is in the cut.
- **YouTube's break is said in words.** `streams.py` said "not ready yet" when YouTube had refused; now it says so and asks nothing more.
- A busy computer no longer stops a finished download; overlapping sounds go to a second layer; the preview has no black pictures at cuts and shows the real fonts, colours and borders.
- A recording from another site than YouTube works (without YouTube's captions, our own listening is used).

**New**
- **One full-size picture per piece** (`work/full/`) with every build, and `--full` for the whole preview. The build says how much each layer is enlarged; over 2.5 times the save is refused.
- `k.boxes()` for other layouts, `k.overlay()` with drawn jokes, `k.ad()` for paid clips, and **channels**: clips for another channel get their own project, learned style and upload text.
- The plan says who most likely speaks, and warns when a hand-given cut goes through a loud word. An unfinished song search or a typing mistake on screen stops the save. The export settings are said with every save.

**Known limits:** who speaks is a guess from left and right sound. The new layout, the drawn jokes and the channels were tested on invented footage and on copies of a project, not yet opened in CapCut. Only webcam-over-gameplay layouts are covered.

**To update:** replace the skill folder. `stock.py seen` now wants a word on who does it, and the review asks for one more part (`drawn`).

## Version 3.3 (28 December 2026)

A check of our own finished edits showed parts that were there and never used, and a strict check whose findings did not stop a save.

- **The review** (`k.review(...)` in `build.py`, list in `scripts/parts.json`): every edit answers for each part of the skill, "use" or "no: why". A named part must really be in the build.
- **The save is locked** while a part is undecided or a line under NEEDS A LOOK is open. Right as it is? `k.fine("part of the line", "why")`. Before, only slurs and broken text lines stopped a save.
- **The last export is checked by itself** (`publish.catch_up`, called by `job.py`): size, sound, bitrate, black start.
- **Each Short finds its results by itself:** `results.py` compares the titles with your edits and links only clear matches; `--add` corrects one.
- **To update:** replace the skill folder. A `build.py` you already have needs a `k.review(...)` before it can be saved; the run tells you what is missing.
- Includes the one-line text fix of 3.2.1, now also in the four agent packages.

## Showcase (28 December 2026)

A new before/after on the front page: "Donut Paid The Wrong Guy", an own cut from the clip stock, exported from CapCut. Pages only; the skill itself is still 3.2.1.

## Version 3.2.1 (28 December 2026)

- **Fixed: on-screen text is always one line.** Headlines and labels could break onto two lines in CapCut, although the preview showed one. Each text is now
  measured with its real font, gets a wide enough text box, and is made smaller when it is too long. A build stops if a text would still break.
  Checked against 8 earlier edits and 40 saved versions of a real project: it points at the texts the owner had widened by hand.
- `learn.py` now notices when you widen a text box in CapCut.

The four agent packages are still 3.2; take this fix from the repository.

## Version 3.2 (28 December 2026)

A good clip for every day, also when there is no new stream. Nothing to change in your settings.

- **New: `stock.py`, a stock of clips.** Good spares are kept with their cut on paper. `next` gives today's clip, `feed` names an older stream to read when
  fewer than seven are left. A clip is refused if its words are not in the captions at that second, if it was made before, is too long or has a weak hook.
- **It learns from your own channel.** `stock.py taste` compares the kinds of clips you posted (from `results.py`) and moves the next ones up or down. Few
  Shorts of a kind count for little, and the same kind does not come three days running unless it is clearly better.
- **`stock.py look <id>`** fetches a small copy of just that part, to see a clip before it is edited.
- **Fixed: black seconds at the start of a stream part.** The sound of a download can start up to 10 seconds before its picture. `owncut.py` now refuses
  such lines and `selfcheck.py` reports them. Checked on the file that had the fault and on an approved edit that must stay clean.
- **Tested for the first time from a stream link to the CapCut project:** download, plan, own cut, checks, saved as a compound clip.

**Updating from 3.1:** replace the skill folder. Your settings and learned style stay.

## Version 3.1 (27 December 2026)

Picks clips like an editor, and warns about a weak first sentence. Nothing to change in your settings.

- **One best clip instead of five ideas.** The agent reads all 30 places, writes the finished Short on paper for the best few, and offers one winner
  and one spare. If nothing is good enough, it says so.
- **`moments.py <stream> --read FROM TO`** prints every word between two times, with seconds and pauses, from the captions already on your disk.
- **`owncut.py` checks the opening:** a first word like "so" or "and", a "he" or "it" nobody can place, a first sentence over 4 seconds or 12 words.
  12 of 12 test sentences judged right, no false warning on 5 finished Shorts. The idea comes from
  [claude-shorts](https://github.com/AgriciDaniel/claude-shorts) and [cutroom](https://github.com/kvrancic/cutroom); the code is our own.
- **Starting volumes for twelve more effects** (crickets, record scratch, sad violin ...), used when a library file has that name. The sounds
  themselves are not included.

**Updating from 3.0:** replace the skill folder. Your settings and learned style stay.

## Version 3.0 (27 December 2026)

The skill no longer needs a finished edit to copy: it finds moments in a stream, makes its own cut and opens on the payoff. Pictures:
["Before and after"](README.md#before-and-after).

### New: clips from a stream
- **`moments.py`** lists 30 places of a stream with their words, from the most-replayed curve, laughter and shouting in the captions, and chat. On
  12 clips a person had really picked, the list held 11 (10 on a stream too new for the curve; chance would give 4).
- **`streams.py`** looks for a new stream on the channel you clip and runs `moments.py` on it.

### New: our own cut
- **`job.py` without `--ref`** writes `work/PLAN.md`: every spoken line numbered, with pauses, loud spots and risky words.
- **`owncut.py`** turns chosen lines, in any order, into a cut map in seconds. Edges are laid between words.
- **`selfcheck.py`** checks an edit that has no reference: holes, half words, picture and sound apart, missing music, late captions.
- **Payoff first** is the standard opening, and `Kit.on(<raw second>)` keeps flashes and sounds on what is seen when the cut changes.

### New: the slur check
- **`risk.py`** reads speech and on-screen chat, also disguised spellings. YouTube leaves slurs out of its captions without a mark, so it looks for
  speech nobody wrote down and makes a small page for you to listen to.
- **Saving is refused** while such a place is open.

### New: your style, by itself
- **`mystyle.py`** learns places, sizes, fonts, colours, animations, flashes, volumes and the webcam placement from the newest video you reviewed.
  Single exceptions are not learned; `--undo` takes one back.
- **`compound.py`**: webcam and gameplay arrive as one compound clip, ready for CapCut's enhance. `--flat` switches it off.

### New: before and after the upload
- **`publish.py`** finds your export, proves by its sound that it is this Short, checks size, bitrate, black start and the title. It uploads nothing.
- **`results.py`** follows your Shorts and names what held one back.

### Better
- **Captions:** YouTube's captions come first, checked against our own recognition, and repeated words no longer go to the wrong copy. Captions
  starting more than 0.25 s off fell from 27 to 6 of 134. The caption text is written for you, with unsure words and names marked.
- **`names.py`** remembers player names the recognition gets wrong.
- **Unknown sounds** are sorted into raw sound, music notes and real effects; real ones are kept in a sound bank until you name them.
- **A new song in the library** makes the sound step listen again.
- **The speech model loads from your disk**, without asking its website each time.
- **A YouTube "confirm you're not a bot"** stops all requests for six hours. The skill never works around it.
- **Late-starting sound** in a download is repaired.
- **Slow zooms** after the first cut stood still; fixed. `"zooms": false` leaves zooms out.
- **A fix on a video you already touched:** `save(revision=True)` keeps your changes and compound clips.

### Updating from version 2
1. In the skill folder: `git pull`, then `python -m pip install -r requirements.txt`.
2. Your settings, styles and backups keep working. New optional settings: `channel`, `my_channel`, `exports`, `hashtags`, `credit`, `zooms`.
3. Old build files work. Two things now differ by themselves: webcam and gameplay are saved as a compound clip, and saving runs the slur check first.

### Known limits
- No version 3 job has been started from links yet, and nothing has been uploaded with it.
- The clip finder, the pace rules and the targets in `references/upload.md` come from one gaming channel.
- The slur check can miss words under loud noise and tiny chat.
- CapCut's enhance cannot be switched on from outside: click it on the compound clip.
- The on-screen text is read with Windows' own text recognition.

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
