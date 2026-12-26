"""Turns ray maps into linear-light pictures. Physics comes from src/disk.py;
everything marked ARTISTIC is a display choice, not a result."""
import os
import sys
import cv2
import numpy as np
from numba import njit, prange

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import disk as D  # noqa: E402

TWO_PI = 2 * np.pi

# ARTISTIC display settings
SOFTEN = 0.42          # shown brightness = (true bolometric brightness)**SOFTEN
T_PEAK_K = 14000.0     # color temperature given to the hottest gas at top spin
R_FADE = (10.0, 15.0)  # gas thins out smoothly between these radii
STREAK = 0.62          # contrast of the painted gas streaks
STREAK_LIFE = 44.0     # M; streaks are renewed on this time scale so they never over-wind
F_REF = float(D.flux(np.linspace(1.3, 4, 4000), D.A_MAX).max())


def blackbody_table(n=1024, tmax=40000.0):
    """Linear RGB hue of a blackbody (Planck x CIE 1931 fits by Wyman et al. 2013),
    scaled so the largest channel is 1."""
    lam = np.linspace(380, 780, 201)

    def g(m, s1, s2):
        return np.exp(-0.5 * ((lam - m) / np.where(lam < m, s1, s2)) ** 2)
    x = 1.056 * g(599.8, 37.9, 31.0) + 0.362 * g(442.0, 16.0, 26.7) - 0.065 * g(501.1, 20.4, 26.2)
    y = 0.821 * g(568.8, 46.9, 40.5) + 0.286 * g(530.9, 16.3, 31.1)
    z = 1.217 * g(437.0, 11.8, 36.0) + 0.681 * g(459.0, 26.0, 13.8)
    T = np.linspace(tmax / n, tmax, n)[:, None]
    P = 1 / (lam ** 5 * np.expm1(np.minimum(1.4387769e7 / (lam * T), 600)))
    XYZ = np.stack([P @ x, P @ y, P @ z], 1)
    M = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    rgb = np.clip(XYZ @ M.T, 0, None)
    return (rgb / rgb.max(1, keepdims=True)).astype(np.float32)


BB = blackbody_table()


