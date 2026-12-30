---
name: capcut-agent
description: Lets a coding agent edit videos in the user's own CapCut desktop project (CapCut 9.x, Windows) by writing CapCut's draft files directly, with zero mouse/keyboard control. Three ways - (1) mimic an edit: given a finished edited video and its raw footage, rebuild that edit (cuts, captions, text overlays, flashes, zooms, music and SFX) and check it against the original; (2) our own cut: given only a stream or raw footage, find the best moments, choose the lines, and build a Short that opens on the payoff; (3) learn: read the user's corrections in CapCut and keep their styles. Use for any CapCut edit, matching an edit from a reference, editing raw footage alone, a caption/audio fix, finding clips in a stream, or learning from the user's changes.
---

# capcut-agent

You edit video **inside the user's own CapCut project**: you never touch the CapCut window, you write its draft files, and the
user opens CapCut afterwards to review, tweak and export. Everything else runs locally (ffmpeg, faster-whisper, numpy).
**The user's latest reviewed timeline beats everything in this file.** Before every edit read `<jobs_dir>/_corrections/LOG.md`
(what they changed last time). When something breaks: [problems.md](references/problems.md). New computer: [SETUP.md](SETUP.md).

| The user gives | Mode | Section |
|---|---|---|
| a finished edited video (link or file) + its raw footage | **Mimic an edit** | Workflow A |
| only raw footage or a stream | **Our own cut** | Workflow B |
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
   flashes, songs, effects and risky words. Every step has a time limit; run the same command again to resume. Read `work/REPORT.md` and look at
   every `work/sheet_*.jpg`.
2. **Settle the doubts it lists.** `LOOK AT` / `flag`: look at those frames in reference and raw. `work/captions.txt` holds the caption text ready for
   `k.captions()`: check it against the pictures. `{Ferris=Farex?}` is a guess from the name memory, `??` a doubtful word: decide each one, the build stops while
   one is left; trust the reference's on-screen words, then the meaning. Songs and effects: "sure" goes in; "check" only with a flash, cut or label on that
   frame; "weak" stays out; **unexplained loud hits** are sorted by themselves
   (from the raw itself, notes of an unknown song, real unknown effects). Only the last get an id (`s007`) in the sound bank: `sfxbank.py find s007 "gift ping"`
   searches and keeps a file only if it matches, `sfxbank.py page` lets the user listen and name it. "SHAZAM NOT FINISHED": run again later
   before saying there is no music.
3. **Missing song or effect:** `scripts/fetch_track.py "<title> - <artist>" --added work/added.wav` tries several uploads (also slowed / sped up)
   and keeps only one that really matches. Then `job.py "<title>" --redo sounds`. Nothing matches: use a library song that fits, say so. Openly licensed
   sounds: `fetch_audio.py --requests list.json`, a list like `[{"name": "whoosh", "query": "whoosh", "kind": "sfx"}]`; name CC BY credits in the report.
4. **Build:** fill in the decisions in the job folder's `build.py` (job.py puts it there; finished example:
   [build_mustve.py](examples/build_mustve.py)). Running it draws `work/preview.mp4` (reference left, edit right) and runs the strict
   check. CapCut is not touched.
5. **Look and fix:** look at preview frames at every cut, label and flash. The strict check wants picture AND sound of every slice right,
   within 1.5 frames. Explain or fix each line under NEEDS A LOOK.
   **Answer the review, in every edit (compulsory):** `k.review(...)` in `build.py` goes through every part of this skill ([parts.json](scripts/parts.json)): story, hook, what you saw on the preview; payoff first, flashes, funny sounds, labels,
   events, `k.on`. Use it, or `"no: why"`. A run without `--save` prints what is open. **`--save` refuses while a part is undecided, a part you named is not in `build.py`, or a line under NEEDS A LOOK is neither repaired nor explained with `k.fine(...)`.**
6. **Save:** CapCut closed, then `build.py --save`. Webcam and gameplay arrive as one compound clip, ready for CapCut's own enhance (`--flat`: two open layers). **The old video may still be on the timeline: the user does not clear it, you do, in
   this order:** read their changes to it into `_corrections/LOG.md`, make a checkpoint, remove everything (compound clips too), write the
   new video, read the files back. The build does all of this and stops, with the project untouched, if the changes cannot be read. Wait
   for "checked on disk: ... hold only the new video", then run `scripts/verify_saved.py project <reference> --work <job>/work`.
