"""Stills with their words, and contact sheets.
python3 video/contact.py FRAMES_DIR OUT_DIR [--frames 0,40,99] [--cols 6] [--rows 4] [--width 270]"""
import argparse
import glob
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text  # noqa: E402
from shots import shot_of  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--frames")
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--width", type=int, default=270)
    A = ap.parse_args()
    os.makedirs(A.out, exist_ok=True)
    fs = sorted(int(os.path.basename(p)[:4]) for p in glob.glob(f"{A.src}/[0-9]*.png"))
    if A.frames:
        fs = [f for f in fs if f in {int(x) for x in A.frames.split(",")}]
    w, h = A.width, A.width * 16 // 9
    per = A.cols * A.rows
    for s in range(0, len(fs), per):
        part = fs[s:s + per]
        sheet = Image.new("RGB", (A.cols * w, -(-len(part) // A.cols) * (h + 22)), (18, 22, 30))
        for k, f in enumerate(part):
            im = text.draw(Image.open(f"{A.src}/{f:04d}.png"), f)
            im.resize((540, 960), Image.LANCZOS).save(f"{A.out}/{f:04d}.jpg", quality=92)
            x, y = k % A.cols * w, k // A.cols * (h + 22)
            sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y + 22))
            ImageDraw.Draw(sheet).text((x + 6, y + 5), f"{f}  {f / 30:.2f}s  {shot_of(f)}", fill=(235, 235, 235))
        sheet.save(f"{A.out}/sheet_{s // per + 1}.jpg", quality=90)