# ---------------------------------------------------------------- sky (ARTISTIC)
def make_sky(path, W=8192, H=4096, seed=11, width=0.20, glow_gain=0.23):
    """Invented starfield with a glowing band. Only its bending is physics."""
    from scipy.ndimage import map_coordinates
    rng = np.random.default_rng(seed)
    th = (np.arange(H) + 0.5) / H * np.pi
    ph = (np.arange(W) + 0.5) / W * TWO_PI
    # band plane passes behind the hole (direction -x), tilted
    tilt = np.radians(28)
    nrm = np.array([0.0, -np.sin(tilt), np.cos(tilt)])

    def lat(x, y, z):
        return np.arcsin(np.clip(x * nrm[0] + y * nrm[1] + z * nrm[2], -1, 1))

    st = np.sin(th)[:, None]
    X, Y, Z = st * np.cos(ph)[None], st * np.sin(ph)[None], np.cos(th)[:, None] * np.ones((1, W))
    # clouds are cut from 3-D noise, so there are no pinches at the poles
    small = [v[2::4, 2::4] for v in (X, Y, Z)]

    def cloud(freq):
        vol = rng.normal(size=(64, 64, 64)).astype(np.float32)
        k = map_coordinates(vol, [(v * freq + 32) for v in small], order=3, mode="wrap")
        return cv2.resize((k / k.std()).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    n1 = 0.6 * cloud(3) + 0.35 * cloud(7) + 0.22 * cloud(17)
    n2 = 0.55 * cloud(4) + 0.35 * cloud(10) + 0.2 * cloud(24)
    b = lat(X, Y, Z).astype(np.float32)
    band = np.exp(-0.5 * (b / width) ** 2) * np.exp(0.55 * n1)
    dust = 1 / (1 + np.exp(np.minimum(-(n2 * 1.6 - 0.2 - (b / (0.5 * width)) ** 2) * 2.2, 60)))
    tex = np.zeros((H, W, 3), np.float32)
    warm, cool = np.array([1.0, 0.45, 0.30]), np.array([0.22, 0.42, 1.0])
    mix = 1 / (1 + np.exp(-(n2 - n1) * 1.1))
    glow = band * (1 - 0.72 * dust)
    for c in range(3):
        tex[..., c] = glow * (warm[c] * (1 - mix) + cool[c] * mix) * glow_gain + 0.006 * [0.7, 0.85, 1.2][c]
    ns = 90000
    v = rng.normal(size=(ns * 3, 3)); v /= np.linalg.norm(v, axis=1, keepdims=True)
    keep = rng.random(len(v)) < 0.16 + 0.84 * np.exp(-0.5 * (lat(*v.T) / 0.24) ** 2)
    v = v[keep][:ns]
    mag = 0.10 * (1 - rng.random(len(v))) ** (-0.85); mag = np.minimum(mag, 9)
    col = BB[(rng.uniform(3300, 14000, len(v)) / 40000 * 1024).astype(int)]
    px = (np.arctan2(v[:, 1], v[:, 0]) % TWO_PI) / TWO_PI * W
    py = np.arccos(v[:, 2]) / np.pi * H
    _splat(tex, px, py, mag, col.astype(np.float64), np.sqrt(np.maximum(1 - v[:, 2] ** 2, 1e-4)))
    np.save(path, np.clip(np.sqrt(tex / 9.0) * 65535, 0, 65535).astype(np.uint16))


@njit
def _splat(tex, px, py, mag, col, st):
    H, W, _ = tex.shape
    for k in range(len(px)):
        s = 0.85 + 0.35 * min(mag[k], 4.0) ** 0.5
        ry = int(4 * s) + 1; rx = min(int(4 * s / st[k]) + 1, W // 4)
        for j in range(int(py[k]) - ry, int(py[k]) + ry + 1):
            if j < 0 or j >= H:
                continue
            for i in range(int(px[k]) - rx, int(px[k]) + rx + 1):
                d = (((i + 0.5 - px[k]) * st[k]) ** 2 + (j + 0.5 - py[k]) ** 2) / (s * s)
                if d < 16:
                    w = mag[k] * np.exp(-0.5 * d)
                    for c in range(3):
                        tex[j, i % W, c] += w * col[k, c]


# ------------------------------------------------------------- per-sample shading
@njit
def _hash(i, j, s):
    h = (i * 374761393 + j * 668265263 + s * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 16777215.0


@njit
def _noise(x, y, ny, s):
    """Smooth value noise, periodic in y with ny cells."""
    i = int(np.floor(x)); j = int(np.floor(y)); u = x - i; v = y - j
    u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v)
    j0 = j % ny; j1 = (j + 1) % ny
    return ((_hash(i, j0, s) * (1 - u) + _hash(i + 1, j0, s) * u) * (1 - v)
            + (_hash(i, j1, s) * (1 - u) + _hash(i + 1, j1, s) * u) * v)


@njit
def _streaks(r, phi, s):
    x = np.log(r); q = (phi / TWO_PI) % 1.0
    return (0.50 * _noise(x * 9, q * 5, 5, s) + 0.32 * _noise(x * 24, q * 11, 11, s + 7000)
            + 0.18 * _noise(x * 60, q * 23, 23, s + 13000))


@njit
def _sky(tex, sx, sy, sz, az, out):
    H, W, _ = tex.shape
    x = ((np.arctan2(sy, sx) + az) % TWO_PI) / TWO_PI * W - 0.5
    y = min(max(np.arccos(min(max(sz, -1.0), 1.0)) / np.pi * H - 0.5, 0.0), H - 1.001)
    i = int(np.floor(x)); j = int(y); u = x - i; v = y - j
    i0 = i % W; i1 = (i + 1) % W
    for c in range(3):
        a = tex[j, i0, c] / 65535.0; b = tex[j, i1, c] / 65535.0
        d = tex[j + 1, i0, c] / 65535.0; e = tex[j + 1, i1, c] / 65535.0
        out[c] = 9.0 * ((a * a * (1 - u) + b * b * u) * (1 - v) + (d * d * (1 - u) + e * e * u) * v)


@njit(parallel=True)
def _shade(m, npx, tex, bb, a, mode, az, rin, rtab, ftab, wind0, wind1, seed0, mixg,
           soften, tpk, rf0, rf1, streak, sky_gain, sheet_t, gain, veil):
    n = len(m); col = np.empty((n, 3), np.float32)
    lr0 = np.log(rtab[0]); dlr = np.log(rtab[1]) - lr0; nt = len(rtab)
    for k in prange(n):
        s = m[k]; out = np.zeros(3); alpha = 0.0; tmp = np.zeros(3)
        for h in range(s.nhit):
            r = float(s.r[h]); phi = s.phi[h] + az
            q = min(max((np.log(r) - lr0) / dlr, 0.0), nt - 1.001); i = int(q); u = q - i
            if mode == 0:                       # opaque gas disk
                if r < rin or r > rf1:
                    continue
                om = 1 / (r ** 1.5 + a)
                ut = (1 + a * r ** -1.5) / np.sqrt(max(1 - 3 / r + 2 * a * r ** -1.5, 1e-9))
                g = s.gcam / (ut * (1 - om * s.lam))
                F = ftab[i] * (1 - u) + ftab[i + 1] * u
                T = F ** 0.25                   # 1 = hottest gas at top spin
                w0 = wind0[i] * (1 - u) + wind0[i + 1] * u
                w1 = wind1[i] * (1 - u) + wind1[i + 1] * u
                p = _streaks(r, phi - w0, seed0) * (1 - mixg) + _streaks(r, phi - w1, seed0 + 1) * mixg
                p = max(0.0, 1 + streak * 4.2 * (p - 0.5))
                e = min(max((r - rf0) / (rf1 - rf0), 0.0), 1.0)
                op = (1 - e * e * (3 - 2 * e)) * veil   # veil < 1: see-through gas
                L = gain * ((g * T) ** 4) ** soften * p
                c = min(int(g * T * tpk / 40000 * 1024), 1023)
                for ch in range(3):
                    out[ch] += (1 - alpha) * op * L * bb[c, ch]
                alpha += (1 - alpha) * op
            else:                               # see-through sheet of markers, fixed r, zero angular momentum
                if r < rin or r > rf1:
                    continue
                w = 2 * a / (r ** 3 + a * a * r + 2 * a * a)
                dw = w * (3 * r * r + a * a) / (r ** 3 + a * a * r + 2 * a * a)
                lapse = np.sqrt(max(r * r - 2 * r + a * a, 0.0) / (r * r + a * a + 2 * a * a / r))
                g = s.gcam * lapse / (1 - w * s.lam)
                ns = 14
                x = (phi - w * sheet_t) / TWO_PI * ns
                d = abs(x - np.floor(x + 0.5)) * TWO_PI / ns       # angle to nearest spoke
                slope = np.sqrt(1 / (r * r) + (dw * sheet_t) ** 2)  # angle per unit length
                dist = d / slope                                    # distance to it, in M
                lw = 0.030 + 0.0035 * r
                gap = TWO_PI / ns / slope                           # spacing between turns
                line = np.exp(-(dist / lw) ** 2) + 0.30 * np.exp(-(dist / (3.5 * lw)) ** 2)
                mean = min(2.8 * lw / gap, 1.0)
                f = min(max((gap / lw - 3.2) / 3.0, 0.0), 1.0)      # too tight to resolve: use the mean
                line = f * line + (1 - f) * 0.55 * mean
                ring = np.exp(-((r - np.floor(r / 1.5 + 0.5) * 1.5) / (0.5 * lw)) ** 2)
                e = min(max((r - rf0) / (rf1 - rf0), 0.0), 1.0); op = 1 - e * e * (3 - 2 * e)
                b = gain * min(g, 2.0) ** 1.3 * op
                L1 = b * line; L2 = b * (0.030 + 0.10 * ring)
                hot = min(w * 5, 1.0)                               # whiter where space turns faster
                out[0] += (1 - alpha) * (L1 * (0.25 + 0.60 * hot) + L2 * 0.25)
                out[1] += (1 - alpha) * (L1 * (0.72 + 0.20 * hot) + L2 * 0.55)
                out[2] += (1 - alpha) * (L1 * 1.00 + L2 * 1.00)
                alpha += (1 - alpha) * 0.35 * op
        if s.status == 1 and alpha < 0.999:
            _sky(tex, s.sky[0], s.sky[1], s.sky[2], az, tmp)
            for ch in range(3):
                out[ch] += (1 - alpha) * sky_gain[ch] * tmp[ch]
        for ch in range(3):
            col[k, ch] = out[ch]
    img = np.zeros((npx, 3), np.float32)
    for k in range(n):
        for ch in range(3):
            img[m[k].pix, ch] += m[k].weight * col[k, ch]
    return img


R_TAB = np.exp(np.linspace(np.log(1.0), np.log(40.0), 1500))


class GasClock:
    """Adds up how far gas at each radius has turned; works while spin changes.

    ARTISTIC: a new streak pattern is born every half lifetime and cross-fades with
    the previous one. Each pattern is carried at the computed orbital rate."""

    def __init__(self, a0):
        self.half = STREAK_LIFE / 2
        self.t = 0.0
        self.total = np.zeros_like(R_TAB)
        self.born = {0: self.total.copy()}
        self.advance(1.4 * STREAK_LIFE, a0)

    def advance(self, dt, a):
        rate, t0 = D.omega(R_TAB, a), self.t
        for j in range(int(t0 // self.half) + 1, int((t0 + dt) // self.half) + 1):
            self.born[j] = self.total + rate * (j * self.half - t0)
        self.total = self.total + rate * dt
        self.t = t0 + dt

    def phases(self):
        j = int(self.t // self.half)
        weight_new = np.sin(np.pi * (self.t - j * self.half) / STREAK_LIFE) ** 2
        return self.total - self.born[j - 1], self.total - self.born[j], j, weight_new


def shade(m, W, H, tex, a, mode="gas", az=0.0, clock=None, sky_gain=1.0, sheet_t=0.0,
          gain=1.0, veil=1.0):
    f = (D.flux(R_TAB, a) / F_REF).astype(np.float64)
    if clock is not None:
        w0, w1, seed, mix = clock.phases()
    else:
        w0 = w1 = np.zeros_like(R_TAB); seed, mix = 5, 0.0
    gas = mode == "gas"
    rf = R_FADE if gas else (8.0, 11.5)
    rin = D.isco(a) if gas else D.horizon(a) * 1.0005
    sky_gain = np.ones(3) * sky_gain        # one number, or one per color
    img = _shade(m, W * H, tex, BB, a, 0 if gas else 1, az, rin, R_TAB, f, w0, w1, seed, mix,
                 SOFTEN, T_PEAK_K, rf[0], rf[1], STREAK, sky_gain, sheet_t, gain, veil)
    return img.reshape(H, W, 3)


def finish(img, exposure=1.0, bloom=0.11, scale=1.0):
    """ARTISTIC: soft glow, filmic roll-off, sRGB encode -> uint8."""
    x = img * exposure
    b = cv2.GaussianBlur(x, (0, 0), 9 * scale) * 0.6 + cv2.GaussianBlur(x, (0, 0), 34 * scale) * 0.4
    x = x + bloom * b
    # roll off by the brightest channel so hues survive in the highlights
    k = x.max(2, keepdims=True)
    t = 1 - np.exp(-k)
    y = x * (t / np.maximum(k, 1e-6))
    y = y + (1 - y) * np.clip(k - 1.6, 0, None) / (k + 4) * 0.8
    y = np.clip(y, 0, 1)
    y = np.where(y <= 0.0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - 0.055)
    return (y * 255 + 0.5).astype(np.uint8)
