"""Worked example: the decisions of one real Short ("Must've Been The Wind", 20.2 s, 9 cuts), nothing else.
job.py found the cuts, words, song, flash and boom; kit.py holds the look. This is what is left for the agent to decide.
Song and effect names = the start of a file name in your media library. Run it from the job folder (see build_template.py)."""
import sys
from pathlib import Path
sys.path.insert(0, r"SKILL/scripts")               # the folder this skill is in
from kit import Kit, WHITE, RED, GREEN

k = Kit(Path(__file__).parent); k.base()
k.captions("""You know what,| that just inspired me. I want to join| his movement and| help clean the server. And if that| inspired you too, Teleport to me. I say we|
start off by| cleaning this PvP hole. Everybody,^ teleport. All right,^ everybody.""")
k.captions([("Get", 17.13), ("in", 17.23), ("there,", 17.33, 17.49), ("get", 17.49), ("in", 17.55), ("there!", 17.65, 17.95)])      # shouting: timed by hand
k.headline(("Must've Been The ", WHITE), ("Wind", RED), (" \U0001F480", WHITE), y=.308)
k.annotation(8.9, 1.1, ("/Tp Auto: ", GREEN), ("On", RED)); k.sfx(8.9, "Typing", 1.334, .133, .6)       # label + typing sound on the same frame
k.flash(17.8); k.sfx(17.8, "vine-boom", .38, dur=1.2)                                                   # flash + boom on the same frame
k.song("Chopin Nocturne", start=0, song_time=.876, volume=.5)
k.finish(save="--save" in sys.argv)
