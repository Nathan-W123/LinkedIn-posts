"""Demo stills with MADE-UP paths (not mission data). Checks the look of the engine.
    python3 demo.py [scale] [1 2 3]     -> video/stills/demo_*.png
Paths: a flat Earth-Moon three-body toy in the rotating frame, tiny spread at the Moon."""
import sys
import time

import cv2
import numpy as np
from numba import njit

from engine import (EARTH, HERE, MOON, R_EARTH, R_MOON, Camera, Frame, body_matrix, look_two, orbit)

XM = 390000.0
MOONP = np.array([XM, 0, 0])
GE, GM = 398600.4, 4902.8
WR = np.sqrt((GE + GM) / XM ** 3)


@njit(cache=True)
def _acc(s, ge, gm, xm, w):
    x, y, z, vx, vy, vz = s
    xb = xm * gm / (ge + gm)
    r1 = (x * x + y * y + z * z) ** 1.5
    r2 = ((x - xm) ** 2 + y * y + z * z) ** 1.5
    return np.array([vx, vy, vz, w * w * (x - xb) + 2 * w * vy - ge * x / r1 - gm * (x - xm) / r2,
                     w * w * y - 2 * w * vx - ge * y / r1 - gm * y / r2, -ge * z / r1 - gm * z / r2])


@njit(cache=True)
def fly(s, n, sgn, tmax, ge, gm, xm, w):
    out = np.full((n, 3), np.nan)
    out[0] = s[:3]
    t, k, rmin, path = 0.0, 1, 1e9, 0.0
    while k < n and t < tmax:
        rm = np.sqrt((s[0] - xm) ** 2 + s[1] ** 2 + s[2] ** 2)
        re = np.sqrt(s[0] ** 2 + s[1] ** 2 + s[2] ** 2)
        rmin = min(rmin, re)
        if re < 6378 + 60 or rm < 1737.4:
            break
        h = sgn * min(0.02 * np.sqrt(rm ** 3 / gm), 0.02 * np.sqrt(re ** 3 / ge), 400.0)
        k1 = _acc(s, ge, gm, xm, w)
        k2 = _acc(s + h / 2 * k1, ge, gm, xm, w)
        k3 = _acc(s + h / 2 * k2, ge, gm, xm, w)
        k4 = _acc(s + h * k3, ge, gm, xm, w)
        q = s + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        path += np.sqrt(((q[:3] - s[:3]) ** 2).sum())
        s = q
        t += abs(h)
        if path > min(600.0, 0.02 * min(rm, re)):
            out[k] = s[:3]
            k += 1
            path = 0.0
    return out, rmin


def make(n=256, seed=4):
    a = (GE, GM, XM, WR)

    def go(e, N=2600, sg=1, T=4.2e5):
        p = fly(np.array([XM + 2000.0, 0, 0, 0, -2.474, 0]) + e, N, sg, T, *a)[0]
        p = p[np.isfinite(p[:, 0])]
        r = np.linalg.norm(p, axis=1)
        k = r.argmin()  # stop the ones that miss a while after they pass Earth
        far = np.nonzero(r[k:] > 120000)[0]
        return p[:k + far[0]] if len(far) and k > 9 else p

    rng = np.random.default_rng(seed)
    tr = [go(np.concatenate([rng.normal(0, 1.5, 3), rng.normal(0, 1, 3) * (0.004, 0.0075, 0.012)])) for _ in range(n)]
    return tr, go(np.array([0, 0, 0, 0, -0.012, 0])), go(np.zeros(6), sg=-1, T=2.6e5)


def main():
    scale = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
    which = sys.argv[2:] or ["1", "2", "3"]
    tr, hero, past = make()
    fan = np.concatenate([np.concatenate([p, np.full((1, 3), np.nan)]) for p in tr])
    r = np.linalg.norm(fan, axis=1)
    out = np.concatenate([np.arange(len(p) + 1) > np.linalg.norm(p, axis=1).argmin() for p in tr])
    fade = np.nan_to_num(np.where(out, np.clip(1 - r / 115000, 0, 1), 1.0)).astype(np.float32)
    print("vertices", len(fan))
    sun = np.array([-0.35, -0.90, 0.28])
    RE = body_matrix((0.25, -0.31, 0.917), (0.25, -0.95, 0.0))
    RM = body_matrix((0.02, 0.03, 1.0), (-1, 0, 0))
    AMBER, ICE = (1.0, 0.33, 0.05), (0.22, 0.52, 1.0)

    def shot(name, cam, it, w=0.6, dot=None, hero_i=1.5, **k):
        t0 = time.time()
        f = Frame(cam)
        f.stars()
        t1 = time.time()
        f.sphere(EARTH, (0, 0, 0), RE, sun, fill_dir=(1, 0, 0))
        f.sphere(MOON, MOONP, RM, sun, fill_dir=(-1, 0, 0))
        t2 = time.time()
        n = f.tracks(fan, AMBER, it * fade, w)
        t3 = time.time()
        f.tracks(past, ICE, 0.55, 1.8)
        f.tracks(hero, (1.0, 0.86, 0.66), hero_i, 2.2)
        if dot is not None:
            f.dot(dot)
        t4 = time.time()
        im = f.finish(**k)
        t5 = time.time()
        (HERE / "stills").mkdir(exist_ok=True)
        cv2.imwrite(str(HERE / "stills" / f"demo_{name}.png"), im[..., ::-1])
        print(f"{name}: stars {t1-t0:.2f} spheres {t2-t1:.2f} fan {t3-t2:.2f} ({n} seg) "
              f"extras {t4-t3:.2f} finish {t5-t4:.2f} total {t5-t0:.2f} s, fov {cam.fov:.2f}")

    if "1" in which:  # the whole loop fits: Moon low, Earth high
        p = orbit(MOONP, 140000, 8, 18)
        shot("1_both", look_two(p, MOONP, (0, 0, 0), (0.55, -0.62), (0.2, 0.6), scale), 0.42, dot=hero[200])
    if "2" in which:
        p = orbit(MOONP, 9500, -38, 16)
        shot("2_moon", look_two(p, MOONP, (0, 0, 0), (0.12, -0.25), (-0.25, 0.62), scale), 0.35, dot=hero[14])
    if "3" in which:
        p = orbit((0, 0, 0), 60000, 8, 45)
        shot("3_earth", Camera(p, (0, 0, 0), fov=38, scale=scale, shift=(0.0, 0.12)), 0.45)


if __name__ == "__main__":
    main()
