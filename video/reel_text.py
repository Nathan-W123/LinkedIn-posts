"""Burn headline, word captions and equations into the silent Reel, add the soundtrack, and cut the 4:5 version.

usage: python3 reel_text.py silent.mkv reel.mp4 crop.mp4
Captions and times come from audio/beats.json; equations and headline style from reel_text.json.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from add_text import equation, FONT

HERE = os.path.dirname(os.path.abspath(__file__)); W, H, FPS, LEAD = 1080, 1920, 30, .15
B = json.load(open(f"{HERE}/audio/beats.json")); T = json.load(open(f"{HERE}/reel_text.json")); CAP_Y, HEAD_Y, EQ_BOTTOM = 1385, 345, 1318
NFR = round(B["duration"] * FPS)


def shadowed(im, blur, gain, cap):
    sh = Image.new("RGBA", im.size, (6, 5, 12, 255)); sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(cap, int(v * gain)))); return Image.alpha_composite(sh, im)


def headline():
    im = Image.new("RGBA", (W, 330)); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT % "ExtraBold", 108)
    for i, s in enumerate(T["headline_lines"]):
        w = d.textlength(s, font=f); assert w < W - 100; d.text(((W - w) / 2, 20 + i * 124), s, font=f, fill="white")
    return shadowed(im, 12, 1.7, 215)


def caption(s):
    im = Image.new("RGBA", (W, 160)); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT % "ExtraBold", 84); w = d.textlength(s, font=f); assert w < W - 90, s
    d.text((W / 2, 80), s, font=f, fill="white", anchor="mm", stroke_width=8, stroke_fill=(10, 8, 16)); return shadowed(im, 8, 1.2, 160)


def eq_layer(tex):
    e = equation(tex, T["accent"], 168 if "frac" in tex and "tfrac" not in tex else 120); e = e.resize((840, round(e.height * 840 / e.width)), Image.LANCZOS) if e.width > 840 else e; im = Image.new("RGBA", (W, 480)); x, y = (W - e.width) // 2, 330 - e.height
    m = Image.new("L", im.size); ImageDraw.Draw(m).rounded_rectangle((x - 14, y - 6, x + e.width + 14, y + e.height + 6), 40, fill=185); p = Image.new("RGBA", im.size, (8, 6, 14, 255)); p.putalpha(m.filter(ImageFilter.GaussianBlur(24)))
    q = Image.new("RGBA", im.size); q.alpha_composite(e, (x, y)); return Image.alpha_composite(p, shadowed(q, 8, 1.5, 200))


def layers():
    """(first frame, last frame, top y, image, fade frames in, fade frames out)"""
    L = []; st = [b["start"] - LEAD for b in B["beats"]] + [B["duration"]]; h = headline()
    L += [(0, 91, HEAD_Y - 20, h, 0, 9), (NFR - 12, NFR + 99, HEAD_Y - 20, h, 11, 0)]                 # headline returns so the loop is seamless
    for n, tex in T["equations"].items(): L.append((round(st[int(n) - 1] * FPS), round(st[int(n)] * FPS), EQ_BOTTOM - 330, eq_layer(tex), 6, 0))
    for c in B["captions"]: L.append((round(c["start"] * FPS), round(c["end"] * FPS), CAP_Y - 80, caption(c["text"]), 0, 0))
    return [(a, b, y, np.asarray(i, np.float32) / 255, u, v) for a, b, y, i, u, v in L]


def draw(img, f, L):
    for a, b, y, im, u, v in L:
        if a <= f < b:
            k = min(1, (f - a + 1) / (u + 1)) * (min(1, (b - f) / (v + 1)) if v else 1); al = im[..., 3:] * k; r = img[y:y + im.shape[0]].astype(np.float32); img[y:y + im.shape[0]] = (r * (1 - al) + im[..., :3] * 255 * al + .5).astype(np.uint8)
    return img


def encoder(h, out):
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{h}", "-r", "30", "-i", "-", "-i", f"{HERE}/audio/mix.mp3", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                             "-maxrate", "20M", "-bufsize", "40M", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:a", "aac", "-b:a", "256k", "-t", str(B["duration"]), "-movflags", "+faststart", out], stdin=subprocess.PIPE)


if __name__ == "__main__":
    L = layers(); src = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", sys.argv[1], "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE); E = [encoder(1920, sys.argv[2]), encoder(1350, sys.argv[3])]
    for f in range(NFR):
        raw = src.stdout.read(W * H * 3); assert len(raw) == W * H * 3, f"silent video ends at frame {f}"
        img = draw(np.frombuffer(raw, np.uint8).reshape(H, W, 3).copy(), f, L); E[0].stdin.write(img.tobytes()); E[1].stdin.write(img[285:1635].tobytes())
    for e in E:
        e.stdin.close(); assert e.wait() == 0
    print("frames", NFR)
