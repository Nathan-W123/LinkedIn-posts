"""Words on the Reel: headline, word captions from beats.json, and one equation per math beat.
All of it is one block in the lower middle, clear of Instagram's buttons."""
import json
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw
import add_text

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 1920
CAPTION_Y = 1385            # centre of the word captions
MAX_W = 780                 # stays left of x = 930
CFG = json.load(open(os.path.join(HERE, "reel_text.json")))
BEATS = json.load(open(os.path.join(HERE, "audio", "beats.json")))


def soft_shadow(im, blur=9, gain=2.2):
    """Dark halo behind text so it reads on any picture."""
    a = np.asarray(im)[..., 3].astype(np.float32) / 255
    s = np.clip(cv2.GaussianBlur(a, (0, 0), blur) * gain, 0, 0.78)
    out = np.zeros((*a.shape, 4), np.float32)
    k = a + s * (1 - a)
    out[..., :3] = np.asarray(im)[..., :3] * (a / np.maximum(k, 1e-6))[..., None]
    out[..., 3] = k
    return out              # colour 0-255, alpha 0-1


def words(lines, size, y_mid, weight="ExtraBold"):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    step = round(size * 1.12)
    for i, t in enumerate(lines):
        y = y_mid + (i - (len(lines) - 1) / 2) * step
        s = size
        while d.textlength(t, font=add_text.font(weight, s)) > MAX_W:
            s -= 2
        d.text((W / 2, y), t, font=add_text.font(weight, s), fill="white", anchor="mm",
               stroke_width=7, stroke_fill=(8, 10, 16, 255))
    return soft_shadow(im)


def equation(rows):
    """One or two rows of LaTeX in orange, sitting directly above the captions."""
    ims = [add_text.equation(r["tex"], MAX_W, r["h"]) for r in rows]
    gap, y = 14, CAPTION_Y - 70 - sum(e.height for e in ims) - 14 * (len(ims) - 1)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for e in ims:
        im.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height + gap
    lay = soft_shadow(im, 24, 3.4)
    # a faint dark patch behind the equation, for bright skies
    patch = np.zeros((H, W), np.float32)
    w = max(e.width for e in ims) // 2 + 30
    patch[CAPTION_Y - 70 - sum(e.height for e in ims) - 20:CAPTION_Y + 50, W // 2 - w:W // 2 + w] = 0.42
    patch = cv2.GaussianBlur(patch, (0, 0), 34)
    a = lay[..., 3] + patch * (1 - lay[..., 3])
    lay[..., :3] *= (lay[..., 3] / np.maximum(a, 1e-6))[..., None]
    lay[..., 3] = a
    return lay


def blend(img, lay, k=1.0):
    a = lay[..., 3:] * k
    return img * (1 - a) + lay[..., :3] * a


class Text:
    def __init__(self):
        self.head = words(CFG["headline"], 100, 1196, "Bold")
        fix = CFG.get("caption_fixes", {})
        self.caps = [(c["start"], c["end"], fix.get(c["text"], c["text"])) for c in BEATS["captions"]]
        self.eqs = [(e["from"], e["to"], equation(e["rows"])) for e in CFG["equations"]]
        self.memo = {}

    def draw(self, img, t):
        out = img.astype(np.float32)
        end = BEATS["duration"]
        k = 1.0 if t < 3.0 else max(0.0, 1 - (t - 3.0) / 0.3)
        k = max(k, min(1.0, max(0.0, (t - (end - 0.9)) / 0.6)))     # back on for the loop
        if k > 0:
            out = blend(out, self.head, k)
        for a, b, lay in self.eqs:
            q = min(1.0, max(0.0, (t - a) / 0.25), 1.0) * min(1.0, max(0.0, (b - t) / 0.25))
            if q > 0:
                out = blend(out, lay, q)
        for a, b, text in self.caps:
            if a <= t < b:
                if text not in self.memo:
                    self.memo[text] = words([text], 84, CAPTION_Y)
                out = blend(out, self.memo[text])
                break
        return np.clip(out + 0.5, 0, 255).astype(np.uint8)
