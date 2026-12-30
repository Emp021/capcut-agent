"""overlays.py : funny pictures drawn over the video, for k.overlay(). Everything is drawn here or cut out of the real footage, never made by an AI.

    import overlays as o
    k.overlay(o.arrow("THIEF", at=(545, 1200)), 4.0, 1.5)                          # red circle round something, arrow and a word
    k.overlay(o.poster(k.shot(12.4, box=(580, 285, 320, 290)), "PLAYER 506", "stole my best one"), 6.0, 2)      # wanted poster with a real frame of the raw
    k.overlay(o.stamp("PROMISED"), 9.2, 1)        k.overlay(o.counter("3x", "LEAVING"), 9.2, 2, layer="Counter")
All places are canvas pixels (1080 x 1920). The user liked the arrow, the poster and the stamp, and deleted a padlock and an ice frame (29 Dec 2026).
One joke at a time, 1-2 s each, with a sound on the same frame.
"""
import json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

RED = (225, 0, 0, 255)


def font(size, serif=False):
    """the letters of the user's own labels, else a bold font of the PC"""
    import capdraft as c
    L = []
    if not serif:
        try: L = [c.expand(json.loads(m["content"])["styles"][0]["font"]["path"]) for k, m in c.load_bank()["annotation"]["mats"] if k == "texts"]
        except (KeyError, IndexError, StopIteration): pass
    for p in [*L, *(["C:/Windows/Fonts/georgiab.ttf"] if serif else []), "C:/Windows/Fonts/ariblk.ttf", "DejaVuSans-Bold.ttf"]:
        try: return ImageFont.truetype(str(p), int(size))
        except OSError: continue
    return ImageFont.load_default(int(size))


def canvas(w=1080, h=1920): return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def fit(text, size, wide, serif=False):
    f = font(size, serif); w = f.getlength(text); return f if w <= wide else font(size * wide / w, serif)


def shadow(im, r=12, dx=6, dy=10):
    out = canvas(*im.size); out.paste(Image.new("RGBA", im.size, (0, 0, 0, 170)), (dx, dy), im.getchannel("A")); out = out.filter(ImageFilter.GaussianBlur(r)); out.alpha_composite(im); return out


def put(p, at, turn=0):
    """a small picture on the whole canvas, its middle at `at`, never cut off at the edge"""
    p = p.rotate(turn, expand=True, resample=Image.BICUBIC) if turn else p; c = canvas(); x, y = (int(min(max(8, q - n / 2), m - n - 8)) for q, n, m in ((at[0], p.width, 1080), (at[1], p.height, 1920))); c.alpha_composite(p, (max(0, x), max(0, y))); return shadow(c)


def arrow(text, at, size=100, side=None):
    """circle of `size` px round `at`, an arrow to it and a word; side = "left" / "right" the word stands on (else where there is room)"""
    c = canvas(); g = ImageDraw.Draw(c); x, y = at; s = {"left": -1, "right": 1}.get(side, -1 if x > 540 else 1); g.ellipse((x - size, y - size * 1.15, x + size, y + size * 1.15), outline=RED, width=13)
    b = (x + s * size * 1.05, y - size * .8); a = (min(max(b[0] + s * 190, 130), 950), max(b[1] - 160, 130)); t = math.atan2(b[1] - a[1], b[0] - a[0]); u, n = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t)); P = lambda q, l, w: (q[0] + u[0] * l + n[0] * w, q[1] + u[1] * l + n[1] * w)
    pts = [P(a, 0, 15), P(b, -70, 15), P(b, -70, 48), b, P(b, -70, -48), P(b, -70, -15), P(a, 0, -15)]; g.polygon(pts, fill=RED); g.line(pts + [pts[0]], fill="white", width=6, joint="curve")
    f = fit(text, 84, 520); w = f.getlength(text) / 2 + 14; g.text((min(max(a[0], w), 1080 - w), a[1] - 52), text, font=f, fill=RED, anchor="mm", stroke_width=8, stroke_fill="white"); return shadow(c, 8, 4, 6)


def poster(face, name, line="", head="WANTED", stamp_text=None, at=(770, 1112), turn=-5):
    """face = a picture (k.shot) or a path to one"""
    p = Image.new("RGBA", (400, 480), (236, 208, 150, 255)); g = ImageDraw.Draw(p); ink = (62, 36, 14); face = Image.open(face) if isinstance(face, (str, Path)) else face
    g.rectangle((8, 8, 391, 471), outline=ink, width=5); g.text((200, 52), head, font=fit(head, 74, 360, True), fill=ink, anchor="mm"); im = ImageOps.fit(face.convert("RGB"), (320, 290))
    p.paste(ImageOps.colorize(ImageOps.autocontrast(im.convert("L"), cutoff=3), (45, 25, 8), (250, 228, 180)), (40, 96)); g.rectangle((40, 96, 360, 386), outline=ink, width=4); g.text((200, 415), name, font=fit(name, 42, 360, True), fill=ink, anchor="mm"); g.text((200, 450), line, font=fit(line or " ", 27, 360, True), fill=ink, anchor="mm")
    if stamp_text: s = _stamp(stamp_text, 460).rotate(18, expand=True, resample=Image.BICUBIC); big = canvas(520, 560); big.alpha_composite(p, (60, 40)); big.alpha_composite(s, (max(0, 260 - s.width // 2), max(0, 270 - s.height // 2))); p = big
    return put(p, at, turn)


def _stamp(text, wide):
    s = canvas(wide, 150); q = ImageDraw.Draw(s); q.rounded_rectangle((8, 8, wide - 9, 141), 16, outline=RED, width=11, fill=(255, 255, 255, 90)); q.text((wide / 2, 76), text, font=fit(text, 72, wide - 60), fill=RED, anchor="mm"); return s


def stamp(text, at=(540, 1180), turn=12, wide=560): return put(_stamp(text, wide), at, turn)


def counter(number, text, at=(860, 930)):
    """a small card: a word and a number that goes up; lay the next one where this one ends"""
    p = canvas(330, 150); g = ImageDraw.Draw(p); g.rounded_rectangle((4, 4, 325, 145), 24, fill=(255, 255, 255, 255), outline=(20, 20, 20, 255), width=6); g.text((165, 40), text, font=fit(text, 40, 290), fill=(20, 20, 20, 255), anchor="mm"); g.text((165, 98), number, font=fit(number, 76, 290), fill=RED, anchor="mm"); return put(p, at)