7. **Report** in plain words: length, what differs from the reference on purpose, stand-in music, doubtful words, what could not be
   checked. Ask the user to open CapCut and review.

**What kit.py covers:** landscape raw footage turned into a vertical 1080x1920 video with a webcam on top and gameplay below. The webcam sits elsewhere, or a logo or the chat is in the picture:
`k.boxes(face=(left, top, width), game=(left, top, width), seam=800)` instead of `k.base()`, in pixels of a raw frame; the game is cut out, so nothing beside its box can be seen.
**Sharpness:** the build prints how many times each layer is enlarged: over 2 look closely, over 2.5 the save is refused until there is a better copy or a wider box.
**Drawn jokes** (`overlays.py`, `k.overlay`): arrow with circle, wanted poster with a real frame (`k.shot`), stamp, counter; one at a time, a sound on the same frame. `k.ad()` = the mark of a paid clip. For another canvas or layout, use the same
analysis, then build on `capdraft.py` directly (see [build_flagged.py](examples/build_flagged.py)); measure a new layout with `reg.py`.

## Workflow B: our own cut (raw only)
Ask the target format first if it isn't obvious. Same hard rules. For a stream or long video:

1. **Find the moment** (skip if the user gives start and end): `scripts/moments.py "<stream link>"` writes `<jobs_dir>/_streams/<id>/IDEAS.md`: 30 places with
   words, chat and risky words, from YouTube's most-replayed curve (appears some days after a stream), laughter and shouting in the captions, and chat.
   **Read all 30**: the order is only a guide. On 12 clips that really became Shorts the 30 places held 11 (10 on a fresh stream without the curve; chance 4).
   Laughter may belong to a video the streamer is watching: no clip, and other people's material on screen is a claim risk. `streams.py` looks for new streams on the `channel` in the settings. "YouTube wants a break" = ask nothing more now: make the day's clip first, look for new streams last.
   **Then pick ONE best clip, as an editor would, not as a clip picker** (which takes the loudest minute and cuts it out in one piece):
   - Shortlist three to five by reading: someone who wants something, a turn a stranger understands, something to SEE, a last line or reaction that ends
     it. Two places can be parts of one story. Laughter alone, thank-yous and tours are no clips.
   - Write the finished Short on paper for each, from the exact words: `moments.py "<stream link>" --read 1:53:30 1:57:20` (go two minutes before and
     after). Lines in playing order with their times: a hook of about 2 s, set-up, turn, end, 20-40 s in all. What cannot be written like this is dropped.
   - The hook's first sentence: no "so / and / but" at the start, no "he" or "it" nobody can place, over within 4 s and 12 words.
   - **A clip for every day, also without a new stream:** `stock.py` keeps the good spares. `stock.py next` is today's clip; `stock.py add clips.json` puts clips
     in, each with its cut on paper (format at the top of the script), and refuses one whose words are not in the captions at that second, that was made
     before, is too long or has a weak hook. Fewer than 7 ready: `stock.py feed` names one older stream to read; add only what is really good. Never raise
     a mark to get a clip in: an emptier stock is better than a weak clip.
   - **Let the channel's own results decide between good clips:** `stock.py taste` shows which kind of clip does well there (from `results.py`; label older
     Shorts once with `stock.py label <Short id> <kind>`). After an upload: `results.py --add "<job>" <link>`, the rest is learned by itself.
   - **Look before you offer it.** Words alone mislead. Preparing the edit anyway: the sheets of `job.py` are enough. One clip in doubt: `stock.py look <id>`
     fetches a small copy; one at a time, several in a row bring YouTube's break. Captions have no names: look at the frames who does it, then `stock.py seen <id> "<who does what>"`.
   - Offer the winner with its paper cut, one spare, and what is risky. Nothing good enough: say so, never fill up a list. Say that you read the words
     and have not seen the picture yet.
2. **Analyse:** `job.py "<title>" --stream URL --start T --end T` (no `--ref`; or put `raw_1.mp4` in the job folder). It writes `work/PLAN.md`: every spoken
   line with a number, pauses, loud spots, risky words. Take 60-120 s of footage: the set-up counts. Start 20 s earlier than you need: a stream part often
   has sound at once but its first picture up to 10 s later. The plan marks those lines "no picture yet" and `owncut.py` refuses them.
