"""Render film frames.  python3 video/render.py [--frames 0-99] --step 1 --scale 0.7 --spp 4 --out DIR
--frames takes ranges and single numbers (0-99,240,600-700). Files already in DIR are skipped."""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def frame_list(text, step=1):
    out = []
    for p in text.split(","):
        a, _, b = p.partition("-")
        out += range(int(a), int(b or a) + 1, step)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", help="default: the whole film")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--scale", type=float, default=0.7)
    ap.add_argument("--spp", type=int, default=4)
    ap.add_argument("--out", required=True)
    A = ap.parse_args()
    import scene
    import shots
    A.frames = A.frames or f"0-{shots.FRAMES - 1}"
    os.makedirs(A.out, exist_ok=True)
    todo = [f for f in frame_list(A.frames, A.step) if not os.path.exists(f"{A.out}/{f:04d}.png")]
    if not todo:
        sys.exit("nothing to do")
    S = scene.Scene()
    S.settings(int(round(1080 * A.scale / 2)) * 2, int(round(1920 * A.scale / 2)) * 2, A.spp)
    t0 = time.time()
    for k, f in enumerate(todo, 1):
        S.pose(shots.state(f))
        tmp = f"{A.out}/.{os.getpid()}.png"
        S.render(tmp)
        os.replace(tmp, f"{A.out}/{f:04d}.png")       # so a stopped run never leaves half a file
        print(f"FRAME {f} {k}/{len(todo)} {(time.time() - t0) / k:.2f} s/frame", flush=True)
