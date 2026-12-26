"""Shots of the Instagram Reel (1080x1920), timed to video/audio/beats.json -> video/build/reel_frames.bin.

Everything important stays inside the middle 1080x1350. Camera fov values are for that middle crop.
Cars, speeds, forces and lines are replays of results/iterations.bin; only the cameras are authored.
"""
import sys
from shots import *

BEATS = json.load(open(f"{HERE}/audio/beats.json")); DUR = BEATS["duration"]; NFR = round(DUR * FPS)
F_, B_ = LAPS[0], LAPS[1]                                 # fastest line, first (center) line
LEAD = .15                                                # cut this long before the spoken line, as the whoosh at 16.53 does
b0 = [b["start"] for b in BEATS["beats"]]; CUT = lambda n: b0[n - 1] - LEAD
BOOM = next(s["at"] for s in BEATS["sfx"] if s["sound"] == "vine-boom"); RISE = next(s["at"] for s in BEATS["sfx"] if s["sound"] == "riser")
LAMP = .8


def tall(fov): return float(np.degrees(2 * np.arctan(np.tan(np.radians(fov / 2)) * 1920 / 1350)))


def chase(L, t, back, left, up, ahead, aim_left, aim_up, fov, w=.35, **k):
    r = smooth_pose(L, t, w); return dict(car=L.pose(t), cam=rel(r, -back, left, up), tgt=rel(r, ahead, aim_left, aim_up), fov=fov, width=.40, lamps=LAMP, shade=-.25, **k)


def ring(L, t, on=1.):
    p = L.pose(t); v = tire_accel(p); m = limits(p["v"]); return [on, m[0] * SCALE, m[1] * SCALE, v[0] * SCALE, v[1] * SCALE]


def opener(t):
    """One continuous chase. t = 0 is the first frame of the Reel; the last shot plays t < 0 and ends on it."""
    e = ease(t / 6.4)
    return chase(F_, F_.time_at(2392) + t, 7.4 + 5.5 * e, -2.2 + 2.6 * e, 3.4 + 4.0 * e, 3.2 + 4.5 * e, .6 - .6 * e, .3 - .3 * e, 60)


def front(t):
    r = smooth_pose(F_, F_.time_at(2865) + t, .3); return dict(car=F_.pose(F_.time_at(2865) + t), cam=rel(r, 6.6 + .5 * t, -1.6 + .5 * t, 1.25), tgt=rel(r, -2.5, .2, .55), fov=56, width=.40, lamps=LAMP, shade=-.25)


def walls(t):
    return chase(F_, F_.time_at(2664) + t, 6.0, .2, 1.45, 5, 0, .1, 64, .20)


def reveal(t, T=4.2):
    x = ease(t / T * .9 + .05); a = np.radians(-118 + 26 * x); o = np.array([-20, 10, 0.]) * (1 - x) + np.array([60, 60, 0.]) * x; d = 420 + 300 * x
    return dict(cam=o + [d * np.cos(a), d * np.sin(a), 190 + 330 * x], tgt=o + [0, 0, -40], fov=54, width=1.6, minpx=3.4, lamps=LAMP, reveal=(2395, LEN * 1.02 * np.clip((t - .75) / 2.6, 0, 1)**1.6 - .5), glow=1.2)


def grip(t):
    tt = F_.time_at(1062) + t; q = smooth_pose(F_, tt, .9); return dict(car=F_.pose(tt), cam=rel(q, -15.5, 3, 25), tgt=rel(q, -3.6, -.3, -3.5), fov=50, width=.40, lamps=LAMP * .6, ell=ring(F_, tt, min(1, t * 4)), shade=-.45)


def aero(t):
    tt = F_.time_at(1500) + t; q = smooth_pose(F_, tt, .5); m = limits(0.); return dict(car=F_.pose(tt), cam=rel(q, -17 - 1.5 * t, 5 - .7 * t, 19 + 2.6 * t), tgt=rel(q, -2.6 - .75 * t, 0, -3.5), fov=50, width=.40, lamps=LAMP * .6, ell=ring(F_, tt), ref=(m[0] * SCALE, m[1] * SCALE), shade=-.45)


def alone(t):
    tt = B_.time_at(3140) + t; r = smooth_pose(B_, tt, .5); e = ease(t / 6.2); return dict(car=B_.pose(tt), it=0, cam=rel(r, -6.6 - 19 * e, 1.5 - 2.0 * e, 2.0 + 21 * e), tgt=rel(r, 2.5 + 3 * e, .3 - .3 * e, .2 - 2 * e), fov=58, width=.40, lamps=LAMP, shade=-.25)


def awful(t):
    return chase(B_, B_.time_at(1236) + t, 7.2, .6, 3.4, 3.4, 0, .1, 62, .45, it=0)


