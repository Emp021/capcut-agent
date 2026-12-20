"""Worked example: a complete, user-reviewed build script (one real 29.6 s Short, split facecam/gameplay layout).

Copy it to build_<name>.py for a new job and replace CUTS, captions, labels, flashes, SFX and music with that job's
values. Every number here came out of the workflow in SKILL.md (cutmap/refine_cuts, sfx_scan, music_scan, ...).
The file names under LIB are the ones in the author's media library - use your own.

usage: python build_flagged.py <raw clip> [--dry]      (--dry prints the captions and saves nothing)
"""
import os, sys, re, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from capdraft import Draft, title_case
import settings

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if not args: raise SystemExit(__doc__)
RAW = args[0].replace("\\", "/")
LIB = str(settings.LIBRARY).replace("\\", "/") + "/"
DRY = "--dry" in sys.argv
END = 29.6

# refine_cuts.py (audio) + frame matching for the fast-forward; timeline time == reference time
CUTS = [(0.0000, 2.2667, 7.9914), (3.4000, 5.2333, 24.6580), (5.2333, 7.8333, 27.0914), (7.8333, 9.0000, 30.3414),
        (9.0000, 10.0333, 33.3414), (10.0333, 10.6000, 34.4748), (10.6000, 12.5333, 36.9748), (12.5333, 13.9000, 37.5414),
        (13.9000, 14.8667, 37.9914), (14.8667, 16.8000, 38.1080), (16.8000, 18.7667, 39.9248), (18.7667, 19.2667, 39.9914),
        (19.2667, 22.4667, 40.0580), (22.4667, 24.3667, 40.6580), (24.3667, 25.0333, 41.2414), (25.0333, 25.5667, 41.5080),
        (25.5667, 26.4333, 42.4748), (26.4333, 28.3667, 43.1414), (28.3667, 29.6000, 43.5080)]
# *10X SPEED*: the reference fast-forwards raw 10.258 -> ~27.26 inside ref 2.267-3.400 (frame-matched, ~15x)
FAST = (2.2667, 3.4000, 10.2581, 15.0)

d = Draft()
d.clear_tracks()
FACE = dict(scale=4.25, x=3.2472222222222222, y=-0.3458333333333333)
GAME = dict(scale=2.15, x=0.0, y=-0.3182291666666667)
face = d.add_track("video", "Facecam"); game = d.add_track("video", "Gameplay")
segs = sorted(CUTS + [FAST[:3]])
for c in segs:
    rs, re_, off = c
    if c == FAST[:3]:
        d.add_video(face, RAW, rs, re_ - rs, off, volume=0.0, speed=FAST[3], **FACE)   # sped-up speech muted, music carries it
        d.add_video(game, RAW, rs, re_ - rs, off, volume=0.0, speed=FAST[3], **GAME)
    else:
        d.add_video(face, RAW, rs, re_ - rs, rs + off, **FACE)
        d.add_video(game, RAW, rs, re_ - rs, rs + off, volume=0.0, **GAME)

