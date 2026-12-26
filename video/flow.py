"""Moving air (streak ribbons along 3D paths) and fire (ray-marched annulus)."""
import numpy as np
from anim import val


def table(st, xs):
    """st: [(x, r_in, r_out, temp, speed), ...] -> smooth columns at xs (monotone cubic)."""
    from scipy.interpolate import PchipInterpolator as Q
    A = np.asarray(st, float); return Q(A[:, 0], A[:, 1:], extrapolate=False)(np.clip(xs, A[0, 0], A[-1, 0]))


def _flow(s, P, t):
    """travel(t) = trips along the path since the start; use it (anim.phase) whenever the speed changes over time."""
    d = {k: val(v, t) for k, v in s.p.items()}; d['phase'] = val(s.travel, t) if s.travel else d['rate']*t; return dict(paths=P, **d)


class Annulus:
    """Streaks through an annulus. swirl(x, t) = tangential / axial velocity (0 runs straight). cool(t) scales the colour index. temp: 0 cold, .6 deeper
    blue, 1 violet (squeezed), 1.35-2 orange, 3 white-hot."""

    def __init__(s, stations, n=220, samples=96, seed=1, swirl=0., count=600, alpha=.55, width=.010, length=.16, rate=.5,
                 segs=14, clip=(-99, 99), dimmed=1., sector=None, wobble=.004, power=1., travel=None, reveal=9., cool=1.):
        rng = np.random.default_rng(seed); s.st = stations; s.sw = swirl; s.travel = travel; s.cool = cool; s.p = dict(count=count, alpha=alpha, width=width, length=length, rate=rate, segs=segs, clip=clip, dimmed=dimmed, reveal=reveal)
        x = np.linspace(stations[0][0], stations[-1][0], 500); T = table(stations, x); tt = np.r_[0, np.cumsum(np.diff(x)/((T[1:, 3]+T[:-1, 3])/2))]
        s.dur = tt[-1]; u = np.linspace(0, tt[-1], samples); s.x = np.interp(u, tt, x); s.T = table(stations, s.x); s.u = u
        s.f = np.sqrt(rng.random(n))**power*.94+.03; lo, hi = sector or (0, 2*np.pi); s.a = lo+(hi-lo)*(np.arange(n)+rng.random(n))/n; rng.shuffle(s.f)
        s.w = rng.random((n, 3))*2*np.pi; s.wob = wobble; s.dT = rng.normal(0, 1, n)

    def paths(s, t):
        ri, ro, T = s.T[:, 0], s.T[:, 1], s.T[:, 2]
        r = np.sqrt(ri**2+(ro**2-ri**2)*s.f[:, None]**2); xx = s.x
        w = s.wob*(ro-ri)*5; r = np.clip(r+w*np.sin(xx*2.6+s.w[:, :1]), ri*1.01+.001, ro*.985)
        sw = s.sw(xx, t) if callable(s.sw) else np.full_like(xx, s.sw)
        rm = .5*(ri+ro)+.03; da = np.r_[0, np.cumsum(.5*(sw[1:]/rm[1:]+sw[:-1]/rm[:-1])*np.diff(xx))]
        a = s.a[:, None]+da+.03*np.sin(xx*1.5+s.w[:, 1:2])
        P = np.zeros((len(s.a), len(xx), 4), np.float32); P[..., 0] = xx; P[..., 1] = r*np.cos(a); P[..., 2] = r*np.sin(a); T = T*val(s.cool, t)
        P[..., 3] = np.where(T > 1.2, np.maximum(T+.22*s.dT[:, None], 1.37), np.minimum(T*(1+.1*s.dT[:, None]), 1.05)); return P

    def __call__(s, t): return _flow(s, s.paths(t), t)


class Lines:
    """Streaks along any given 3D paths: P [paths, samples, 4] = xyz, temp, samples equally spaced in time (or f(t))."""

    def __init__(s, P, **k):
        s.P = P; s.travel = k.pop('travel', None); s.p = {**dict(count=300, alpha=.55, width=.01, length=.2, rate=.5, segs=14, clip=(-99, 99), dimmed=1., reveal=9.), **k}

    def __call__(s, t): return _flow(s, np.asarray(val(s.P, t), np.float32), t)


class Fire:
    """stations: [(x, r_in, r_out, density 0..1, temperature 0..1), ...]. source: x where it burns. both=True: it blows
    out both ways from there. wall=(inner radius, x0, x1): nothing burns outside it. sector=(centre angle, half width, soft edge, density outside) keeps it behind a cut.
    cells=(angle step, first angle, strength, merge length): separate flames at each injector that merge downstream. speed in m/s may be a number; travel(t) (metres) overrides it for changing speed."""

    def __init__(s, stations, source, speed=1.2, both=False, scale=1.5, stretch=.55, swirl=0., erode=1., density=9., bright=1., steps=14, travel=None, dimmed=1., sector=None, cells=None, smoke=0., clock=None, wall=(9., 0., 0.)):
        s.st = stations; s.source = source; s.speed = speed; s.travel = travel
        s.p = dict(both=both, scale=scale, stretch=stretch, swirl=swirl, erode=erode, density=density, bright=bright, steps=steps, dimmed=dimmed, sector=sector or (0, 9, 1, 1), cells=cells or (0, 0, 0, 1), smoke=smoke, wall=wall); s.clock = clock

    def __call__(s, t):
        st = val(s.st, t); x0, x1 = st[0][0], st[-1][0]; T = table(st, np.linspace(x0, x1, 128)); T[:, 2:] = np.clip(T[:, 2:], 0, 1.2)
        tr = val(s.travel, t) if s.travel else s.speed*t
        return dict(table=T, x0=x0, x1=x1, source=val(s.source, t), travel=tr, clock=val(s.clock, t) if s.clock else t, **{k: val(v, t) for k, v in s.p.items()})
