"""Words drawn over a 1080x1920 frame: headline, captions and part names, timed by audio/beats.json."""
import os
import sys
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shots import B, FPS, HEAD_END, POP, W  # noqa: E402

FONTS = ("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
ORANGE = (255, 186, 110)                  # FFBA6E
CAPTION_Y, NAME_Y, HEAD_Y = 1385, 1288, 390
# part name, from, to
NAMES = [("piston", W(5, "a piston"), W(5, "crankshaft") - .06),
         ("crankshaft", W(5, "crankshaft"), W(5, "Like a leg") + .35),
         ("flywheel", W(7, "flywheel"), W(7, "and it hates")),
         ("valves", POP - .40, W(9, "Burnt gas out") - .07),
         ("camshaft", W(11, "a camshaft"), W(11, "each door") - .06),
         ("belt", W(16, "so a belt"), W(16, "camshaft at half")),
         ("water", W(20, "So water") + .10, W(20, "carries") + .3)]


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
def layer(kind, text):
    """One piece of text on a clear full-size layer, with its shadow."""
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    a, b = ImageDraw.Draw(im), ImageDraw.Draw(sh)
    if kind == "head":
        size = 82
        rows = [(x, HEAD_Y + (k - .5) * 96, size, (255, 255, 255), 0) for k, x in enumerate(headline_lines(text, size))]
        blur, dark = 14, 215
    elif kind == "caption":
        rows, blur, dark = [(text, CAPTION_Y, 76, (255, 255, 255), 7)], 9, 170
    else:
        rows, blur, dark = [(text, NAME_Y, 66, ORANGE, 5)], 9, 170
    for x, y, size, col, edge in rows:
        while font(size).getlength(x) > 980:
            size -= 2
        b.text((540, y + 4), x, font=font(size), fill=(4, 8, 16, dark), anchor="mm", stroke_width=max(edge, 6), stroke_fill=(4, 8, 16, dark))
        a.text((540, y), x, font=font(size), fill=(*col, 255), anchor="mm", stroke_width=edge, stroke_fill=(8, 13, 24, 255))
    return Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)), im)


def items(f):
    """(kind, text, opacity) shown on frame f."""
    t = f / FPS + 1e-6
    out = []
    if t < HEAD_END:
        out.append(("head", B["headline"], min(1, (HEAD_END - t) / .15)))
    out += [("caption", c["text"], 1) for c in B["captions"] if c["start"] <= t < c["end"]][-1:]
    out += [("name", n, min(1, (t - a + .034) / .1, (b - t) / .1)) for n, a, b in NAMES if a <= t < b]
    return out


def draw(im, f):
    """Frame image of any size -> 1080x1920 RGB with its words."""
    if im.size != (1080, 1920):
        im = im.convert("RGB").resize((1080, 1920), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.6, 45, 2))
    im = im.convert("RGBA")
    for kind, text, op in items(f):
        la = layer(kind, text)
        if op < 1:
            la = la.copy()
            la.putalpha(la.getchannel("A").point(lambda v: int(v * op)))
        im = Image.alpha_composite(im, la)
    return im.convert("RGB")