# ---- captions: reference whisper words (timeline time) with fixes from CapCut's captions + the reference frames ----
W = [("This", 0.00), ("guy's", 0.18), ("apparently", 0.36), ("cheating", 0.62), ("for", 0.86), ("finding", 1.14), ("bases.", 1.40, 2.20),
     ("Okay,", 3.42), ("looks", 3.78), ("legit", 3.98), ("so", 4.34), ("far.", 4.64, 5.10),
     ("Oh", 5.58), ("my", 5.92), ("god,", 6.20), ("bro.", 7.02, 7.50),
     ("Wait,", 7.94), ("what?", 8.24, 8.70), ("Meow", 8.75, 9.90), ("Meow", 9.93, 10.55),
     ("Yo,", 11.72), ("bro,", 12.14), ("how", 12.48), ("did", 12.70), ("you", 12.78), ("get", 12.88), ("on", 12.98), ("the", 13.08),
     ("cheaters", 13.20), ("list?", 13.46, 13.72), ("*Haha*", 13.73, 14.25),
     ("Bro,", 14.30), ("I", 14.56), ("was", 14.62), ("just", 14.72), ("constantly", 14.86), ("Re-Logging,", 15.24), ("bro.", 15.94, 16.45),
     ("Alright,", 17.40), ("bro,", 17.74), ("you're", 17.92), ("getting", 18.34), ("banned.", 18.46), ("I'm", 18.82), ("sorry.", 18.92, 19.30),
     ("No,", 19.38), ("no,", 19.60), ("no,", 19.72), ("no,", 19.96), ("no.", 20.12, 20.30),
     ("Bro,", 20.32), ("you", 20.54), ("can't", 20.62), ("pretend", 20.90), ("to", 21.00), ("cheat.", 21.14, 21.35),
     ("You're", 21.36), ("getting", 21.40), ("banned.", 21.50), ("That's", 21.82), ("against", 21.90), ("the", 22.02), ("rules.", 22.16, 22.45),
     ("Bro,", 22.50), ("that's", 23.00), ("90", 23.25), ("day", 23.50), ("ban.", 23.75, 24.20),          # whisper heard "against the rules" again
     ("Wait,", 24.50), ("what?", 24.82, 25.05), ("Yeah.", 25.10, 25.55),
     ("Did", 25.60), ("you", 25.66), ("not", 25.72), ("read", 25.84), ("the", 25.94), ("rules?", 26.06, 26.45),
     ("You", 26.54), ("can't", 26.60), ("ban", 26.88), ("me", 27.00), ("if", 27.18), ("I'm", 27.28), ("not", 27.36), ("on", 27.48),
     ("the", 27.58), ("server.", 27.68, 28.03),                                                        # whisper's "kid" isn't said
     ("Oh.", 28.48, 28.70), ("*Haha*", 28.73, END)]
words = []
for i, w in enumerate(W):
    s = w[1]; e = w[2] if len(w) > 2 else (W[i + 1][1] if i + 1 < len(W) else END)
    t = w[0] if w[0].startswith(("*", "Re-")) else title_case(w[0])
    words.append((t, s, max(e, s + 0.1)))
cap = d.add_track("text", "Captions"); caps, chunk = [], []
def flush():
    if chunk:
        cs, ce = chunk[0][1], chunk[-1][2]
        caps.append((cs, max(ce, cs + 0.25), [(w, s - cs, e - cs) for w, s, e in chunk])); chunk.clear()
for w, s, e in words:
    solo = w.startswith("*") or w == "Meow"
    if chunk and (len(chunk) >= 4 or s - chunk[-1][2] > 0.45 or solo or chunk[-1][0].startswith("*") or chunk[-1][0] == "Meow"): flush()
    chunk.append((w, s, e))
    if re.search(r"[.?!,]$", w): flush()          # never run a caption across a sentence/clause end
flush(); caps.sort()
for i, (cs, ce, ws) in enumerate(caps):
    nxt = caps[i + 1][0] if i + 1 < len(caps) else END
    end = min(max(ce, cs + 0.3), nxt, END)
    d.add_caption(cap, cs, end - cs, ws)
d.fix_caption_overlaps(cap)

# ---- headline + annotations (banked styles) ----
WHITE, YELLOW, RED, GREEN = "#ffffff", "#ffde00", "#ff0000", "#22ff22"
hl = d.add_track("text", "Headline")
d.add_styled("headline", hl, 0.0, END, runs=[("Bro's ", WHITE), ("Friend", YELLOW), (" Got ", WHITE), ("Flagged", RED), (" 💀", WHITE)])
an = d.add_track("text", "Annotations"); an2 = d.add_track("text", "Annotations 2")
ANN = [  # (track, at, dur, role, runs, y, scale)
    (an, 2.267, 1.133, "annotation", [("*10X Speed*", WHITE)], None, None),
    (an2, 2.500, 1.000, "annotation", [("*No ", WHITE), ("Sus", RED), (" Movements*", WHITE)], -0.40, None),
    (an, 6.750, 1.700, "annotation", [("*Recognizes His ", WHITE), ("Voice", YELLOW), ("*", WHITE)], None, None),
    (an, 10.700, 0.700, "annotation", [("/Survival", GREEN)], None, 0.644),
    (an, 28.033, 0.467, "event_label", [("*Disconnects*", RED)], None, None),
]
for tr, at, dur, role, runs, y, sc in ANN:
    d.add_styled(role, tr, at, dur, runs=runs, y=y, scale=sc)

