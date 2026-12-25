"""On-screen text. Every word lives in text.json; this file only typesets and composites.

    python3 add_text.py                     build video/layers/*.png (cached by content)
    python3 add_text.py --video in.mp4 out.mp4   put the text on a clean render

In a renderer: ov = TextOverlay(); frame = ov.apply(frame, t)   # uint8 RGB in and out
"""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
LAYERS = HERE / "layers"
W, H = 1080, 1350
FONTS = "/usr/share/fonts/opentype/inter/"
STYLE = dict(headline=(FONTS + "InterDisplay-SemiBold.otf", 78, 1.14), line=(FONTS + "InterDisplay-Medium.otf", 50, 1.30),
             eq_em=84, eq_color=(0xFF, 0xBA, 0x6E), white=(250, 250, 252), gap=44, shade=0.62, v=6)
MIN_GLYPH = 24  # px


def equation(tex, em_px):
    """Real LaTeX -> alpha mask (float 0..1), tightly cropped. em_px = height of 1 em."""
    doc = (r"\documentclass[border=3pt]{standalone}\usepackage{amsmath,amssymb,bm}"
           r"\begin{document}$\displaystyle " + tex + r"$\end{document}")
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "e.tex").write_text(doc)
        r = subprocess.run(["pdflatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "e.tex"],
                           cwd=d, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("LaTeX failed:\n" + r.stdout[-800:])
        ss = 2
        subprocess.run(["pdftocairo", "-png", "-transp", "-singlefile", "-r", f"{em_px * ss * 7.227:.2f}", "e.pdf", "e"],
                       cwd=d, check=True)
        a = np.asarray(Image.open(Path(d) / "e.png").convert("RGBA"))[..., 3].astype(np.float32) / 255
    a = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))  # LaTeX hairlines are thin for a phone
    ys, xs = np.nonzero(a > 0.02)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return cv2.resize(a, (max(1, a.shape[1] // ss), max(1, a.shape[0] // ss)), interpolation=cv2.INTER_AREA)


def smallest_glyph(a):
    """Height of the smallest real glyph; dots, bars and minus signs are skipped."""
    n, _, st, _ = cv2.connectedComponentsWithStats((a > 0.4).astype(np.uint8))
    hs = [h for x, y, w, h, area in st[1:] if h > 14 and area > 60 and w < 3.2 * h]
    return min(hs) if hs else 0


def typeset(b):
    """One beat -> uint8 RGBA layer (premultiplied), text + soft shadow, no box."""
    rows, warn = [], []
    d0 = ImageDraw.Draw(Image.new("L", (4, 4)))
    for key, style in (("headline", "headline"), ("lines", "line")):
        t = b.get(key) or []
        for s in [t] if isinstance(t, str) else t:
            s = s.replace("'", "\u2019")
            if re.search(r"\d", s.replace("Apollo 13", "")):
                raise ValueError(f"number on screen: {s!r}")
            path, size, lead = STYLE[style]
            lead = b.get(key + "_lead", lead)
            size = b.get(key + "_px", size)
            f = ImageFont.truetype(path, size)
            x0, _, x1, _ = d0.textbbox((0, 0), s, font=f)
            if x1 - x0 > W - 2 * 56:
                warn.append(f"line too wide ({x1 - x0} px): {s!r}")
            rows.append(("t", s, f, x1 - x0, x0, size * lead))
    if b.get("equation"):
        em = b.get("eq_em", STYLE["eq_em"])
        a = equation(b["equation"], em)
        if a.shape[1] > W - 2 * 64:
            em *= (W - 2 * 64) / a.shape[1]
            a = equation(b["equation"], em)
            warn.append(f"equation shrunk to {em:.0f} px/em to fit")
        g = smallest_glyph(a)
        if 0 < g < MIN_GLYPH:
            warn.append(f"smallest equation glyph is {g} px (< {MIN_GLYPH})")
        rows.append(("e", a, None, a.shape[1], 0, a.shape[0]))
    text, col = np.zeros((H, W), np.float32), np.zeros((H, W, 3), np.float32)
    y, box = float(b["y"]), [W, H, 0, 0]
    for i, (k, s, f, w, off, h) in enumerate(rows):
        x = b["x"] - (w / 2 if b.get("align") == "center" else 0)
        if k == "t":
            im = Image.new("L", (W, H))
            ImageDraw.Draw(im).text((x - off, y), s, font=f, fill=255)
            a, c, h0 = np.asarray(im, np.float32) / 255, STYLE["white"], h
        else:
            y += b.get("gap", STYLE["gap"]) if i else 0
            a, c, h0 = np.zeros((H, W), np.float32), STYLE["eq_color"], h
            xi, yi = int(round(x)), int(round(y))
            if yi + s.shape[0] > H or xi < 0 or xi + s.shape[1] > W:
                raise ValueError(f"{b['id']}: equation leaves the frame")
            a[yi:yi + s.shape[0], xi:xi + s.shape[1]] = s
        text = np.maximum(text, a)
        col[a > 0] = np.array(c, np.float32) / 255
        box = [min(box[0], x), min(box[1], y), max(box[2], x + w), max(box[3], y + h0)]
        y += h0
    # tight shadow for the letter edges + wide, very soft darkening under the block
    near = np.clip(cv2.GaussianBlur(text, (0, 0), 7) * 1.5, 0, 1)
    pad = np.zeros((H + 600, W + 600), np.float32)
    x0, y0, x1, y1 = (int(v) + 300 for v in box)
    pad[y0:y1, x0:x1] = 1
    wide = cv2.GaussianBlur(pad, (0, 0), 70)[300:-300, 300:-300]
    dark = 1 - (1 - 0.65 * near) * (1 - b.get("shade", STYLE["shade"]) * wide)
    alpha = text + dark * (1 - text)
    out = np.dstack([col * text[..., None], alpha])
    return np.uint8(np.clip(out * 255 + 0.5, 0, 255)), warn


def build(path=HERE / "text.json", verbose=False):
    """Returns [(beat, png path)], typesetting only what changed."""
    LAYERS.mkdir(exist_ok=True)
    out = []
    code = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()
    for b in json.loads(Path(path).read_text())["beats"]:
        look = {k: v for k, v in b.items() if k not in ("start", "end", "fade_in", "fade_out")}
        key = hashlib.sha1((json.dumps(look, sort_keys=True) + code).encode()).hexdigest()[:10]
        p = LAYERS / f"{b['id']}_{key}.png"
        if not p.exists():
            a, warn = typeset(b)
            for q in LAYERS.glob(f"{b['id']}_*.png"):
                if re.fullmatch(re.escape(b["id"]) + r"_[0-9a-f]{10}", q.stem):
                    q.unlink()
            Image.fromarray(a, "RGBA").save(p)
            for w in warn:
                print(f"[text] {b['id']}: {w}")
        if verbose:
            print(p.name)
        out.append((b, p))
    return out


class TextOverlay:
    def __init__(self, path=HERE / "text.json"):
        self.items, self._sized = build(path), {}

    def alpha(self, b, t):
        fi, fo = b.get("fade_in", 0.3), b.get("fade_out", 0.3)
        if t < b["start"] or t >= b["end"]:
            return 0.0
        a = 1.0 if fi <= 0 else min(1.0, (t - b["start"]) / fi)
        a = min(a, 1.0 if fo <= 0 else (b["end"] - t) / fo)
        return a * a * (3 - 2 * a)

    def apply(self, frame, t):
        h, w = frame.shape[:2]
        for k, (b, p) in enumerate(self.items):
            a = self.alpha(b, t)
            if a <= 0:
                continue
            if (k, w) not in self._sized:
                im = np.asarray(Image.open(p)).astype(np.float32) / 255
                if im.shape[:2] != (h, w):
                    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
                ys = np.nonzero(im[..., 3].max(1) > 0.004)[0]
                self._sized[k, w] = (ys[0], ys[-1] + 1, im[ys[0]:ys[-1] + 1])
            y0, y1, im = self._sized[k, w]
            f = frame[y0:y1].astype(np.float32)
            f = f * (1 - a * im[..., 3:]) + 255 * a * im[..., :3]
            frame = frame.copy()
            # ordered dither so the soft shade does not band
            n = ((np.add.outer(np.arange(y0, y1) * 5, np.arange(w) * 3) % 8) / 8)[..., None].astype(np.float32)
            frame[y0:y1] = np.uint8(np.clip(f + n, 0, 255))
        return frame


def overlay_video(src, dst, crf=16):
    from engine import _ffmpeg
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "csv=p=0", src], capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h, fps = int(q[0]), int(q[1]), eval_rate(q[2])
    ov = TextOverlay()
    r = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", src, "-vf", "scale=in_color_matrix=bt709", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    o, i = _ffmpeg(dst, w, h, fps, crf, "medium"), 0
    while len(buf := r.stdout.read(w * h * 3)) == w * h * 3:
        o.stdin.write(ov.apply(np.frombuffer(buf, np.uint8).reshape(h, w, 3), i / fps).tobytes())
        i += 1
    o.stdin.close()
    if o.wait() or r.wait():
        raise RuntimeError("ffmpeg failed")
    print(f"{dst}: {i} frames")


def eval_rate(s):
    a, _, b = s.partition("/")
    return float(a) / float(b or 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", nargs=2, metavar=("IN", "OUT"))
    a = ap.parse_args()
    build(verbose=True)
    if a.video:
        overlay_video(*a.video)
