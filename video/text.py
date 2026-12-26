"""Headline, word captions and part names, drawn after the mirror. python3 video/text.py IN_DIR OUT_DIR   or   overlay(img, frame)"""
import json, os, sys
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
B = json.load(open(os.environ.get("BEATS") or os.path.join(HERE, "..", "audio", "beats.json")))     # BEATS=audio/beats-jam.json for the second voice
F = lambda n, s: ImageFont.truetype(os.path.join(HERE, "fonts", f"InterDisplay-{n}.otf"), s)
ORANGE, INK = "#FFBA6E", (8, 10, 14)
NAMES = {7: ["hook"], 9: ["bobbin"], 12: ["take-up", "lever"], 14: ["feed", "dogs"], 16: ["one", "shaft"]}   # orange words, in the line that names the part


def names_at(t):
    for n, w in NAMES.items():
        b = B["beats"][n - 1]
        if b["start"] - .05 <= t < b["end"] + .11: return tuple(w)
    return ()


@lru_cache(maxsize=32)
def layer(kind, text, orange=()):
    L = Image.new("RGBA", (1080, 1920)); d = ImageDraw.Draw(L)
    if kind == "head":
        w = text.split(); k = len(w) // 2              # two lines, centred over the dark top of the frame
        for i, ln in enumerate((" ".join(w[:k]), " ".join(w[k:]))):
            d.text((540, 335 + i * 106), ln, font=F("ExtraBold", 108), fill="white", anchor="mm", stroke_width=7, stroke_fill=INK)
    elif kind == "cap":
        f = F("ExtraBold", 74); W = d.textlength(text, font=f)
        if W > 860: f = F("ExtraBold", int(74 * 860 / W))
        d.text((540, 1385), text, font=f, fill="white", anchor="mm", stroke_width=8, stroke_fill=INK)
        x = 540 - d.textlength(text, font=f) / 2; done = ""
        for w in text.split(" "):
            if w.lower().strip(".,?!") in orange: d.text((x + d.textlength(done, font=f), 1385), w, font=f, fill=ORANGE, anchor="lm")
            done += w + " "
    return L


def overlay(im, frame):
    t = frame / B["fps"]; S = im.size; im = im.convert("RGB")
    if S != (1080, 1920): im = im.resize((1080, 1920), Image.LANCZOS)
    def put(L, a=1.0):
        im.paste(L, (0, 0), L.getchannel("A").point(lambda v: int(v * a)) if a < 1 else L)
    if t < 3.0: put(layer("head", B["headline"]), min(1, (3.0 - t) / .2))
    for c in B["captions"]:
        if c["start"] <= t < c["end"]: put(layer("cap", c["text"], names_at(c["start"]))); break
    return im


if __name__ == "__main__":
    src, dst = sys.argv[1:3]; os.makedirs(dst, exist_ok=True)
    for f in sorted(os.listdir(src)):
        if f.endswith(".jpg"): overlay(Image.open(os.path.join(src, f)), int(f[1:5])).save(os.path.join(dst, f), quality=95, subsampling=0)