# ---- flashes (banked) — reference: green 4.133, red 16.133 / 19.367 / 28.033; + my reaction beat "Oh My God" ----
fl = d.add_track("video", "Flashes")
# user fix 2026-12-02: no flash on the *Disconnects* event label (28.033) — label + Discord Leave carry it
FLASH = [(4.133, "flash_green"), (6.200, "flash_red"), (16.133, "flash_red"), (19.367, "flash_red")]
for at, role in FLASH:
    d.add_styled(role, fl, at, 0.367)

# ---- SFX (sfx_scan on residual.py's added layer; each starts on its flash/label frame) ----
SUS = LIB + "5 + Suspense Sound Effects No Copyright (Free To Use For Video Editing) #videoediting #soundeffects_0_23.mp4"
BOOM = LIB + "vine-boom-392646.mp3"
sfx = d.add_track("audio", "SFX")
for at, f, src, dur, vol in [
    (4.133, LIB + "S_correct ans .mp3", 0.367, 0.80, 1.0),          # green flash ("looks legit so far")
    (5.152, LIB + "S_click shutter .mp3", 0.257, 0.40, 1.0),        # added-layer 0.68, on the cut to the friend
    (6.200, SUS, 2.10, 2.00, 0.354),                                # my flash pair on "God"
    (16.133, BOOM, 0.035, 0.90, 0.38),                              # added-layer 0.95 (16.212 @ src 0.114), started on the flash
    # user fix 2026-12-02: the reference's unflashed booms at 17.23 / 18.287 deleted — no impact hit without a flash
    (19.367, SUS, 2.133, 1.767, 0.354),                             # "No, no, no" red flash (reference sting lands here)
    (28.033, LIB + "Discord Leave Call Sound Effect #sfx_0_1.mp4", 0.184, 0.70, 0.70),   # 0.89 (28.079 @ 0.230), on flash
    (28.733, LIB + "S_pop sound.MP3", 0.057, 0.23, 0.40),           # 0.44, *Haha*
]:
    d.add_audio(sfx, f, at, dur, src, vol)
TYP = LIB + "Typing - Sound effect  ( download )_0_8.mp4"
typ = d.add_track("audio", "Typing"); typ2 = d.add_track("audio", "Typing 2")
for tr, at, dur, role, runs, y, sc in ANN:
    if role == "annotation":
        d.add_audio(typ2 if tr is an2 else typ, TYP, at, min(0.6, dur), 0.133, 1.334)

# ---- music: Investigations + Sneaky Fingers verified in the added layer; opening bed from the library ----
MUSIC = [  # (at, end, file, srcStart, volume)
    (0.0, 7.58, "Sneaky Snitch (Kevin MacLeod) - Background Music (HD)_0_137.mp4", 0.0, 0.159),   # reference song ("Quality Effects" - VMAK NATION per Shazam) not findable
    (7.58, 16.133, "Investigations (Kevin MacLeod) - Gaming Background Music (HD)_0_95.mp4", 0.0, 0.159),  # match 0.58-0.93 @ 8-11 s, continued to the flash
    (16.99, 28.033, "Sneaky Fingers - T. Morri.mp3", 0.0, 0.16),     # Shazam x5 + match 0.46-0.82 @ 20-26 s, run to the disconnect
]
mus = d.add_track("audio", "Music")
for at, end, f, src, vol in MUSIC:
    d.add_audio(mus, LIB + f, at, end - at, src, vol)

if DRY:
    for cs, ce, ws in caps: print(f"{cs:6.2f}-{ce:6.2f}  {' '.join(w for w, _, _ in ws)}")
else:
    print(json.dumps(d.save(), indent=1, ensure_ascii=False))
