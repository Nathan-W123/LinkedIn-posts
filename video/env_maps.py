"""Numpy-only inputs for the 3D scene: storm sky (equirect) and an animated FFT wind sea (slopes + foam)."""
import os
import numpy as np, cv2
from scipy import fft as sfft
HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.81

def _noise(n, cells, rng):
    """Tileable gradient-like noise, n x n, `cells` features across, about [-1, 1]."""
    g = rng.standard_normal((cells, cells)).astype(np.float32)
    g = np.pad(g, 3, mode="wrap")
    k = n / cells
    m = (np.arange(n, dtype=np.float32) / k) + 3
    mx, my = np.meshgrid(m, m)
    return cv2.remap(g, mx, my, cv2.INTER_CUBIC) * 0.7

def _fbm(n, cells, octs, rng, billow=False, gain=0.5):
    out = np.zeros((n, n), np.float32); a = 1.0; s = 0
    for o in range(octs):
        c = cells * 2 ** o
        if c > n // 2: break
        v = _noise(n, c, rng)
        out += a * ((1 - 2 * np.abs(v)) if billow else v); s += a; a *= gain
    return out / s

def _samp(tex, u, v):
    n = tex.shape[0]
    return cv2.remap(tex, (np.mod(u, 1) * (n - 1)).astype(np.float32), (np.mod(v, 1) * (n - 1)).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

HAZE_COOL, HAZE_WARM, HAZE_K = (.25, .345, .44), (.85, .41, .06), 9.0      # horizon haze: cool + warm * exp(-k (1 - cos(az - sun)))
AZ_HALF, EL_MAX = np.radians(62), np.radians(50)                            # window covered by the sharp sky picture

def _sky_rgb(A, E, sun_az, seed):
    """Radiance for azimuth A (0 = +x, positive to +y) and elevation E. Low storm deck with a warm break under it."""
    rng = np.random.default_rng(seed)
    dz = np.maximum(np.sin(E), 0) + 0.05                   # soft curvature so clouds pile up at the horizon
    px, py = np.cos(E) * np.cos(A) / dz, np.cos(E) * np.sin(A) / dz
    big, bil, fine = _fbm(2048, 6, 8, rng), _fbm(2048, 8, 8, rng, True, .55), _fbm(2048, 24, 7, rng, True, .6)
    s = 0.035
    wx, wy = _samp(big, px * s * .7, py * s * .7), _samp(big, px * s * .7 + .37, py * s * .7 + .61)
    f = lambda ox, oy: (0.55 * _samp(bil, px * s + .05 * wx + ox, py * s * .8 + .05 * wy + oy)
                        + 0.75 * _samp(big, px * s * .55 + ox * .55, py * s * .55 + oy * .55)
                        + 0.20 * _samp(fine, px * s * 1.3 + .03 * wx + ox, py * s * 1.3 + oy))
    d = (f(0, 0) - .28) / .24
    e = (f(.007 * np.cos(sun_az), .007 * np.sin(sun_az)) - .28) / .24
    lit = np.clip((d - e) * 1.5, -1, 1)                    # side of each billow that faces the sun
    dA = np.angle(np.exp(1j * (A - sun_az))); deg = np.degrees(E); up = np.maximum(deg, 0)
    glow = np.exp(-(dA / .42) ** 2) * np.exp(-up / 7); wide = np.exp(-(dA / 1.0) ** 2) * np.exp(-up / 13)
    c = lambda *v: np.array(v, np.float32)
    lerp = lambda a, b, t: a + (b - a) * t[..., None]
    cloud = lerp(c(.055, .078, .112), c(.27, .325, .385), smooth(-1.7, 1.7, -d))
    cloud *= (1 + .42 * lit)[..., None]
    cloud += (np.clip(lit, 0, 1) * wide)[..., None] * c(.66, .32, .08) + wide[..., None] * c(.085, .045, .015)
    clear = c(.33, .43, .52) + glow[..., None] * c(1.9, 1.02, .22) + wide[..., None] * c(.30, .15, .02)
    gap = 1 - smooth(-1.0, 4.4, deg + 1.25 * d + .5 * _samp(fine, A * 2.1, E * 9) - 1.3 * np.exp(-(dA / .7) ** 2))
    img = lerp(cloud, clear, gap * .95)
    hz = (.80 * np.exp(-up / 1.5))[..., None]
    hazec = c(*HAZE_COOL) + np.exp(-HAZE_K * (1 - np.cos(dA)))[..., None] * c(*HAZE_WARM)
    return img * (1 - hz) + hazec * hz

def sky(sharp, light, sun_az=0.30, seed=11, w=6144, h=3072):
    """sharp: window az +-62 deg, el 0..50 deg with v = sqrt(el/50) (extra rows near the horizon). light: small blurred full equirect for lighting."""
    u = (np.arange(w, dtype=np.float32) + .5) / w; v = 1 - (np.arange(h, dtype=np.float32) + .5) / h
    E, A = np.meshgrid(v ** 2 * EL_MAX, (.5 - u) * 2 * AZ_HALF, indexing="ij")
    cv2.imwrite(sharp, _sky_rgb(A, E, sun_az, seed).astype(np.float32)[:, :, ::-1])
    W, H = 1024, 512
    E, A = np.meshgrid((.5 - (np.arange(H, dtype=np.float32) + .5) / H) * np.pi, -((np.arange(W, dtype=np.float32) + .5) / W - .5) * 2 * np.pi, indexing="ij")
    im = _sky_rgb(A, np.maximum(E, 0), sun_az, seed).astype(np.float32)
    im[E < 0] = im[H // 2 - 1][None].repeat((E[:, 0] < 0).sum(), 0).reshape(-1, 3) * np.float32([.30, .36, .40])
    cv2.imwrite(light, cv2.GaussianBlur(im, (0, 0), 3.0)[:, :, ::-1])

def _ifft(a): return sfft.ifft2(a.astype(np.complex64), workers=2)

class Sea:
    """Directional wind sea (JONSWAP-like shape, deep-water dispersion). wind along +y. Real seconds, same clock as the deck."""
    def __init__(s, n=1024, size=420.0, lam=34.0, slope=0.17, seed=5):
        rng = np.random.default_rng(seed); s.n, s.size = n, size
        k1 = 2 * np.pi * np.fft.fftfreq(n, size / n); s.kx, s.ky = np.meshgrid(k1, k1)   # rows = y
        k = np.hypot(s.kx, s.ky); k[0, 0] = 1; kp = 2 * np.pi / lam
        spread = np.where(s.ky > 0, (s.ky / k) ** 4, 0.015)
        P = k ** -4 * np.exp(-1.25 * (kp / k) ** 2) * spread * np.exp(-(k * .45) ** 2); P[0, 0] = 0
        s.h0 = (np.sqrt(P) * (rng.standard_normal((n, n)) + 1j * rng.standard_normal((n, n)))).astype(np.complex64)
        s.k, s.w = k, np.sqrt(G * k)
        sx, sy = s._slopes(0)[:2]; s.h0 *= slope / np.sqrt((sx ** 2 + sy ** 2).mean())
        j = s._jac(0); s.j_lo, s.j_hi = np.percentile(j, [98.3, 99.75])
    def _H(s, t): return s.h0 * np.exp(-1j * s.w * t)          # real part of the ifft = waves along +k
    def _slopes(s, t):
        H = s._H(t); a = _ifft(1j * s.kx * H).real; b = _ifft(1j * s.ky * H).real
        return a.astype(np.float32), b.astype(np.float32)
    def _jac(s, t): return _ifft(s.k * s._H(t)).real      # crest convergence (breaking measure)
    def frame(s, t):
        """n x n x 4 float32: slope x, slope y, foam, 1. Foam keeps a short decaying memory so whitecaps leave trails."""
        sx, sy = s._slopes(t); foam = np.zeros_like(sx)
        for m in range(5):
            foam = np.maximum(foam, smooth(s.j_lo, s.j_hi, s._jac(t - .45 * m)) * .72 ** m)
        return np.dstack([sx, sy, foam.astype(np.float32), np.ones_like(sx)])

def patches(path, seed=3):
    """Tileable grey map: gust patches stretched along the wind + fine foam breakup."""
    rng = np.random.default_rng(seed)
    a = _fbm(1024, 5, 6, rng); b = _fbm(1024, 3, 6, rng)[:, (4 * np.arange(1024)) % 1024]; c = _fbm(1024, 40, 5, rng, True)
    im = np.dstack([smooth(-.9, .9, c), smooth(-.8, .8, b), smooth(-.6, .6, a)])
    cv2.imwrite(path, (im * 65535).astype(np.uint16))
