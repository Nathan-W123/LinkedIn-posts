"""Burn the text of text.json into rendered frames.

python3 video/add_text.py runs/frames_sample20k out.mp4             layers + MP4
python3 video/add_text.py runs/frames_sample20k sheet.png --sheet   contact sheet: first frame, one per beat, last
"""
import argparse, glob, io, json, os, subprocess
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, FADE = 1080, 1350, 30, 0.2
MARGIN = 50
plt.rcParams["mathtext.fontset"] = "stix"


def font(px, weight):
    return ImageFont.truetype(f"/usr/share/fonts/opentype/inter/Inter-{weight}.otf", px)


def equation(tex, px, colour):
    """Mathtext as a cropped transparent image; px is the font size in pixels."""
    fig = plt.figure(figsize=(20, 4), dpi=100)
    fig.text(0.5, 0.5, tex, fontsize=px * 0.72, color=colour, ha="center", va="center")
    buf = io.BytesIO()
    fig.savefig(buf, transparent=True)
    plt.close(fig)
    im = Image.open(buf).convert("RGBA")
    im = im.crop(im.getbbox())
    if im.width > W - 2 * MARGIN:
        raise SystemExit(f"equation is {im.width} px wide, wrap it or lower equation_px: {tex}")
    return im


def layer(b, st):
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    y = st["top"]
    px = st["headline_px"] if b.get("headline") else st["sentence_px"]
    rows = [(t, font(px, "Bold" if b.get("headline") else "SemiBold"), px) for t in b["text"]]
    rows += [(t, font(54, "Medium"), 54) for t in b.get("small", [])]
    for t, f, p in rows:
        if d.textlength(t, font=f) > W - 2 * MARGIN:
            raise SystemExit(f"line too wide: {t}")
        d.text((W / 2, y), t, font=f, fill=st["white"], anchor="ma")
        y += round(p * 1.22)
    y += 16
    for tex in b.get("equation", []):
        e = equation(tex, b.get("equation_px", st["equation_px"]), st["orange"])
        im.alpha_composite(e, ((W - e.width) // 2, y))
        y += e.height + 14
    shadow = Image.new("RGBA", (W, H))                       # soft dark halo keeps text readable over glow
    shadow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda a: min(255, int(a * 1.3))))
    return Image.alpha_composite(shadow, im), y


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames")
    ap.add_argument("out")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--crf", type=int, default=17)
    o = ap.parse_args()
    cfg = json.load(open(f"{HERE}/text.json"))
    os.makedirs(f"{HERE}/layers", exist_ok=True)
    blocks = []
    for k, b in enumerate(cfg["blocks"]):
        im, bottom = layer(b, cfg["style"])
        im.save(f"{HERE}/layers/block{k}.png")
        print(f"block {k}: {b['start']}-{b['end']} s, text ends at {bottom / H:.0%} of the height")
        blocks.append((b["start"], b["end"], np.asarray(im, "f4")))
    files = sorted(glob.glob(f"{o.frames}/f[0-9]*[0-9].png"))
    number = lambda f: int(os.path.basename(f)[1:5])
    last = number(files[-1])

    def burn(path):
        im = Image.open(path).convert("RGB")
        im = np.asarray(im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS), "f4")
        sec = number(path) / FPS
        for a, b, lay in blocks:
            if a <= sec < b:
                k = 1.0 if a == 0 else min(1, (sec - a) / FADE)     # on screen from the very first frame
                if b * FPS <= last:
                    k = min(k, (b - sec) / FADE)
                al = lay[..., 3:] / 255 * k
                im = im * (1 - al) + lay[..., :3] * al
        return im.round().astype("u1")

    if o.sheet:
        want = [0] + [int((a + b) / 2 * FPS) for a, b, _ in blocks] + [last]
        pick = [min(files, key=lambda f: abs(number(f) - n)) for n in want]
        ims = [Image.fromarray(burn(f)).resize((540, 675), Image.LANCZOS) for f in pick]
        cols = (len(ims) + 1) // 2
        sheet = Image.new("RGB", (cols * 550 - 10, 1360), "#444444")
        for k, im in enumerate(ims):
            sheet.paste(im, (k % cols * 550, k // cols * 685))
        sheet.save(o.out)
        return
    if [number(f) for f in files] != list(range(last + 1)):
        raise SystemExit(f"frames are missing: found {len(files)}, expected {last + 1}")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                           "-c:v", "libx264", "-preset", "slow", "-crf", str(o.crf), "-colorspace", "bt709", "-color_primaries", "bt709",
                           "-color_trc", "bt709", "-movflags", "+faststart", o.out], stdin=subprocess.PIPE)
    for f in files:
        ff.stdin.write(burn(f).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print("wrote", o.out)


if __name__ == "__main__":
    main()
