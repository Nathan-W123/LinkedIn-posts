"""Neighbour-frame differences over rendered frames: frozen frames, short flashes, cuts and the loop.
python3 video/check_motion.py FRAMES_DIR"""
import os
import sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shots import CONTINUOUS, FRAMES, NAMES, frames_of  # noqa: E402


def main(src):
    im = []
    for f in range(FRAMES):
        im.append(np.asarray(Image.open(f"{src}/{f:04d}.png").convert("L").resize((108, 192), Image.BOX), np.float32))
    d = np.array([np.abs(im[(f + 1) % FRAMES] - im[f]).mean() for f in range(FRAMES)])   # d[f]: f -> f + 1
    cuts = {frames_of(n)[0] - 1 for n in NAMES[1:] if n not in CONTINUOUS}
    inside = np.array([f for f in range(FRAMES - 1) if f not in cuts])
    print("frozen pairs:", [int(f) for f in inside if d[f] < .02])
    med = np.array([np.median(d[max(0, f - 6):f + 7]) for f in range(FRAMES)])
    print("sudden jumps inside a shot:", [(int(f), round(float(d[f]), 1)) for f in inside if d[f] > 4 and d[f] > 4 * med[f]])
    flash = [f for f in range(1, FRAMES - 2) if min(d[f - 1], d[f]) > 5 and np.abs(im[f + 1] - im[f - 1]).mean() < .35 * min(d[f - 1], d[f])]
    print("one-frame flashes:", flash)
    print("weak cuts:", [(f, round(float(d[f]), 1)) for f in sorted(cuts) if d[f] < 4])
    print(f"loop: last to first {d[-1]:.2f}, first pair {d[0]:.2f}, last pair {d[-2]:.2f}")


if __name__ == "__main__":
    main(sys.argv[1])