3. **Read the plan like a script:** who wants what, what goes wrong, how they react. `HIM` / `other` / `?` = who most likely speaks, guessed from left and right sound: prove it in the picture before a line carries the story. Look at the frames wherever it says LOUD without words.
4. **Choose:** `owncut.py cut "<title>" "27-28, 11-13, 16-18, 25-26+1.8, 27, 34-36"`: lines in the order you want, `+1.8` keeps what is seen after a line,
   `@41-43` takes raw seconds. It takes seconds, so try two or three versions. Cuts fall between words.
5. **Payoff first:** open on the main moment itself for about 2 seconds (flash + boom on its first frame), then a label that sends the viewer back
   (*One Minute Earlier*) and the story in order; the moment comes again, whole, in its place. Only if it means nothing without its set-up: open on the conflict.
6. **Pace** of Shorts that worked: 20-40 s, 5-10 pieces of 2-3 s, first word within 0.8 s, the end right after the last word, at most 2-4 pauses over
   half a second, and those show something.
7. `--final` on the version you keep (exact word times, slur check), then `build.py` as in Workflow A: our own headline, labels, sounds, music
   (example: [build_own_cut.py](examples/build_own_cut.py)). Put flashes and sounds on what is SEEN with `k.on(<raw second>)`. Without a reference
   `selfcheck.py` runs by itself: holes, words cut in half, picture and sound apart, no music, captions off the voice. It cannot tell whether the story is
   understood: look at the preview as a stranger would. **Open every picture in `work/full/` yourself first** (one per piece, at the real size): sharp face, no logo, chat or friends list, no text
   over text. A small preview hid a blurred face once. Then show the user the preview (`build.py --full`: at full size) before saving.

**Even with a reference** of the same moment, prefer an own cut: a reference shows the style. Follow its cut map slice by slice only when the user asks for a copy.
YouTube can limit reused clips without a real contribution of one's own.

## Slurs and other risky words
YouTube leaves slurs out of its captions **without any mark**, so clean captions prove nothing. `risk.py` (runs inside `job.py` and `owncut.py --final`) checks the
speech and the on-screen chat (Windows OCR, also n1gg3r-style spellings) and finds places where **somebody speaks and nobody wrote a word**. For those it makes
`work/LISTEN.html`: send it to the user and wait for "fine" or "cut it". `build.py --save` reads every second of the picture once more and refuses to save while
something is open. `risk.py "<title>" --ok 9.8` opens it, only on the user's word. Tiny chat and words under loud noise can be missed: never promise "clean".

## Learning
- `learn.py` compares the timeline you saved last with the one in the project now, compound clips opened, item by item: deleted,
  added, moved, resized, louder or quieter. It runs by itself before the timeline is emptied and writes `<jobs_dir>/_corrections/LOG.md`.
- A change the user made in two edits is a rule: write it down (in their copy of this file, "The user's own rules").
- **`mystyle.py` runs with it:** places, sizes, fonts, colours and animations of all texts, flash strength and length, effect volumes, music loudness and the
  webcam/gameplay placement of the newest reviewed video become the start of the next one (`_corrections/style.json`, `style_bank.json`). One changed item is an
  exception and is not learned; most items of a kind must have it. See it: `mystyle.py`; take one back: `mystyle.py --undo headline.y`. "Deleted in 2 videos
  in a row": leave it out or say why it is there. So leave out `y`, `alpha`, `dur` and volumes in a build unless this one video needs something else.
- `names.py` remembers names the recognition gets wrong, from the captions the user approved.
- If the user already emptied the timeline, their changes cannot be read. Offer to compare an export instead:
  `findcuts.py <export> <raw> --out <folder>`. Volumes cannot be read back from an export.

## Building blocks
- **Every pattern comes from `styles/`, never from a clip on the timeline.** Copying the user's compound clip once put the whole old video
  inside every new clip, and the timeline opened black.
- **Punch-ins and slow zooms** are measured in the reference and pre-rendered as a clip that follows them; setting `"zooms": false` leaves them out.
- **Fix a video the user already touched** with `Draft()`, change only that, `save(revision=True)`; never rebuild it.
- **Does not work in CapCut:** keyframes written by us (tested). **Not confirmed:** crop, masks, filters. Use one only as a test the user
  knows about, with the pre-rendered version ready. Black-and-white or tinted parts: pre-render a copy with ffmpeg.
