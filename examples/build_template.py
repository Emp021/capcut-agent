"""Copy this file into the job folder as build.py and change only the decisions. Run: job.py first, then
   python -X utf8 build.py            -> work/draft.json, work/preview.mp4, strict check (CapCut is not touched)
   python -X utf8 build.py --save     -> the same, then saved into the CapCut project (CapCut closed)
   Webcam + gameplay arrive as one compound clip, ready for HD enhance. --flat: as two open layers (only if CapCut shows it empty)"""
import sys
from pathlib import Path
sys.path.insert(0, r"SKILL/scripts")               # the folder this skill is in
from kit import Kit, WHITE, RED, ORANGE, GREEN

k = Kit(Path(__file__).parent)
k.base(mute=[])                                   # [(from, to)] only for a moment that must not be heard
k.captions("""paste work/captions.txt here (every {a=b?} and ?? decided), | = new caption, ^ = keep together""")
k.headline(("Red Word", RED), (" White Words ", WHITE), ("Orange Word", ORANGE))      # on-screen text is always ONE line; too long = smaller by itself
# k.annotation(0, 1.3, ("*Doing ", WHITE), ("Something", RED), ("*", WHITE))
# k.flash(8.63); k.sfx(8.63, "vine-boom")     # flash and sound on the same frame; strength, length and volume = the user's latest
# import overlays as o; k.overlay(o.arrow("THIEF", at=(545, 1200)), 4.0, 1.5)     # also o.poster, o.stamp, o.counter; a sound on the same frame
# k.ad()                                      # only a paid clip: #ad from the first second
# k.song("Chopin Nocturne", start=0.0, song_time=0.0, volume=.12)
k.review(                                         # every part of the skill gets an answer, or nothing is saved ("no: why" = this clip does not need it); the list: scripts/parts.json
    story="", hook="", looked="",                 # always: the story in one sentence; the opening and why it won; what you saw on the preview at every cut, label and flash
    payoff="", flash="", funny="", label="", event="", seen="", drawn="")
# k.fine("part of a line under NEEDS A LOOK", "why it is right as it is")
k.finish(save="--save" in sys.argv, compound="--flat" not in sys.argv)
