# Before and after the upload

**Only when the user asks for that exact video.** Confirm title, description, time and channel first. Nothing in this skill uploads by itself.

**The file** is the user's own export from CapCut, never the preview. `publish.py "<job>"` finds it (setting `exports`), proves by its sound that it is this
Short, and checks size, length, black start, bitrate, open slur places and typing mistakes in the title -> `work/upload.md`. Everything under FIX FIRST comes
before the upload. Read the title aloud yourself too.

**Export settings to tell the user with every save (the build prints them):** 2K (1440x2560), 60 fps, H.264, bitrate "Higher" or Customized 24000 kbit/s. CapCut's "recommended" gave 4-6 Mbit/s at 1440p and 60 fps; YouTube
asks for about 24.

**Rights:** name the creator and link the stream. Music can draw a claim: say which songs are in the video.

## What held a Short back
`results.py` reads the public numbers of `my_channel` (`--saved` asks YouTube nothing). After an upload: `results.py --add "<job>" <link>`. Two numbers are only
in YouTube Studio (the Short > Insights > Engagement); note them two days after the upload with `results.py --studio <link> <stayed> <viewed>`:

| | target | what it judges |
|---|---|---|
| Stayed to watch | 70 % or more | the OPENING |
| Average percentage viewed | 85 % or more | LENGTH and pace |

- Measured on 14 Shorts of one gaming channel: all 7 good ones met both, each of the 7 weak ones missed one. A small sample: use it as a hint.
- The same stream moment had 57 % stayed with a copied cut and 79 % with an own cut that opened on the payoff (a slur was also cut out of the second one).
- Shorts of 20-40 s were watched to 92-113 %; three of four longer than 45 s only to 64-78 %.
- YouTube shows a new Short to a small group first; weak ones stop there within a day. With under a hundred views the percentages are rough.
- Do not promise views, and do not delete and re-upload on your own.
