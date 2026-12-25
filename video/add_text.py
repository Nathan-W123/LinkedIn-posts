"""Draws every on-screen word from text.json into transparent layers (video/layers/*.png).
Run alone to preview wording; render.py imports overlay()."""
import json
import os
import subprocess
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
Image.MAX_IMAGE_PIXELS = None   # our own equation renders are large
W, H = 1080, 1350
ORANGE = (0xFF, 0xBA, 0x6E)
TOP = 84                    # top margin of the text block
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-%s.otf"


def font(kind, size):
    path = FONT % kind
    if not os.path.exists(path):   # any clean sans works; DejaVu ships with matplotlib
        import matplotlib
        path = os.path.join(matplotlib.get_data_path(), "fonts/ttf/DejaVuSans-Bold.ttf")
    return ImageFont.truetype(path, size)


def equation(tex, max_w=930, max_h=122):
    """LaTeX -> orange image with alpha."""
    with tempfile.TemporaryDirectory() as d:
        with open(d + "/e.tex", "w") as f:
            f.write(r"\documentclass{article}\usepackage{amsmath}\pagestyle{empty}"
                    r"\begin{document}\boldmath$\displaystyle " + tex + r"$\end{document}")
        subprocess.run(["pdflatex", "-interaction=batchmode", "e.tex"], cwd=d, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["pdftoppm", "-r", "1200", "-gray", "-singlefile", "e.pdf", "e"], cwd=d, check=True)
        g = Image.open(d + "/e.pgm").convert("L")
        g = g.crop(ImageOps.invert(g).getbbox())
    k = min(max_w / g.width, max_h / g.height)
    g = g.resize((round(g.width * k), round(g.height * k)), Image.LANCZOS)
    a = 255 - np.asarray(g)
    return Image.fromarray(np.dstack([np.full_like(a, c) for c in ORANGE] + [a]), "RGBA")


def layer(beat):
    """One grouped, centred block at the top of the frame, over a soft dark gradient."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = TOP
    for t in beat.get("headline", "").split("\n") if "headline" in beat else []:
        size = 104 if beat["scene"] == "opener" else 92
        d.text((W / 2, y), t, font=font("Bold", size), fill="white", anchor="mt")
        y += round(size * 1.12)
    y += 14 if "headline" in beat and "lines" in beat else 0
    for t in beat.get("lines", []):
        d.text((W / 2, y), t, font=font("SemiBold", 48), fill="white", anchor="mt")
        y += 62
    if "equation" in beat:
        e = equation(beat["equation"])
        y += 18
        im.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height
    fade = np.clip(1 - (np.arange(H) - y * 0.72) / (y * 0.55), 0, 1)
    fade = 0.62 * fade * fade * (3 - 2 * fade)
    g = np.zeros((H, W, 4), np.uint8)
    g[..., 3] = (fade * 255)[:, None]
    return Image.alpha_composite(Image.fromarray(g, "RGBA"), im), y


def build():
    out = {}
    os.makedirs(os.path.join(HERE, "layers"), exist_ok=True)
    for b in json.load(open(os.path.join(HERE, "text.json")))["beats"]:
        im, bottom = layer(b)
        im.save(os.path.join(HERE, "layers", b["scene"] + ".png"))
        out[b["scene"]] = np.asarray(im).astype(np.float32) / 255
        print(f"{b['scene']:8s} text ends at y={bottom}")
    return out


def overlay(frame, lay, strength=1.0):
    a = lay[..., 3:] * strength
    return (frame * (1 - a) + lay[..., :3] * 255 * a + 0.5).astype(np.uint8)


if __name__ == "__main__":
    build()
