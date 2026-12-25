"""The video: camera moves and mission clock for each beat. All paths are simulation output (scene.py).
    python3 render.py --still 0 6 11 17 23 [--scale .5] [--sheet out.png]
    python3 render.py [--max-seconds 500]      full render, resumable, -> apollo13_return.mp4"""
import argparse
from pathlib import Path
import cv2
from paint import *
from add_text import TextOverlay

FPS, LENGTH = 30, 23.9
HERE = Path(__file__).resolve().parent
O = np.zeros(3)
BURN = M.T_SPEED
CUT1, CUT2, XF = 3.75, 13.4, 0.5          # beat changes (s) and crossfade length


def curve(x, xs, ys):
    """Smooth monotone interpolation (PCHIP) of camera or clock keys; the physics is never keyed."""
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(xs, ys)(np.clip(x, xs[0], xs[-1]))


def earth_cam(az, el, dist, a, b, t, scale):
    return look_two(orbit(O, dist, az, el), O, S.moon(t), a, b, scale=scale)


def opener(s, scale):
    """Whole fan already flown; the 256 ships run along it."""
    u = smoothstep(s, -3, 6)
    t = 77.35 * H
    cam = earth_cam(188 + 10 * u, 15 + 4 * u, 62000, (-.16, -.50), (.12, .10), t, scale)
    clock = curve(s, [0, 1.9, 4.2], [138.6 * H, 142.0 * H, 146.0 * H])
    return picture(cam, clock, t_body=None, path=(2.7 * H, BURN), path_i=.75, path_w=1.8, fan=(BURN, 160 * H), fan_i=.17, gold_i=4, moon_glow=1, heads=.8, head_t=clock)


def moon_beat(s, scale):
    """Approach and swing round the far side, seen from beyond the Moon with Earth behind."""
    t = curve(s, [3.5, 6.2, 9.0, 11.2, 13.8], [70.5 * H, 74.3 * H, 76.7 * H, 77.75 * H, 80.6 * H])
    m = S.moon(t); u = smoothstep(s, 3.4, 13.8)
    d = curve(s, [3.4, 9.2, 11.2, 13.8], [47000, 17500, 15500, 24000])
    cam = look_two(orbit(m, d, 14 - 30 * u, 15), m, O, (-.40 + .44 * u, -.42), (-.04 - .08 * u, .10), scale=scale)
    return picture(cam, t, path=(14 * H, min(t, BURN)), path_fade=30 * H, path_i=1.0, path_w=2.6, fan=(BURN, t) if t > BURN else None, fan_i=.12, ship=1.0 if t < BURN else 0,
                   arrows=1.0 - smoothstep(s, 8.6, 9.2))


def home_beat(s, scale):
    """The fan flies home, wraps Earth; the misses go past."""
    t = curve(s, [13.4, 16.2, 17.6, 20.4, 23.9], [84 * H, 134 * H, 141.2 * H, 146.0 * H, 160 * H])
    k = lambda *v: float(curve(s, [13.2, 16.4, 18.0, 20.4, 24.0], v))
    cam = earth_cam(k(206, 196, 176, 166, 184), k(23, 19, 17, 19, 16), k(92000, 62000, 36000, 31000, 56000),
                    (k(-.16, -.16, -.12, -.06, -.14), k(-.50, -.52, -.50, -.46, -.50)), (k(.28, .24, .16, .12, .13), k(.04, .04, .06, .08, .09)), t, scale)
    sort = smoothstep(s, 17.8, 18.9)            # once they have hit or missed, let the safe paths stand out
    return picture(cam, t, path=(2.7 * H, BURN), path_i=.45 - .2 * sort, path_w=1.5, fan=(BURN, t), fan_i=.17, gold_i=4, solid=sort, red=.9 - .62 * sort, blue=1 - .5 * sort,
                   heads=.55 * (1 - smoothstep(s, 20, 21)), moon_glow=1)


def frame(s, scale=1.0):
    def shot(s, k): return (opener, moon_beat, home_beat)[k](s, scale)
    for k, c in ((0, CUT1), (1, CUT2)):
        if s < c - XF / 2: return shot(s, k)
        if s < c + XF / 2:
            a = (s - c) / XF + .5; return cv2.addWeighted(shot(s, k), 1 - a, shot(s, k + 1), a, 0)
    return shot(s, 2)


OV = None
def final(i, scale=1.0):
    global OV
    OV = OV or TextOverlay(); s = i / FPS; im = frame(s, scale)
    if scale == 1.0: return OV.apply(im, s)
    big = OV.apply(cv2.resize(im, (1080, 1350), interpolation=cv2.INTER_LINEAR), s)
    return cv2.resize(big, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--still", nargs="*", type=float); ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--sheet"); ap.add_argument("--max-seconds", type=float); ap.add_argument("--out", default=str(HERE / "apollo13_return.mp4")); a = ap.parse_args()
    if a.still:
        L = [final(round(s * FPS), a.scale)[..., ::-1] for s in a.still]
        if a.sheet: cv2.imwrite(a.sheet, np.hstack(L))
        else:
            (HERE / "stills").mkdir(exist_ok=True)
            for s, im in zip(a.still, L): cv2.imwrite(str(HERE / f"stills/t{s:05.2f}.png"), im)
    else:
        tag = file_tag(*[HERE / f for f in ("render.py", "paint.py", "scene.py", "engine.py", "add_text.py", "text.json")], HERE / "../results/dispersion.csv", HERE / "../results/nominal_path.npz")
        r = render_video(final, round(LENGTH * FPS), a.out, tag, fps=FPS, max_seconds=a.max_seconds); print("done" if r else "run again to resume")
