"""Worked example, version 3: a Short of our own, no reference (see showcase/version-3/own-cut.png in the repository).
   job.py "Never Trust Free Gifts" --stream <link> --start 2:21:42 --end 2:22:47
   owncut.py cut "Never Trust Free Gifts" "27-28, 11-13, 16-18, 22-23, 25-26+1.8, 27, 34-36" --final
   python -X utf8 build.py            -> preview + self check          build.py --save -> into CapCut (CapCut closed)
The opening is the payoff (lines 27-28), then a label sends the viewer back, then the story in order. Effects and songs come from your own library."""
import sys
from pathlib import Path
sys.path.insert(0, r"SKILL/scripts")               # the folder this skill is in
from kit import Kit, WHITE, RED, ORANGE, GREEN

k = Kit(Path(__file__).parent)
k.base()
k.captions("What?!| Damn, bro.| Two Times In A Row?!| Whoa!| This Is A| Bakery Shop.| Purrfect Told Me| To Make This.| The Cakes And| Everything.| Whoa!| And Here We| Got Also Your| Gifts Inside.| We Have Two| Dragon Heads.| Oh My Gosh!| Thank You.| And Right Here| Is My Block| Of Netherite.| Also, Okay,| One More Thing.| What?!| Damn, bro.| The Heck Is| This, bro?| The Whole Advent| Calendar Was A| Trap?| Are You Serious?!")
k.headline(("Never Trust ", WHITE), ("Free Gifts", RED), (" 💀", WHITE))
k.flash(.1); k.sfx(.1, "vine-boom")
k.annotation(2.5, 1.4, ("*One Minute ", WHITE), ("Earlier", RED), ("*", WHITE)); k.sfx(2.5, "Typing", src=.133, dur=.5)
for t in (k.on(52.6), k.on(62.75)): k.flash(t, "lightcoral"); k.sfx(t, "S_pop sound.MP3", src=.057, dur=.23)
DEATH = k.on(66.8); k.flash(DEATH); k.sfx(DEATH, "vine-boom")
k.annotation(28.5, 1.45, ("*It Was A ", WHITE), ("Setup", RED), ("*", WHITE)); k.sfx(28.5, "Typing", src=.133, dur=.5)
k.song("Sneaky Snitch", volume=.157)
k.review(story="he takes a free gift, reads it, and the giver kills him: never trust free gifts", hook="his What?! at the death screen, stronger than the shop tour and the thank-you",
         looked="all nine cuts sit between words, both labels are readable, the flash is on the frame he dies", payoff="opens on the death screen for 2.3 s, then One Minute Earlier",
         flash="the death and both gifts", funny="no: the death sting and the pops already carry it", label="It Was A Setup explains why he died", event="no: nobody leaves, teleports or is banned here", seen="gifts and death with k.on")
k.finish(save="--save" in sys.argv, compound="--flat" not in sys.argv)
