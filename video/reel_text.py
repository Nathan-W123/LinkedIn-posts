"""Reel text: headline, timed word captions and equations, all from reel_beats.json and reel_text.json.
One block, centred: equation (or headline) directly above the captions at y 1385. 1080x1920."""
import json
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from add_text import equation, FONTS

HERE = Path(__file__).resolve().parent
W, H, YC, MAXW = 1080, 1920, 1385, 780          # MAXW keeps text left of Instagram's buttons
BEATS, EXTRA = json.loads((HERE / "reel_beats.json").read_text()), json.loads((HERE / "reel_text.json").read_text())


def _layer(alpha, color, blur=9, dark=.75):
    """Premultiplied RGBA float layer with a soft dark halo."""
    pad = cv2.dilate(alpha, np.ones((5, 5)))
    sh = np.clip(cv2.GaussianBlur(pad, (0, 0), blur) * 1.5, 0, 1) * dark
    return np.dstack([alpha[..., None] * np.array(color, np.float32) / 255, alpha + sh * (1 - alpha)]).astype(np.float32)


@lru_cache(None)
def words(text, size, y, font="Inter-ExtraBold.otf", stroke=7):
    """White bold text, dark outline, centred; several lines split on newline; y = centre of the last line."""
    f = ImageFont.truetype(FONTS + font, size); lines = text.split("\n"); d = ImageDraw.Draw(Image.new("L", (4, 4)))
    while max(d.textlength(l, font=f) for l in lines) > MAXW: size -= 2; f = ImageFont.truetype(FONTS + font, size)
    fill, edge = Image.new("L", (W, H)), Image.new("L", (W, H))
    for i, l in enumerate(lines):
        p = (W / 2, y - (len(lines) - 1 - i) * size * 1.14)
        ImageDraw.Draw(fill).text(p, l, font=f, fill=255, anchor="mm"); ImageDraw.Draw(edge).text(p, l, font=f, fill=255, anchor="mm", stroke_width=stroke, stroke_fill=255)
    a, e = (np.asarray(x, np.float32) / 255 for x in (fill, edge)); out = _layer(a, (255, 255, 255))
    out[..., 3] = np.maximum(out[..., 3], np.maximum(a, e * .95)); return _crop(out)


@lru_cache(None)
def formula(tex, em, bottom):
    a = equation(tex, em)
    if a.shape[1] > MAXW: a = equation(tex, em * MAXW / a.shape[1])
    full = np.zeros((H, W), np.float32); x, y = (W - a.shape[1]) // 2, bottom - a.shape[0]
    full[y:y + a.shape[0], x:x + a.shape[1]] = a; return _crop(_layer(full, (0xFF, 0xBA, 0x6E), 14, .9))


def _crop(l):
    ys, xs = np.nonzero(l[..., 3] > .004); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return y0, x0, l[y0:y1, x0:x1].copy()


def _put(im, layer, k):
    if k <= 0: return
    y, x, l = layer; r = im[y:y + l.shape[0], x:x + l.shape[1]]; r *= 1 - l[..., 3:] * k; r += l[..., :3] * 255 * k


def ramp(s, a, b, f=.25): return float(np.clip(min((s - a) / f, (b - s) / f), 0, 1))


def apply(frame, s):
    im = frame.astype(np.float32); D = BEATS["duration"]
    hk = max(np.clip((3.0 - s) / .3, 0, 1), np.clip((s - (D - .45)) / .35, 0, 1))     # also closes the loop
    _put(im, words("One burn\nto get home", 112, 1268, "InterDisplay-Bold.otf", 5), float(hk))
    for e in EXTRA["equations"]: _put(im, formula(e["tex"], e["em"], 1322), ramp(s, e["start"], e["end"]))
    for c in BEATS["captions"]:
        if c["start"] <= s < c["end"]: _put(im, words(c["text"], 74, YC), 1.0)
    return np.uint8(np.clip(im + .5, 0, 255))
