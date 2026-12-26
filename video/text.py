"""Words drawn over a 1080x1920 frame: headline and captions, timed by audio/beats.json."""
import os
import re
import sys
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shots import B, FPS, HEAD_END, shot_of  # noqa: E402

FONTS = ("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
ORANGE = (255, 186, 110)                  # FFBA6E
CAPTION_Y, HEAD_Y = 1385, 390
# the spoken name of a part is orange while it arrives: line number -> words
PART_WORDS = {5: ("piston", "crankshaft"), 7: ("flywheel",), 9: ("valves", "valve"), 11: ("camshaft",), 16: ("belt",), 20: ("water", "wata")}


def use(path):
    """Take the words from another timeline of the same length (the second-voice cut)."""
    global B
    import json
    new = json.load(open(path))
    assert new["frames"] == B["frames"]
    B = new
    layer.cache_clear()



def line_of(c):
    return max((b["n"] for b in B["beats"] if b["start"] - .05 <= c["start"]), default=1)


def pieces(text, n):
    """Caption split into (piece, orange?) with punctuation left white."""
    out = []
    for w in re.split(r"([A-Za-z']+)", text):
        if w:
            out.append((w, w.lower() in PART_WORDS.get(n, ())))
    return out


@lru_cache(maxsize=8)
def font(size):
    return ImageFont.truetype(next(f for f in FONTS if os.path.exists(f)), size)


def headline_lines(text, size, width=940):
    """Fewest lines that fit, split as evenly as possible."""
    w, f = text.split(), font(size)
    for n in (1, 2, 3):
        if n == 1:
            opts = [[text]]
        else:
            opts = [[" ".join(w[:i]), " ".join(w[i:])] for i in range(1, len(w))]
        best = min(opts, key=lambda o: max(f.getlength(x) for x in o))
        if max(f.getlength(x) for x in best) <= width:
            return best
    return best


@lru_cache(maxsize=64)
def layer(kind, text, line=0):
    """One piece of text on a clear full-size layer, with its shadow."""
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    a, b = ImageDraw.Draw(im), ImageDraw.Draw(sh)
    if kind == "head":
        size = 82
        rows = [(x, HEAD_Y + (k - .5) * 96, size, (255, 255, 255), 0) for k, x in enumerate(headline_lines(text, size))]
        blur, dark = 14, 215
    else:
        rows, blur, dark = [(text, CAPTION_Y, 76, (255, 255, 255), 7)], 9, 170
    for x, y, size, col, edge in rows:
        while font(size).getlength(x) > 980:
            size -= 2
        b.text((540, y + 4), x, font=font(size), fill=(4, 8, 16, dark), anchor="mm", stroke_width=max(edge, 6), stroke_fill=(4, 8, 16, dark))
        a.text((540, y), x, font=font(size), fill=(*col, 255), anchor="mm", stroke_width=edge, stroke_fill=(8, 13, 24, 255))
        at, done = 540 - font(size).getlength(x) / 2, ""
        for piece, orange in pieces(x, line) if kind == "caption" else ():
            if orange:                                     # same place, other colour, no second outline
                a.text((at + font(size).getlength(done), y), piece, font=font(size), fill=(*ORANGE, 255), anchor="lm")
            done += piece
    return Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)), im)


def items(f):
    """(kind, text, opacity) shown on frame f."""
    t = f / FPS + 1e-6
    out = []
    if t < HEAD_END:
        out.append(("head", B["headline"], min(1, (HEAD_END - t) / .15)))
    out += [("caption", c["text"], 1, line_of(c)) for c in B["captions"] if c["start"] <= t < c["end"]][-1:]
    return out


TALL = {"piston", "bottom", "flywheel", "wind_down", "doors", "breathe", "weak", "cam", "strokes", "belt", "lurch", "lurch2"}


def draw(im, f, wide=False):
    """Frame image of any size -> 1080x1920 RGB with its words; wide=True gives the 1080x1350 cut, whose window sits
    higher in the shots of the tall one-cylinder machine (it only changes on cuts)."""
    if im.size != (1080, 1920):
        im = im.convert("RGB").resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.6, 45, 2))
    top = 0
    if wide:
        y = 130 if shot_of(f) in TALL else 285
        im, top = im.crop((0, y, 1080, y + 1350)), 285
    im = im.convert("RGBA")
    for kind, text, op, *line in items(f):
        la = layer(kind, text, *line)
        if wide:
            k = top - (28 if kind == "head" else 135 if shot_of(f) == "belt" else 0)      # clear of the small belt wheel
            la = la.crop((0, k, 1080, k + 1350))
        if op < 1:
            la = la.copy()
            la.putalpha(la.getchannel("A").point(lambda v: int(v * op)))
        im = Image.alpha_composite(im, la)
    return im.convert("RGB")
