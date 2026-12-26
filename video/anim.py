"""Keyframes and small time helpers. Anything in a shot may be a constant or a function of t."""
import bisect, math
import numpy as np


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)


EASE = {'smooth': smooth, 'linear': lambda u: min(max(u, 0.), 1.),
        'out': lambda u: 1 - (1 - min(max(u, 0.), 1.)) ** 3, 'in': lambda u: min(max(u, 0.), 1.) ** 3,
        'lock': lambda u: 1 - (1 - min(max(u, 0.), 1.)) ** 1.35}     # lock: arrives with speed left and stops dead, so the contact has one clear moment


def K(*keys, ease='smooth'):
    """K((t0, v0), (t1, v1), ...) -> f(t). Values: numbers, tuples or arrays."""
    ts = [k[0] for k in keys]
    vs = [np.asarray(k[1], float) for k in keys]
    e = EASE[ease]

    def f(t):
        if t <= ts[0]: v = vs[0]
        elif t >= ts[-1]: v = vs[-1]
        else:
            i = bisect.bisect_right(ts, t) - 1
            v = vs[i] + (vs[i + 1] - vs[i]) * e((t - ts[i]) / (ts[i + 1] - ts[i]))
        return float(v) if v.ndim == 0 else v
    return f


def path(*keys, v0=None, v1=None):
    """Catmull-Rom (C1) through many keys: use for a camera that never stops between points. v0, v1: velocity at the ends (default 0)."""
    ts = np.array([k[0] for k in keys], float)
    vs = np.array([np.atleast_1d(np.asarray(k[1], float)) for k in keys])
    m = np.zeros_like(vs)
    if len(ts) > 2:
        m[1:-1] = (vs[2:] - vs[:-2]) / (ts[2:] - ts[:-2])[:, None]
    if v0 is not None: m[0] = v0
    if v1 is not None: m[-1] = v1

    def f(t):
        t = min(max(t, ts[0]), ts[-1])
        i = min(max(int(np.searchsorted(ts, t, 'right')) - 1, 0), len(ts) - 2)
        h = ts[i + 1] - ts[i]; u = (t - ts[i]) / h
        v = ((2*u**3 - 3*u*u + 1) * vs[i] + (u**3 - 2*u*u + u) * h * m[i]
             + (3*u*u - 2*u**3) * vs[i + 1] + (u**3 - u*u) * h * m[i + 1])
        return v if len(v) > 1 else float(v[0])
    return f


def spin(rate, a0=0.0):
    """Angle in radians. rate = rad/s constant, or f(t) which is integrated from 0 (exact enough at 120 Hz)."""
    if not callable(rate):
        return lambda t: a0 + rate * t
    cache = [a0]

    def f(t):
        n = max(t, 0) * 120; i = int(n)
        while len(cache) <= i + 1:
            j = len(cache) - 1
            cache.append(cache[-1] + rate((j + .5) / 120) / 120)
        return cache[i] + (cache[i + 1] - cache[i]) * (n - i)
    return f


def val(x, t):
    return x(t) if callable(x) else x


def phase(rate, t0, t1, zero=0.0):
    """Integral of rate(t) (number or function), 0 at t = zero; t0..t1 is the range it will be asked for."""
    if not callable(rate): return lambda t: rate*(t-zero)
    ts = np.linspace(min(t0, zero)-.1, max(t1, zero)+.1, int((max(t1, zero)-min(t0, zero)+.2)*240)+2); r = np.array([float(rate(q)) for q in ts])
    c = np.r_[0, np.cumsum(.5*(r[1:]+r[:-1])*np.diff(ts))]; c -= np.interp(zero, ts, c)
    return lambda t: float(np.interp(t, ts, c))
