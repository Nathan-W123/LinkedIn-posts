"""Draws one picture of the simulation: bodies, the flown path, the 256-run fan, the ship."""
import numpy as np
from engine import *
from scene import Scene, axes, F, M

GOLD, BLUE, RED, WARM = (1.0, .52, .06), (.10, .42, 1.0), (1.0, .13, .07), (1.0, .84, .62)
RE_, RM_ = F.RE, F.RM
H = 3600.0
S = Scene()


def _cut(t, p, a, b):
    i = np.searchsorted(t, [a, b]); q = p[i[0]:i[1]]
    if b < t[-1] and i[1] > 0 and i[1] < len(t):
        f = (b - t[i[1] - 1]) / (t[i[1]] - t[i[1] - 1]); q = np.vstack([q, p[i[1] - 1] + f * (p[i[1]] - p[i[1] - 1])])
    return q


def _arrows(f, cam, t, k):
    """Pull of each body on the ship: true directions, length = square root of the true acceleration."""
    p = S.ship(t); A = axes(t); d = np.linalg.norm(p - cam.pos)
    for gm, r, col in ((398600.436233, O3, (.2, .5, 1.0)), (4902.800076, S.moon(t), (.8, .85, 1.0)), (132712440040.944, A @ F.sun(t)[0], (1.0, .62, .1))):
        v = np.asarray(r) - p; R = np.linalg.norm(v); L = .085 * d * min(np.sqrt(gm / R ** 2 / 6e-6), 3.2); u = v / R
        if gm < 5e3: L = min(L, .6 * (R - RM_))      # stop short of the Moon's surface
        e = p + u * L; side = np.cross(u, e - cam.pos); side /= np.linalg.norm(side) + 1e-12; h = .014 * d
        g = np.linspace(0, 1, 24)[:, None]
        f.tracks([p + g * (e - p), np.array([e - u * h * 1.4 + side * h * .8, e, e - u * h * 1.4 - side * h * .8])], col, 1.5 * k, 3.0)


O3 = np.zeros(3)


def _solid_gold(f, fan, k):
    """The safe runs painted OVER everything else (no light is added), so they stay gold where paths overlap.
    A small dot marks where each one reaches the top of the atmosphere."""
    keep, f.img = f.img, np.zeros_like(f.img)
    f.tracks([_cut(S.ft, p, *fan) for p in S.fan[S.cls == "safe"]], (1, 1, 1), 1.0, .95, knee=None, pale=0)
    a = np.clip(f.img[..., :1], 0, 1) * k
    f.img = np.ascontiguousarray(keep * (1 - a) + np.array([1.25, .56, .035], np.float32) * a, dtype=np.float32)
    for p, te in zip(S.fan[S.cls == "safe"], S.entry_t[S.cls == "safe"]):
        if fan[1] > te: q = p[np.isfinite(p[:, 0])][-1]; f.dot(q, (1.0, .55, .06), size=4.5, power=1.5 * k, halo=.12)


def picture(cam, t, *, path=(0, 0), path_i=1.0, path_w=2.0, fan=None, fan_i=.5, fan_w=.8, gold_i=1.5, heads=0.0,
            ship=0.0, tail=0.0, exposure=1.0, bloom=.22, t_body=None, arrows=0.0, moon_glow=0.0, red=.9, blue=1.0, head_t=None, path_fade=0.0, solid=0.0):
    """t = mission time that sets body positions. path/fan = (from, to) times drawn. tail = seconds over which a trail fades."""
    tb = t if t_body is None else t_body
    f = Frame(cam); f.stars(gain=.11, rot=axes(tb))
    sun = S.sun(tb); moon = S.moon(tb)
    f.sphere(EARTH, (0, 0, 0), S.earth_M(tb), sun, (1, 0, 0)); f.sphere(MOON, moon, S.moon_M(tb), sun, (-1, 0, 0))
    if moon_glow: f.dot(moon - np.array([RM_ * 3, 0, 0]), (.8, .86, 1.0), size=5, power=2.2 * moon_glow, halo=.3)
    if fan is not None and fan[1] > S.ft[0]:
        n = max(2, np.searchsorted(S.ft, fan[1])); i0 = np.searchsorted(S.ft, fan[0])
        for col, kinds, inten, w in ((BLUE, ("miss", "shallow"), fan_i * blue, fan_w), (RED, ("steep",), fan_i * red, fan_w), (GOLD, ("safe",), fan_i * gold_i * (1 - solid), fan_w * 1.8)):
            if inten <= 0: continue
            sel = np.isin(S.cls, kinds); P = [_cut(S.ft, p, fan[0], fan[1]) for p in S.fan[sel]]
            I = inten
            if tail: I = [np.clip(1 - (fan[1] - S.ft[i0:i0 + len(q)]) / tail, .12, 1) * inten if len(q) else np.zeros(0) for q in P]
            f.tracks(P, col, I, w)
            if heads:                           # one dot per run, at head_t (default: the end of what is drawn)
                h = fan[1] if head_t is None else head_t; j = min(np.searchsorted(S.ft, h), len(S.ft) - 1)
                x = (h - S.ft[j - 1]) / (S.ft[j] - S.ft[j - 1])
                for q in S.fan[sel][:, j - 1] * (1 - x) + S.fan[sel][:, j] * x:
                    if np.isfinite(q).all(): f.dot(q, col, size=2.0, power=heads, halo=.05)
        if solid: _solid_gold(f, fan, solid)
    if path[1] > path[0]:
        q = _cut(S.t, S.p, *path); I = path_i
        if tail: tt = np.linspace(path[0], path[1], len(q)); I = np.clip(1 - (path[1] - tt) / tail, .25, 1) * path_i
        if path_fade: tt = np.linspace(path[0], path[1], len(q)); I = path_i * np.clip((tt - path[0]) / path_fade, 0, 1)
        f.tracks(q, WARM, I, path_w)
    if arrows > 0: _arrows(f, cam, t, arrows)
    if ship: f.dot(S.ship(t), size=5, power=3 * ship, halo=.16)
    return f.finish(exposure=exposure, bloom=bloom)