def boom(t):
    tt = B_.time_at(1282) + t; r = smooth_pose(B_, tt, .5); return dict(car=B_.pose(tt), it=0, cam=rel(r, 7.6 - .5 * t, 1.7, 1.7), tgt=rel(r, -.6, 0, -.35), fov=54, width=.40, lamps=LAMP, shade=-.25)


def search(t, T):
    """Close over the hairpin. The first line stays visible, so the change from it can be seen."""
    x = t / T; k = np.interp(t, [0, .5, 2.2, RISE - CUT(8), T - .5, T], [0, 0, .22, .30, 1, 1]); it = float(np.interp(k * (len(KEYS) - 1), np.arange(len(KEYS)), KEYS))
    gh = [(0, .95)] + [(h, .16 * min(1, max(0, (it - h) / (4 + .25 * h)))) for h in GHOSTS[1:] if it > h]; h = ease(x * .9 + .05); a = np.radians(-112 + 40 * h); o = np.array([405, 431, 18.])
    return dict(it=it, ghosts=gh, cam=o + [36 * np.cos(a), 36 * np.sin(a), 60 - 4 * h], tgt=o + [14 * np.cos(a), 14 * np.sin(a), 0], fov=54, width=.55, glow=1.1, lamps=LAMP * .6, shade=-.45)


def corner(t):
    tt = F_.time_at(210) + t - (46.0 - CUT(9)); e = ease((t - 1.2) / 1.6); return chase(F_, tt, 8.0 + 3.5 * e, .4, 3.4 + 4.2 * e, 4.5 + .5 * e, 0, .1, 62, .4)


def light(t, rate): return float(np.interp(((.60 + t * rate / F_.T) % 1) * F_.T, F_.t, np.r_[F_.s, LEN]))


def circuit(t):
    x = t / 3.2; a = np.radians(-86 + 7 * x); d = 1130 - 60 * x; o = np.array([110, 40, 0.])
    return dict(cam=o + [d * np.cos(a) * .8, d * np.sin(a) * .8, d * .8], tgt=o + [0, -30, 0], fov=54, width=3., minpx=4.6, lamps=LAMP, pulse=light(t, 11))


def circuit2(t):
    """Along the long axis of the circuit, so the whole loop fits an upright frame. Pushes in and swings."""
    e = ease(.10 + .80 * t / 4.1); a = np.radians(-133 + 17 * e); o = np.array([120, -20, 0.]) * (1 - e) + np.array([112, 0, 0.]) * e; d = 1400 - 330 * e; el = np.radians(52 - 6 * e)
    return dict(cam=o + [d * np.cos(a) * np.cos(el), d * np.sin(a) * np.cos(el), d * np.sin(el)], tgt=o + [(165 + 40 * e) * np.cos(a), (165 + 40 * e) * np.sin(a), 0], fov=54, width=3.0, minpx=5.0, lamps=LAMP, pulse=light(t + 3.17, 11))


def keys(lo=1190, hi=1440, step=.04):
    m = (S > lo) & (S < hi); k = [0]
    for i in range(1, NI):
        if np.sqrt(((IT[i, m, 0] - IT[k[-1], m, 0])**2).mean()) > step: k.append(i)
    return np.array(k + [NI - 1])


KEYS = keys(); SPLIT2 = 8.10; SPLIT10 = 52.42
SHOTS = [(0, opener), (CUT(2), front), (SPLIT2, walls), (CUT(3), reveal), (CUT(4), grip), (CUT(5), aero), (CUT(6), alone), (CUT(7), awful), (BOOM, boom),
         (CUT(8), lambda t: search(t, CUT(9) - CUT(8))), (CUT(9), corner), (49.35, circuit), (SPLIT10, circuit2), (CUT(11), lambda t: opener(t + CUT(11) - DUR))]
START = [round(s * FPS) for s, _ in SHOTS]


def camera(f):
    i = int(np.searchsorted(START, f, "right")) - 1; k = SHOTS[i][1](f / FPS - (SHOTS[i][0] if i else 0)); return i, dict(k, fov=tall(k["fov"]))


def frame(f):
    i, k = camera(f)
    if f > 0 and f - 1 >= START[i]: p = camera(f - 1)[1]
    elif i == 0: p = dict(opener(-1 / FPS)); p["fov"] = tall(p["fov"])                          # loop: frame 0 follows the last frame
    else: return dict(k, pcam=k["cam"], ptgt=k["tgt"], pfov=k["fov"], shutter=0)
    return dict(k, pcam=p["cam"], ptgt=p["tgt"], pfov=p["fov"], shutter=.5)


if __name__ == "__main__":
    with open(f"{HERE}/build/reel_frames.bin", "wb") as fh:
        for f in range(NFR): fh.write(pack(**frame(f)))
    print("frames", NFR, "seconds", NFR / FPS, "shot starts", START)