- Fonts and animations in the starter bank come from CapCut's own effect cache. If one is missing on this PC, have the user apply it once
  in CapCut, then run `harvest()`.
- **First save on a new CapCut version:** save one tiny change, let the user open CapCut and confirm it, then build.

## Example style preset: gameplay-stream Shorts
One reviewed channel's look, held in `kit.py` and `styles/style_bank.json`. Use it, adapt it, or replace it with the user's own.
- **Picture:** 1080x1920, 30 fps, webcam on top (~38 %), gameplay below. Webcam layer scale 4.25, x 3.2472, y -0.3458, carries the sound (`k.finish()` raises a quietly recorded stream by itself, under -22 LUFS; `k.voice(1.4)` = your own number);
  gameplay layer scale 2.15, x 0, y -0.3182, volume 0 (for a raw with the webcam in the top left corner).
- **Headline**, whole video, on the seam: Title Case, one or two keywords in red, yellow or orange, ends " 💀"; y about 0.31, scale 0.696
  (long titles 0.64).
- **On-screen text is always ONE line** (headline and every label; not the captions). Never a second line, never a line break: a long text gets smaller
  letters, and if that is hard to read, fewer words. The code does it: `capdraft.one_line` measures the text with its real font, gives it a wide enough
  text box (`fixed_width`) and shrinks it only above 90 % (headline) or 80 % (labels) of the width; the build stops if a text would still break. Never set
  `fixed_width` to -1: without a box CapCut breaks the line before it scales the text, at any size. The preview cannot show this.
- **Captions:** at most 3 words, new caption at punctuation, y -0.613, scale 0.718. Exactly what is said; leave out a line only the
  reference's half-visible words support.
- **Annotation** (*Describes The Moment*, one coloured keyword): Type 1 in, held at least 1.3 s, y -0.435, **a typing sound on the
  same frame**. Game commands as the real command. **Event label** (*Leaves Call*): starts on its sound, Fade Out, no flash.
  **Sound label** (*Teleport*, *Bonk*): no animation, same frame as its sound. Never two labels back to back.
- **Flashes:** alpha 0.40, 0.37-0.40 s, fade out, soft white and coral ones too. **Every flash has a sound on the same frame, and no boom or sting without a flash.** On the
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
| `words.py`, `ytwords.py`, `names.py` | exact words on the timeline: YouTube's captions checked against our own recognition; names; caption text |
| `looks.py` | contact sheets and screen flashes |
| `sounds.py` | takes the raw's own sound out, finds the songs, takes them out, then finds the effects |
| `kit.py`, `capdraft.py` | the style as functions; the CapCut file writer |
| `preview.py`, `verify_saved.py` | side-by-side video; strict check. Both take a draft file or the word `project` |
| `learn.py`, `mystyle.py` | what the user changed; the newest style for the next build |
| `moments.py`, `streams.py` | best places of a stream (`--read FROM TO`: every word between two times); is there a new stream? |
| `stock.py` | clips kept ready for days without a stream: `next`, `feed`, `add`, `look`, `seen`, `drop`, `taste`, `label`; no word: how many are left |
| `owncut.py`, `selfcheck.py` | our own cut: numbered lines, cut map; strict check without a reference |
| `risk.py` | slurs and risky words; the gate before saving |
| `overlays.py` | drawn jokes for `k.overlay`: arrow, poster, stamp, counter |
| `compound.py` | webcam + gameplay as one compound clip |
| `sfxbank.py`, `songcheck.py`, `tint.py` | unknown effects; is a song one unbroken bed? which flashes were really added? |
| `parts.json` | every part of the skill the review asks for; a new part gets a line here |
| `publish.py`, `results.py` | checks an export and prepares the upload text (`job.py` does it by itself before the next edit); how the Shorts did, each linked to its edit by the title ([upload.md](references/upload.md)) |
| `reg.py`, `media_tools.py` | measure a new layout; look at any video |
| `settings.py`, `ddcore.py` | per-user settings; shared decoding and matching |

All times are container times (what CapCut plays), so nothing needs shifting. To try something without touching the project, set
`CAPCUT_TEST_DRAFTS` to a folder that holds a copy of the draft folder.

## The user's own rules
(add what their corrections teach, newest first)
