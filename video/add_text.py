"""Cut the rendered clips together and burn in the text from text.json.
Usage: python3 video/add_text.py [--stills OUTDIR] [--out video/tacoma_flutter.mp4]
Each beat's clips are [name, first frame, seconds]; clips inside a beat hard-cut, beats cross-fade."""
import argparse, io, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); W, H = 1080, 1350
T = json.load(open(f"{HERE}/text.json")); FPS = T["fps"]; XF = round(T["crossfade_s"] * FPS)
FD = "/usr/share/fonts/opentype/inter/"
def font(size, weight="Bold"):
    for p in (f"{FD}InterDisplay-{weight}.otf", f"{FD}Inter-{weight}.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)
def equation(tex, max_w, scale=None):
    plt.rcParams["mathtext.fontset"] = "stix"
    fig = plt.figure(figsize=(12, 3), dpi=200); fig.text(0.5, 0.5, tex, fontsize=60, ha="center", va="center", color=T["orange"])
    b = io.BytesIO(); fig.savefig(b, transparent=True, bbox_inches="tight", pad_inches=0.05); plt.close(fig)
    im = Image.open(b).convert("RGBA"); im = im.crop(im.getbbox()); im.putalpha(im.getchannel("A").filter(ImageFilter.MaxFilter(5))); s = scale or min(max_w / im.width, 128 / im.height)
    return im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
def layer(b):
    """Transparent text block, all of it in the top 29 % of the frame, over a soft dark gradient."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = {"headline": 104, "beat": 84, "end": 120}[b["style"]]
    size = {"headline": 94, "beat": 66, "end": 112}[b["style"]]; f = font(size)
    for line in b["text"]:
        d.text((W / 2, y), line, font=f, fill=T["white"], anchor="ma"); y += round(size * 1.18)
    if "sub" in b: d.text((W / 2, y + 18), b["sub"], font=font(46, "Medium"), fill=T["orange"], anchor="ma")
    if "eq" in b: e = equation(b["eq"], b.get("eq_width", 930)); im.alpha_composite(e, ((W - e.width) // 2, y + 26))
    a = im.getchannel("A"); sh = Image.merge("RGBA", [Image.new("L", (W, H), 0)] * 3 + [a.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, int(v * 1.1)))])
    g = np.zeros((H, W, 4), np.uint8); t = np.clip(1 - np.arange(H) / (0.36 * H), 0, 1); g[..., 3] = (255 * 0.58 * np.sqrt(t) * np.minimum(1, t * 2.2))[:, None]
    out = Image.fromarray(g, "RGBA")
    if "eq" in b:                                                  # extra soft dark band behind the equation
        band = Image.new("L", (W, H), 0); ImageDraw.Draw(band).rectangle([0, y + 10, W, y + 40 + e.height], fill=135)
        out.alpha_composite(Image.merge("RGBA", [Image.new("L", (W, H), 0)] * 3 + [band.filter(ImageFilter.GaussianBlur(34))]))
    out.alpha_composite(sh); out.alpha_composite(im); return out
def frame_path(name, i): return f"{HERE}/flow_frames/{i:05d}.png" if name == "flow" else f"{HERE}/frames/{name}/{i:05d}.png"
def source(b, i):
    """Frame i of beat b; i may run past the end of the last clip for the cross-fade."""
    for k, (name, first, sec) in enumerate(b["clips"]):
        n = round(sec * FPS)
        if i < n or k == len(b["clips"]) - 1:
            return np.asarray(Image.open(frame_path(name, first + i)).convert("RGB"), np.float32)
        i -= n
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=f"{HERE}/tacoma_flutter.mp4"); ap.add_argument("--stills"); a = ap.parse_args()
    beats = T["beats"]; layers = [np.asarray(layer(b), np.float32) for b in beats]
    os.makedirs(f"{HERE}/layers", exist_ok=True)
    for k, l in enumerate(layers): Image.fromarray(l.astype(np.uint8), "RGBA").save(f"{HERE}/layers/text_{k + 1}.png")
    def comp(k, i, w=1.0, img=None):                                # w: text strength
        l = layers[k]; al = l[..., 3:] / 255 * w; return (source(beats[k], i) if img is None else img) * (1 - al) + l[..., :3] * al
    if a.stills:
        os.makedirs(a.stills, exist_ok=True)
        for k, b in enumerate(beats):
            i = 0
            for name, first, sec in b["clips"]:
                j = i + (0 if k == 0 and i == 0 else round(sec * FPS * 0.5))
                if os.path.exists(frame_path(name, first + j - i)): Image.fromarray(comp(k, j).clip(0, 255).astype(np.uint8)).save(f"{a.stills}/{k + 1}_{name}.png")
                i += round(sec * FPS)
        return
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    total = 0
    for k, b in enumerate(beats):
        n = round((b["end"] - b["start"]) * FPS)
        if k: pn = round((beats[k - 1]["end"] - beats[k - 1]["start"]) * FPS)
        for i in range(n):
            if k and i < XF:                                       # pictures cross-fade; old text leaves before new text arrives
                u = (i + 1) / (XF + 1); s = u * u * (3 - 2 * u); img = source(beats[k - 1], pn + i) * (1 - s) + source(beats[k], i) * s
                f = comp(k - 1, 0, 1 - 2 * u, img) if u < 0.5 else comp(k, 0, 2 * u - 1, img)
            else: f = comp(k, i)
            p.stdin.write(f.clip(0, 255).astype(np.uint8).tobytes()); total += 1
    p.stdin.close(); assert p.wait() == 0; print(total, "frames", total / FPS, "s ->", a.out)
if __name__ == "__main__": main()
