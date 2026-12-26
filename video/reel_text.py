"""Burn headline, word captions and equations into the Reel frames, add the soundtrack, cut the 4:5 version.

python3 video/reel_text.py runs/frames_reel runs/reel               writes runs/reel.mp4 and runs/reel_4x5.mp4
python3 video/reel_text.py runs/frames_reel sheet.png --sheet       contact sheet: first frame, middle of each beat, last
"""
import argparse, glob, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from add_text import equation, font

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
CAPTION_Y, EQ_BOTTOM, CROP_Y = 1385, 1318, 285
SAFE = 780                                                   # keeps text left of x = 930, clear of Instagram's buttons
beats = json.load(open(f"{HERE}/reel_beats.json"))
cfg = json.load(open(f"{HERE}/reel_text.json"))


def halo(im, blur, strength):
    sh = Image.new("RGBA", im.size)
    sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda a: min(255, int(a * strength))))
    return np.asarray(Image.alpha_composite(sh, im), "f4")


def lines(rows, px, y, weight="Bold", stroke=6):
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    f = font(px, weight)
    for k, t in enumerate(rows):
        if d.textlength(t, font=f) > SAFE:
            raise SystemExit(f"line too wide: {t}")
        d.text((W / 2, y + k * px * 1.18), t, font=f, fill="#FFFFFF", anchor="mm", stroke_width=stroke, stroke_fill="#000000")
    return halo(im, 10, 0.9)


def equation_layer(tex, px):
    im = Image.new("RGBA", (W, H))
    rows, y = [equation(t, px, "#FFBA6E") for t in ([tex] if isinstance(tex, str) else tex)], EQ_BOTTOM
    left = min((W - e.width) // 2 for e in rows)
    for k, e in reversed(list(enumerate(rows))):
        if e.width > SAFE:
            raise SystemExit(f"equation is {e.width} px wide, limit {SAFE}")
        y -= e.height
        im.alpha_composite(e, (left if k == 0 else W - left - e.width, y))      # second row hangs to the right
        y -= 24
    return halo(im, 12, 1.6)


def band(top, bottom, dim=0.86, soft=110):
    """How much to darken each row: a soft band behind text that bright debris crosses."""
    y = np.arange(H, dtype="f4")
    rise = np.clip(np.minimum(y - (top - soft), bottom + soft - y) / soft, 0, 1)
    return (dim * rise * rise * (3 - 2 * rise))[:, None, None]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames"); ap.add_argument("out"); ap.add_argument("--sheet", action="store_true")
    o = ap.parse_args()
    bands = [(b["start"], b["end"]) for e in cfg["equations"] if e.get("band") for b in [beats["beats"][e["beat"] - 1]]]
    dark = band(1165, 1430)
    items = [(0, cfg["headline"]["end"], lines(cfg["headline"]["text"], cfg["headline"]["px"], cfg["headline"]["y"]))]
    items += [(max(c["start"], cfg["headline"]["end"]), c["end"], lines([c["text"]], cfg["caption_px"], CAPTION_Y)) for c in beats["captions"]]   # after the headline
    for e in cfg["equations"]:
        b = beats["beats"][e["beat"] - 1]
        items.append((b["start"], b["end"], equation_layer(e["tex"], e["px"])))
    files = sorted(glob.glob(f"{o.frames}/r[0-9][0-9][0-9][0-9].jpg"))
    number = lambda f: int(os.path.basename(f)[1:5])

    def burn(path):
        im = Image.open(path).convert("RGB")
        im = np.asarray(im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS), "f4")
        s = number(path) / FPS
        for a, b in bands:
            im = im * (1 - dark * np.clip(min((s - a) / 0.14, (b - s) / 0.3) + 1, 0, 1))         # fades just outside the beat
        for a, b, lay in items:
            if a <= s < b:
                al = lay[..., 3:] / 255
                im = im * (1 - al) + lay[..., :3] * al
        return im.round().astype("u1")

    last = round(beats["duration"] * FPS) - 1
    if o.sheet:
        want = [0] + [round((b["start"] + b["end"]) / 2 * FPS) for b in beats["beats"]] + [last]
        ims = [Image.fromarray(burn(min(files, key=lambda f: abs(number(f) - n)))).resize((360, 640), Image.LANCZOS) for n in want]
        cols = (len(ims) + 1) // 2
        sheet = Image.new("RGB", (cols * 368 - 8, 1288), "#444444")
        for k, im in enumerate(ims):
            sheet.paste(im, (k % cols * 368, k // cols * 648))
        sheet.save(o.out)
        return
    if [number(f) for f in files] != list(range(last + 1)):
        raise SystemExit(f"frames are missing: found {len(files)}, expected {last + 1}")
    mix = f"{HERE}/audio/mix.mp3"
    if not os.path.exists(mix):
        raise SystemExit("video/audio/mix.mp3 is missing: see video/context.md")
    colour = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    # -t instead of -shortest: the MP3 carries 0.04 s of padding past the last frame.
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", mix,
                           "-filter_complex", f"[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,split[a][b];[b]crop={W}:1350:0:{CROP_Y}[c]",
                           *sum([["-map", m, "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "23", *colour, "-c:a", "aac", "-b:a", "256k",
                                  "-t", str((last + 1) / FPS), "-movflags", "+faststart", f"{o.out}{suffix}.mp4"] for m, suffix in (("[a]", ""), ("[c]", "_4x5"))], [])],
                          stdin=subprocess.PIPE)
    for f in files:
        ff.stdin.write(burn(f).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print("wrote", o.out + ".mp4", o.out + "_4x5.mp4")


if __name__ == "__main__":
    main()
