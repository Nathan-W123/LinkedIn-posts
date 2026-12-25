"""text.json -> video/layers/*.png (transparent 1080x1350), then burn them into a silent render.

usage: python3 add_text.py layers            only draw the layers
       python3 add_text.py burn in.mp4 out.mp4
"""
import json, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); W, H, TOP, FADE = 1080, 1350, 78, .2
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-%s.otf"
KEY = [(0, (255, 40, 90)), (.25, (255, 120, 40)), (.5, (255, 205, 70)), (.75, (220, 235, 210)), (1, (70, 205, 255))]   # as speedColor() in render.cpp


def equation(tex, color, height):
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/e.tex", "w").write(r"\documentclass[border=4pt]{standalone}\usepackage{amsmath}\begin{document}$\displaystyle " + tex + r"$\end{document}")
        subprocess.run(["pdflatex", "-interaction=batchmode", "e.tex"], cwd=d, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["pdftoppm", "-r", "900", "-gray", "-singlefile", "e.pdf", "e"], cwd=d, check=True); g = Image.open(f"{d}/e.pgm").point(lambda v: 255 - v)
    g = g.crop(g.getbbox()); g = g.resize((round(g.width * height / g.height), height), Image.LANCZOS)
    out = Image.new("RGBA", g.size, color); out.putalpha(g.point(lambda v: min(255, int(v * 1.7)))); return out


def layer(b, accent):
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im); y = TOP; size = b.get("size", 62); f = ImageFont.truetype(FONT % ("Bold" if b.get("bold") else "SemiBold"), size)
    for s in b["lines"]:
        w = d.textlength(s, font=f); assert w < W - 80, (s, w); d.text(((W - w) / 2, y), s, font=f, fill="white"); y += round(size * 1.16)
    if "sub" in b:
        g = ImageFont.truetype(FONT % "Medium", 44); y += 10; d.text(((W - d.textlength(b["sub"], font=g)) / 2, y), b["sub"], font=g, fill=accent); y += 56
    if "key" in b:
        g = ImageFont.truetype(FONT % "SemiBold", 38); y += 26; x0, x1 = W // 2 - 170, W // 2 + 170
        for x in range(x0, x1):
            t = (x - x0) / (x1 - x0); k = max(i for i in range(4) if KEY[i][0] <= t); u = (t - KEY[k][0]) * 4; c = tuple(int(p + (q - p) * u) for p, q in zip(KEY[k][1], KEY[k + 1][1])); d.line([(x, y + 14), (x, y + 28)], fill=c)
        d.text((x0 - 22 - d.textlength(b["key"][0], font=g), y - 4), b["key"][0], font=g, fill="white"); d.text((x1 + 22, y - 4), b["key"][1], font=g, fill="white")
    if "eq" in b:
        e = equation(b["eq"], accent, 160).filter(ImageFilter.UnsharpMask(1, 40, 0)); y += 22; assert e.width < W - 80, e.width; im.alpha_composite(e, ((W - e.width) // 2, y)); panel = ((W - e.width) // 2 - 10, y - 4, (W + e.width) // 2 + 10, y + e.height + 4)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 255)); sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(11)).point(lambda v: min(215, int(v * 1.7))))
    if "eq" in b:                                          # soft dark patch keeps the thin symbols readable on a phone
        m = Image.new("L", (W, H)); ImageDraw.Draw(m).rounded_rectangle(panel, 40, fill=165); p = Image.new("RGBA", (W, H), (8, 6, 14, 255)); p.putalpha(m.filter(ImageFilter.GaussianBlur(26))); sh = Image.alpha_composite(p, sh)
    return Image.alpha_composite(sh, im)


def layers():
    T = json.load(open(f"{HERE}/text.json")); os.makedirs(f"{HERE}/layers", exist_ok=True)
    for b in T["beats"]:
        assert not re.search(r"\d", " ".join(b["lines"]) + b.get("sub", "")), "no numbers on screen"
        layer(b, T["accent"]).save(f"{HERE}/layers/{b['id']}.png")
    return T["beats"]


if __name__ == "__main__":
    B = layers()
    if sys.argv[1:2] == ["burn"]:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", sys.argv[2]]; fc, last = "", "[0:v]"
        for i, b in enumerate(B):
            cmd += ["-loop", "1", "-framerate", "30", "-t", str(b["t1"]), "-i", f"{HERE}/layers/{b['id']}.png"]
            fades = ("" if b["t0"] == 0 else f",fade=in:st={b['t0']}:d={FADE}:alpha=1") + ("" if i == len(B) - 1 else f",fade=out:st={b['t1'] - FADE}:d={FADE}:alpha=1")
            fc += f"[{i + 1}:v]format=rgba{fades}[l{i}];{last}[l{i}]overlay=enable='between(t,{b['t0']},{b['t1']})':eof_action=pass[v{i}];"; last = f"[v{i}]"
        subprocess.run(cmd + ["-filter_complex", fc[:-1], "-map", last, "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "18M", "-bufsize", "36M", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-r", "30", sys.argv[3]], check=True)
