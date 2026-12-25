"""Software renderer for the Apollo 13 return video. CPU only: numba + cv2.

Everything is drawn at true relative scale through a pinhole camera. Units: km.
Geometry is float64, the picture is a linear-light float32 HDR buffer.

    fr = Frame(cam)                    # cam = Camera(...) or look_two(...)
    fr.stars()
    fr.sphere(EARTH, pos, R_body, sun) # all spheres BEFORE any line or dot
    fr.sphere(MOON,  pos, R_body, sun)
    fr.tracks(points, color, intensity, width)
    fr.dot(p, color)
    img = fr.finish()                  # uint8 RGB, (H, W, 3)

All kernels are single-threaded on purpose; use render_video(workers=2).
"""
import hashlib
import math
import multiprocessing as mp
import os
import subprocess
import time
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "1")
import cv2
import numpy as np
from numba import njit

cv2.setNumThreads(1)
W0, H0 = 1080, 1350
HERE = Path(__file__).resolve().parent
TEX = HERE.parent / "data" / "textures"
R_EARTH, R_MOON = 6378.137, 1737.4
# no nnan/ninf: NaN marks breaks between tracks
_jit = njit(cache=True, nogil=True, error_model="numpy", fastmath={"nsz", "arcp", "contract", "afn", "reassoc"})


# ---------------------------------------------------------------- small maths
def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def smoothstep(x, a=0.0, b=1.0):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def body_matrix(pole, prime):
    """Inertial->body matrix. pole: north axis, prime: direction that lon 0, lat 0 faces."""
    z = unit(pole)
    x = np.asarray(prime, float)
    x = unit(x - z * (x @ z))
    return np.array([x, np.cross(z, x), z])


# --------------------------------------------------------------------- camera
class Camera:
    """fov = vertical, degrees. shift=(sx, sy) slides the picture in half-heights
    (+x right, +y up) without rotating, so look_at need not be at the centre."""

    def __init__(self, pos, look_at, up=(0, 0, 1), fov=10.0, scale=1.0, shift=(0, 0)):
        f = unit(np.asarray(look_at, float) - np.asarray(pos, float))
        r = np.cross(f, np.asarray(up, float))
        r = unit(r if np.linalg.norm(r) > 1e-9 else np.cross(f, (0.3, 0.5, 0.8)))
        self._set(pos, np.array([r, np.cross(r, f), f]), fov, scale, shift)

    def _set(self, pos, R, fov, scale, shift=(0, 0)):
        self.pos = np.asarray(pos, float)
        self.R = np.ascontiguousarray(R, dtype=float)  # rows: right, up, forward
        self.fov, self.scale = float(fov), float(scale)
        self.W, self.H = int(round(W0 * scale / 2)) * 2, int(round(H0 * scale / 2)) * 2
        self.focal = (self.H / 2) / math.tan(math.radians(fov) / 2)  # px
        self.cx = (self.W - 1) / 2 + shift[0] * self.H / 2
        self.cy = (self.H - 1) / 2 - shift[1] * self.H / 2

    @classmethod
    def from_basis(cls, pos, R, fov, scale=1.0, shift=(0, 0)):
        c = cls.__new__(cls)
        c._set(pos, R, fov, scale, shift)
        return c

    def project(self, p):
        """World point(s) -> (x px, y px, depth km). NaN behind the camera."""
        q = (np.atleast_2d(np.asarray(p, float)) - self.pos) @ self.R.T
        z = np.where(q[:, 2] > 0, q[:, 2], np.nan)
        out = np.stack([self.cx + self.focal * q[:, 0] / z, self.cy - self.focal * q[:, 1] / z, z], 1)
        return out[0] if np.ndim(p) == 1 else out


def look_two(pos, A, B, a_xy, b_xy, scale=1.0, fov=None):
    """Camera at pos that puts world point A at screen a_xy and B at b_xy
    (half-height units, x right, y up, so y=+-1 are the edges and x=+-0.8).
    Solves orientation and fov; with fov given, A is exact and B only sets the roll."""
    pos = np.asarray(pos, float)
    a, b = unit(np.asarray(A, float) - pos), unit(np.asarray(B, float) - pos)
    ang = math.atan2(np.linalg.norm(np.cross(a, b)), a @ b)
    ray = lambda q, T: unit((q[0] * T, q[1] * T, 1.0))
    if fov is None:
        lo, hi = 1e-7, math.tan(math.radians(80))
        for _ in range(200):
            T = math.sqrt(lo * hi)
            u, v = ray(a_xy, T), ray(b_xy, T)
            if math.atan2(np.linalg.norm(np.cross(u, v)), u @ v) < ang:
                lo = T
            else:
                hi = T
        fov = 2 * math.degrees(math.atan(T))
    T = math.tan(math.radians(fov) / 2)
    u, v = ray(a_xy, T), ray(b_xy, T)

    def frame(p, q, s):  # screen axes (right, up, forward) are left-handed in this order
        n = unit(np.cross(p, q)) * s
        return np.array([p, n, np.cross(n, p) * s])

    S, Wd = frame(u, v, -1.0), frame(a, b, 1.0)
    return Camera.from_basis(pos, S.T @ Wd, fov, scale)


def orbit(center, radius, az, el, x_axis=(1, 0, 0), up=(0, 0, 1)):
    """Point on a sphere about center: az, el in degrees, az from x_axis about up."""
    z = unit(up)
    x = np.asarray(x_axis, float)
    x = unit(x - z * (x @ z))
    y, a, e = np.cross(z, x), math.radians(az), math.radians(el)
    return np.asarray(center, float) + radius * (math.cos(e) * (math.cos(a) * x + math.sin(a) * y) + math.sin(e) * z)


# ------------------------------------------------------------------- textures
def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


_LUT = _lin(np.arange(256) / 255.0).astype(np.float32)


def _mips(a, enc):
    out = [a]
    while min(a.shape[:2]) > 4:
        a = cv2.resize(a, (a.shape[1] // 2, a.shape[0] // 2), interpolation=cv2.INTER_AREA)
        out.append(a)
    lv = [enc(x).reshape(x.shape[0], x.shape[1], -1) for x in out]
    dims = np.array([(x.shape[1], x.shape[0]) for x in lv], np.int64)
    offs = np.concatenate([[0], np.cumsum([x.size for x in lv])[:-1]]).astype(np.int64)
    return np.concatenate([x.ravel() for x in lv]), offs, dims


def _srgb8(x):
    x = np.clip(x, 0, 1)
    return np.uint8(np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055) * 255 + 0.5)


@lru_cache(None)
def _load(kind):
    rgb = lambda n: _LUT[cv2.imread(str(TEX / n), cv2.IMREAD_COLOR)[..., ::-1]]
    none = (np.zeros(8, np.float32), np.zeros(1, np.int64), np.ones((1, 2), np.int64))
    if kind == "moon":
        a = rgb("moon_color.jpg")
        m = a.mean((0, 1))
        col = _mips(m * (a / m) ** 1.45, _srgb8)  # the map is low contrast; stretch about its mean
        h = cv2.imread(str(TEX / "moon_height.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) * 2e-3  # km
        n, m = h.shape
        lat = (0.5 - (np.arange(n) + 0.5) / n) * math.pi
        dx = 2 * math.pi / m * R_MOON * np.maximum(np.cos(lat), 0.05)[:, None]
        sx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * dx)
        sy = -np.gradient(h, axis=0) / (math.pi / n * R_MOON)
        return col, _mips(np.stack([sx, sy], -1).astype(np.float32), lambda x: x)
    c = rgb("earth_color.jpg")
    sea = np.clip((c[..., 2] - 1.25 * np.maximum(c[..., 0], c[..., 1])) / 0.012, 0, 1)
    sea = np.maximum(sea, (c.max(-1) < 0.012).astype(np.float32))
    sea = cv2.GaussianBlur(sea, (0, 0), 1.0)
    # The map tints sea-floor depth; real oceans from space are a more even dark blue.
    deep = np.array([0.010, 0.030, 0.085], np.float32)
    c = c * (1 - sea[..., None]) + (0.75 * deep + 0.25 * c) * sea[..., None]
    cl = _LUT[cv2.imread(str(TEX / "earth_clouds.jpg"), 0)] ** 0.75
    cl = cv2.resize(cl, (c.shape[1] // 2, c.shape[0] // 2), interpolation=cv2.INTER_LINEAR)
    s2 = cv2.resize(sea, (cl.shape[1], cl.shape[0]), interpolation=cv2.INTER_AREA)
    return _mips(c, _srgb8), _mips(np.stack([cl, s2], -1).astype(np.float32), lambda x: x)


class Body:
    def __init__(self, kind, radius, **k):
        self.kind, self.radius = kind, radius
        self.gain = k.get("gain", 1.0)
        self.ambient = np.array(k.get("ambient", (0.004, 0.005, 0.008)), np.float32)
        self.atm = k.get("atm", 0.0)  # atmosphere glow strength
        self.atm_h = k.get("atm_h", 45.0)  # glow e-folding height, km
        self.clouds = k.get("clouds", 0.0)
        self.specular = k.get("specular", 0.0)
        self.relief = k.get("relief", 0.0)  # 1 = true LOLA slopes

    def but(self, **k):
        b = Body.__new__(Body)
        b.__dict__.update(self.__dict__)
        b.__dict__.update({a: (np.array(v, np.float32) if a == "ambient" else v) for a, v in k.items()})
        return b


EARTH = Body("earth", R_EARTH, gain=2.7, ambient=(0.022, 0.032, 0.055), atm=1.0, clouds=0.85, specular=0.5)
MOON = Body("moon", R_MOON, gain=2.5, ambient=(0.034, 0.044, 0.068), relief=1.0)


@_jit
def _bil(d, o, w, h, nc, c, u, v):
    x, y = u * w - 0.5, v * h - 0.5
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - x0, y - y0
    x1, y1 = (x0 + 1) % w, min(max(y0 + 1, 0), h - 1)
    x0, y0 = x0 % w, min(max(y0, 0), h - 1)
    a = d[o + (y0 * w + x0) * nc + c] * (1 - fx) + d[o + (y0 * w + x1) * nc + c] * fx
    b = d[o + (y1 * w + x0) * nc + c] * (1 - fx) + d[o + (y1 * w + x1) * nc + c] * fx
    return a * (1 - fy) + b * fy


@_jit
def _bil3(d, lut, o, w, h, u, v):
    x, y = u * w - 0.5, v * h - 0.5
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    fx, fy = np.float32(x - x0), np.float32(y - y0)
    x1, y1 = (x0 + 1) % w, min(max(y0 + 1, 0), h - 1)
    x0, y0 = x0 % w, min(max(y0, 0), h - 1)
    r = g = b = np.float32(0)
    for k in range(4):
        wt = (fx if k & 1 else 1 - fx) * (fy if k & 2 else 1 - fy)
        j = o + ((y1 if k & 2 else y0) * w + (x1 if k & 1 else x0)) * 3
        r += wt * lut[d[j]]
        g += wt * lut[d[j + 1]]
        b += wt * lut[d[j + 2]]
    return r, g, b


@_jit
def _uv(nx, ny, nz):
    return math.atan2(ny, nx) / (2 * math.pi) + 0.5, 0.5 - math.asin(min(1.0, max(-1.0, nz))) / math.pi


@_jit
def _sphere(img, zb, cv, x0, x1, y0, y1, cx, cy, foc, C, Rad, M, sun, fill, ss, moon,
            cd, co, cs, ad, ao, ash, lut, gain, amb, atm, atm_h, clouds, spec, relief, amax):
    """Everything in camera space (x right, y up, z forward). M: camera->body rotation."""
    D2 = C[0] ** 2 + C[1] ** 2 + C[2] ** 2
    D = math.sqrt(D2)
    ttan = math.sqrt(max(D2 - Rad * Rad, 1e-6))
    pxkm = ttan / foc / ss  # size of a (sub)pixel at the limb, km
    LT = cs[0, 0] / (2 * math.pi)  # texels per radian
    cosph = -(sun[0] * C[0] + sun[1] * C[1] + sun[2] * C[2]) / D
    ph = math.degrees(math.acos(min(1.0, max(-1.0, cosph))))
    # McEwen lunar-Lambert weight as a function of phase angle
    Lm = min(1.0, max(0.0, 1 - 0.019 * ph + 2.42e-4 * ph * ph - 1.46e-6 * ph ** 3))
    phase = 0.55 + 0.45 * math.exp(-ph / 60.0)
    inv = 1.0 / (ss * ss)
    for j in range(y0, y1):
        for i in range(x0, x1):
            ar = ag = ab = 0.0
            cov = gr = gg = gb = 0.0
            zz = 0.0
            for q in range(ss * ss):
                dx = (i + ((q % ss) + 0.5) / ss - 0.5 - cx) / foc
                dy = -(j + ((q // ss) + 0.5) / ss - 0.5 - cy) / foc
                n = 1.0 / math.sqrt(dx * dx + dy * dy + 1)
                dx *= n
                dy *= n
                dz = n
                b = C[0] * dx + C[1] * dy + C[2] * dz
                # impact parameter from the cross product (accurate when D >> Rad)
                kx, ky, kz = C[1] * dz - C[2] * dy, C[2] * dx - C[0] * dz, C[0] * dy - C[1] * dx
                p = math.sqrt(kx * kx + ky * ky + kz * kz)
                if atm > 0 and p > Rad - pxkm and p < Rad + 14 * atm_h and b > 0:
                    m = 1.0 / p
                    mx, my, mz = (b * dx - C[0]) * m, (b * dy - C[1]) * m, (b * dz - C[2]) * m
                    mu = mx * sun[0] + my * sun[1] + mz * sun[2]
                    lit = min(1.0, max(0.0, (mu + 0.22) / 0.55))
                    lit = lit * lit * (3 - 2 * lit)
                    hh = max(0.0, p - Rad) / atm_h
                    w = atm * (0.85 * math.exp(-hh) + 0.10 * math.exp(-hh * 0.28)) * (lit + 0.015)
                    w *= min(1.0, max(0.0, (p - Rad) / pxkm + 0.5))
                    red = math.exp(-((mu + 0.02) / 0.10) ** 2)
                    gr += w * (0.20 + 0.35 * red)
                    gg += w * (0.46 + 0.05 * red)
                    gb += w * (1.00 - 0.35 * red)
                a = (Rad - p) / pxkm + 0.5
                if a <= 0 or b <= 0:
                    continue
                a = min(a, 1.0)
                h = Rad * Rad - p * p
                t = b - math.sqrt(h) if h > 0 else b
                nx, ny, nz = t * dx - C[0], t * dy - C[1], t * dz - C[2]
                m = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                nx *= m
                ny *= m
                nz *= m
                mu = max(0.03, -(nx * dx + ny * dy + nz * dz))
                # texture: mip level from the short axis, taps along the long axis
                bx = M[0, 0] * nx + M[0, 1] * ny + M[0, 2] * nz
                by = M[1, 0] * nx + M[1, 1] * ny + M[1, 2] * nz
                bz = M[2, 0] * nx + M[2, 1] * ny + M[2, 2] * nz
                foot = t / foc / ss / Rad  # radians on the surface across the view
                nt = min(6, max(1, int(1 / mu + 0.5)))
                foot = max(foot, foot / mu / nt * 0.8)
                lod = min(max(math.log2(max(foot * LT, 1e-6)), 0.0), len(co) - 1.001)
                l0 = int(lod)
                fl = np.float32(lod - l0)
                # surface tangent pointing along the view (long axis), body frame
                tx, ty, tz = dx + mu * nx, dy + mu * ny, dz + mu * nz
                tm = math.sqrt(tx * tx + ty * ty + tz * tz) + 1e-12
                ex = (M[0, 0] * tx + M[0, 1] * ty + M[0, 2] * tz) / tm
                ey = (M[1, 0] * tx + M[1, 1] * ty + M[1, 2] * tz) / tm
                ez = (M[2, 0] * tx + M[2, 1] * ty + M[2, 2] * tz) / tm
                r = g = bl = 0.0
                for k in range(nt):
                    if nt > 1:
                        e = ((k + 0.5) / nt - 0.5) * (t / foc / ss / Rad / mu)
                        vx, vy, vz = bx + ex * e, by + ey * e, bz + ez * e
                        s = 1 / math.sqrt(vx * vx + vy * vy + vz * vz)
                        u, v = _uv(vx * s, vy * s, vz * s)
                    else:
                        u, v = _uv(bx, by, bz)
                    A = _bil3(cd, lut, co[l0], cs[l0, 0], cs[l0, 1], u, v)
                    B = A if fl < 0.02 else _bil3(cd, lut, co[l0 + 1], cs[l0 + 1, 0], cs[l0 + 1, 1], u, v)
                    r += A[0] * (1 - fl) + B[0] * fl
                    g += A[1] * (1 - fl) + B[1] * fl
                    bl += A[2] * (1 - fl) + B[2] * fl
                r /= nt
                g /= nt
                bl /= nt
                u, v = _uv(bx, by, bz)
                la = min(max(math.log2(max(foot * (1.0 + 0.5 * (nt - 1)) * ash[0, 0] / (2 * math.pi), 1e-6)), 0.0), len(ao) - 1.001)
                l1 = int(la)
                f1 = la - l1
                a0 = _bil(ad, ao[l1], ash[l1, 0], ash[l1, 1], 2, 0, u, v) * (1 - f1) \
                    + _bil(ad, ao[l1 + 1], ash[l1 + 1, 0], ash[l1 + 1, 1], 2, 0, u, v) * f1
                a1 = _bil(ad, ao[l1], ash[l1, 0], ash[l1, 1], 2, 1, u, v) * (1 - f1) \
                    + _bil(ad, ao[l1 + 1], ash[l1 + 1, 0], ash[l1 + 1, 1], 2, 1, u, v) * f1
                fil = 0.35 + 0.65 * max(0.0, nx * fill[0] + ny * fill[1] + nz * fill[2])
                if moon:
                    mu0g = nx * sun[0] + ny * sun[1] + nz * sun[2]
                    mu0 = mu0g
                    if relief > 0 and mu0g > -0.12:
                        # sun in body frame, slopes along local east/north
                        sx = M[0, 0] * sun[0] + M[0, 1] * sun[1] + M[0, 2] * sun[2]
                        sy = M[1, 0] * sun[0] + M[1, 1] * sun[1] + M[1, 2] * sun[2]
                        sz = M[2, 0] * sun[0] + M[2, 1] * sun[1] + M[2, 2] * sun[2]
                        cl = math.sqrt(bx * bx + by * by) + 1e-9
                        e1, e2 = -by / cl, bx / cl
                        n1, n2, n3 = -bz * bx / cl, -bz * by / cl, cl
                        se, sn = a0 * relief, a1 * relief
                        mu0 = (mu0g - se * (e1 * sx + e2 * sy) - sn * (n1 * sx + n2 * sy + n3 * sz)) \
                            / math.sqrt(1 + se * se + sn * sn)
                        # past the geometric terminator only raised ground is still lit
                        mu0 *= min(1.0, max(0.0, (mu0g + 0.035) / 0.05))
                    mu0 = max(0.0, mu0)
                    sh = gain * phase * (Lm * 2 * mu0 / (mu0 + mu + 1e-6) + (1 - Lm) * mu0)
                    r, g, bl = r * (sh + amb[0] * fil), g * (sh + amb[1] * fil), bl * (sh + amb[2] * fil)
                else:
                    mu0 = nx * sun[0] + ny * sun[1] + nz * sun[2]
                    day = min(1.0, max(0.0, (mu0 + 0.06) / 0.2))
                    day = day * day * (3 - 2 * day) * max(0.0, 0.05 + 0.95 * mu0)
                    cl = min(1.0, a0 * clouds * 1.25)
                    r, g, bl = r * (1 - cl) + 0.80 * cl, g * (1 - cl) + 0.82 * cl, bl * (1 - cl) + 0.86 * cl
                    warm = math.exp(-max(0.0, mu0) / 0.10)
                    fr, fg, fb = r * day, g * day * (1 - 0.22 * warm), bl * day * (1 - 0.42 * warm)
                    if spec > 0 and mu0 > 0:
                        hx, hy, hz = sun[0] - dx, sun[1] - dy, sun[2] - dz
                        hm = math.sqrt(hx * hx + hy * hy + hz * hz)
                        s = max(0.0, (nx * hx + ny * hy + nz * hz) / hm)
                        s = spec * a1 * (1 - cl) * (s ** 60 * 0.35 + s ** 400 * 0.5) * day
                        fr += s
                        fg += s * 0.92
                        fb += s * 0.78
                    # air in front of the disc: blue veil that thickens to the limb
                    air = (0.016 + 0.40 * (1 - mu) ** 3.2) * min(1.0, day * 1.4 + 0.06 * math.exp(-(mu0 / 0.09) ** 2)) * min(1.0, atm)
                    tr = 1 - 0.55 * (1 - mu) ** 3
                    r = gain * (fr * tr + 0.30 * air) + r * amb[0] * fil
                    g = gain * (fg * tr + 0.56 * air) + g * amb[1] * fil
                    bl = gain * (fb * tr + 1.05 * air) + bl * amb[2] * fil
                ar += a * r
                ag += a * g
                ab += a * bl
                cov += a
                zz += a * t * dz
            if cov > 0:
                z = zz / cov
                cov *= inv
                # an older sphere in front hides this one
                keep = 1.0 - cv[j, i] if z > zb[j, i] else 1.0
                k = 1 - cov * keep
                img[j, i, 0] = img[j, i, 0] * k + ar * inv * keep
                img[j, i, 1] = img[j, i, 1] * k + ag * inv * keep
                img[j, i, 2] = img[j, i, 2] * k + ab * inv * keep
                if z < zb[j, i] or cov > cv[j, i]:
                    if cov >= 0.5 or cv[j, i] < 0.5:
                        zb[j, i] = z
                        cv[j, i] = max(cv[j, i], cov)
            if gb > 0:
                k = (1.0 - cv[j, i] if zb[j, i] < C[2] - Rad else 1.0) * inv * amax
                img[j, i, 0] += gr * k
                img[j, i, 1] += gg * k
                img[j, i, 2] += gb * k


# ---------------------------------------------------------------------- lines
_CN = 256  # samples per sigma
_CDF = np.array([0.5 * (1 + math.erf(k / _CN / math.sqrt(2))) for k in range(-4 * _CN, 4 * _CN + 2)], np.float32)


@_jit
def _seg(buf, zb, cv, W, H, x0, y0, z0, x1, y1, z1, r0, g0, b0, r1, g1, b1, sig, amp, cdf):
    """Add one segment: line integral of a 2D gaussian. Pieces of a line add up
    exactly to the whole line, so joints and vertex density leave no trace."""
    dx, dy = x1 - x0, y1 - y0
    L = math.sqrt(dx * dx + dy * dy)
    if L < 1e-9:
        return
    ux, uy = dx / L, dy / L
    ext = 3.2 * sig
    inv = 1.0 / sig
    steep = abs(uy) > abs(ux)
    if steep:
        lo, hi, m0, n0, sl = min(y0, y1), max(y0, y1), y0, x0, ux / uy
        M, N, half = H, W, ext / abs(uy)
    else:
        lo, hi, m0, n0, sl = min(x0, x1), max(x0, x1), x0, y0, uy / ux
        M, N, half = W, H, ext / abs(ux)
    nlo = (min(x0, x1) if steep else min(y0, y1)) - ext
    nhi = (max(x0, x1) if steep else max(y0, y1)) + ext
    for a in range(max(0, int(math.ceil(lo - ext))), min(M - 1, int(math.floor(hi + ext))) + 1):
        c = n0 + (a - m0) * sl
        q0 = max(0, int(math.ceil(max(c - half, nlo))))
        q1 = min(N - 1, int(math.floor(min(c + half, nhi))))
        for q in range(q0, q1 + 1):
            i, j = (q, a) if steep else (a, q)
            px, py = i - x0, j - y0
            s = px * ux + py * uy
            d = (px * uy - py * ux) * inv
            if d > 3.2 or d < -3.2:
                continue
            t0, t1 = s * inv, (s - L) * inv
            if t0 <= -4 or t1 >= 4:
                continue
            w = cdf[int((min(t0, 4.0) + 4) * _CN)] - cdf[int((max(t1, -4.0) + 4) * _CN)]
            w *= amp * math.exp(-0.5 * d * d)
            f = min(1.0, max(0.0, s / L))
            if cv[j, i] > 0:
                # 1/z is what varies linearly on screen
                z = 1.0 / ((1 - f) / z0 + f / z1)
                if z > zb[j, i]:
                    w *= 1 - cv[j, i]
            buf[j, i, 0] += w * (r0 + (r1 - r0) * f)
            buf[j, i, 1] += w * (g0 + (g1 - g0) * f)
            buf[j, i, 2] += w * (b0 + (b1 - b0) * f)


@_jit
def _clip(x0, y0, x1, y1, lo, hx, hy):
    a, b = 0.0, 1.0
    dx, dy = x1 - x0, y1 - y0
    for p, q in ((-dx, x0 - lo), (dx, hx - x0), (-dy, y0 - lo), (dy, hy - y0)):
        if p == 0:
            if q < 0:
                return 1.0, 0.0
        elif p < 0:
            a = max(a, q / p)
        else:
            b = min(b, q / p)
    return a, b


@_jit
def _polyline(buf, zb, cv, W, H, P, col, inten, pos, R, foc, cx, cy, near, sig, amp, step, smooth, cdf):
    """P (N,3) with NaN breaks. Merges sub-pixel vertices, rounds coarse corners."""
    N = len(P)
    drawn = 0
    Q = np.empty((4, 3))
    have = False  # pending start point, camera space + colour
    ax = ay = az = 0.0
    ar = ag = ab = 0.0
    lim = 4 * sig + 2
    for i in range(N):
        ok = P[i, 0] == P[i, 0] and abs(P[i, 0]) < 1e30 and P[i, 1] == P[i, 1]
        if not ok:
            have = False
            continue
        dx, dy, dz = P[i, 0] - pos[0], P[i, 1] - pos[1], P[i, 2] - pos[2]
        X = R[0, 0] * dx + R[0, 1] * dy + R[0, 2] * dz
        Y = R[1, 0] * dx + R[1, 1] * dy + R[1, 2] * dz
        Z = R[2, 0] * dx + R[2, 1] * dy + R[2, 2] * dz
        k = inten[i]
        cr, cg, cb = col[i, 0] * k, col[i, 1] * k, col[i, 2] * k
        if not have:
            have = True
            ax, ay, az, ar, ag, ab = X, Y, Z, cr, cg, cb
            last = i
            continue
        nxt = i + 1 < N and P[i + 1, 0] == P[i + 1, 0]
        if Z > near and az > near:
            ex = foc * (X / Z - ax / az)
            ey = foc * (Y / Z - ay / az)
            L2 = ex * ex + ey * ey
            if L2 < step * step and nxt:
                continue  # merge: keep the old start, skip this vertex
        else:
            L2 = 0.0
        # subdivide long bends with a Catmull-Rom curve (chord-length knots)
        n = 1
        if smooth and L2 > 64 and last == i - 1 and i >= 2 and nxt and P[i - 2, 0] == P[i - 2, 0]:
            t1 = math.sqrt((P[i-1, 0]-P[i-2, 0])**2 + (P[i-1, 1]-P[i-2, 1])**2 + (P[i-1, 2]-P[i-2, 2])**2)
            t2 = math.sqrt((P[i, 0]-P[i-1, 0])**2 + (P[i, 1]-P[i-1, 1])**2 + (P[i, 2]-P[i-1, 2])**2)
            t3 = math.sqrt((P[i+1, 0]-P[i, 0])**2 + (P[i+1, 1]-P[i, 1])**2 + (P[i+1, 2]-P[i, 2])**2)
            if t1 > 0 and t2 > 0 and t3 > 0:
                n = int(min(24.0, max(1.0, math.sqrt(L2) / 7)))
                for c in range(3):
                    # end tangents times t2 (Hermite form), rotated to camera axes below
                    v1 = (P[i-1, c]-P[i-2, c]) / t1
                    v2 = (P[i, c]-P[i-1, c]) / t2
                    v3 = (P[i+1, c]-P[i, c]) / t3
                    Q[0, c] = t2 * (v1 * t2 + v2 * t1) / (t1 + t2)
                    Q[1, c] = t2 * (v2 * t3 + v3 * t2) / (t2 + t3)
                for m in range(2):
                    u, v, w = Q[m, 0], Q[m, 1], Q[m, 2]
                    for c in range(3):
                        Q[m, c] = R[c, 0] * u + R[c, 1] * v + R[c, 2] * w
        px, py, pz, pr, pg, pb = ax, ay, az, ar, ag, ab
        for m in range(1, n + 1):
            if m == n:
                qx, qy, qz, f = X, Y, Z, 1.0
            else:
                f = m / n
                h1 = f * f * (3 - 2 * f)
                h2, h3 = f * (1 - f) ** 2, f * f * (f - 1)
                qx = ax + (X - ax) * h1 + Q[0, 0] * h2 + Q[1, 0] * h3
                qy = ay + (Y - ay) * h1 + Q[0, 1] * h2 + Q[1, 1] * h3
                qz = az + (Z - az) * h1 + Q[0, 2] * h2 + Q[1, 2] * h3
            qr, qg, qb = ar + (cr - ar) * f, ag + (cg - ag) * f, ab + (cb - ab) * f
            ux, uy, uz, wx, wy, wz = px, py, pz, qx, qy, qz
            if (uz > near or wz > near) and (pr + pg + pb + qr + qg + qb) > 0:
                if uz < near:
                    s = (near - uz) / (wz - uz)
                    ux, uy, uz = ux + s * (wx - ux), uy + s * (wy - uy), near
                if wz < near:
                    s = (near - wz) / (uz - wz)
                    wx, wy, wz = wx + s * (ux - wx), wy + s * (uy - wy), near
                x0, y0 = cx + foc * ux / uz, cy - foc * uy / uz
                x1, y1 = cx + foc * wx / wz, cy - foc * wy / wz
                a, b = _clip(x0, y0, x1, y1, -lim, W + lim, H + lim)
                if a < b:
                    iz0, iz1 = 1 / uz, 1 / wz
                    _seg(buf, zb, cv, W, H, x0 + a*(x1-x0), y0 + a*(y1-y0), 1/(iz0 + a*(iz1-iz0)),
                         x0 + b*(x1-x0), y0 + b*(y1-y0), 1/(iz0 + b*(iz1-iz0)),
                         pr + a*(qr-pr), pg + a*(qg-pg), pb + a*(qb-pb),
                         pr + b*(qr-pr), pg + b*(qg-pg), pb + b*(qb-pb), sig, amp, cdf)
                    drawn += 1
            px, py, pz, pr, pg, pb = qx, qy, qz, qr, qg, qb
        ax, ay, az, ar, ag, ab = X, Y, Z, cr, cg, cb
        last = i
    return drawn


@_jit
def _merge(img, buf, knee, white):
    H, W, _ = img.shape
    for j in range(H):
        for i in range(W):
            r, g, b = buf[j, i, 0], buf[j, i, 1], buf[j, i, 2]
            m = max(r, max(g, b))
            if m <= 0:
                continue
            if knee > 0:
                # log curve: linear for one line, keeps strands apart where hundreds overlap
                k = np.float32(knee * math.log1p(m / knee) / m)
                l = m * k
                # dense places drift towards a paler tint of the same hue (orange -> gold)
                e = 1 - white * (1 - k)
                r, g, b = l * (r / m) ** e, l * (g / m) ** e, l * (b / m) ** e
            img[j, i, 0] += r
            img[j, i, 1] += g
            img[j, i, 2] += b
            buf[j, i, 0] = buf[j, i, 1] = buf[j, i, 2] = 0


# ---------------------------------------------------------------------- stars
@lru_cache(None)
def _starfield(seed=13, n_faint=420000):
    """Real naked-eye stars (J2000 equatorial) + seeded faint ones, mag 6-10.6."""
    a = np.loadtxt(TEX / "stars.csv", delimiter=",")
    ra, de = np.radians(a[:, 0]), np.radians(a[:, 1])
    d = np.stack([np.cos(de) * np.cos(ra), np.cos(de) * np.sin(ra), np.sin(de)], 1)
    rng = np.random.default_rng(seed)
    v = rng.normal(size=(n_faint * 2, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    gal = np.array([-0.8677, -0.1981, 0.4560])  # north galactic pole
    v = v[rng.random(len(v)) < 0.3 + 0.7 * np.exp(-np.abs(v @ gal) / 0.22)][:n_faint]
    u = rng.random(len(v))
    mag = 10.6 + np.log10(np.maximum(u, 10 ** (-0.5 * 4.6))) / 0.5  # N(<m) ~ 10^(0.5 m)
    bv = np.concatenate([a[:, 3], np.clip(rng.normal(0.65, 0.4, len(v)), -0.2, 1.7)])
    c = np.stack([
        np.interp(bv, [-0.3, 0.3, 0.8, 1.7], [0.68, 0.92, 1.0, 1.0]),
        np.interp(bv, [-0.3, 0.3, 0.8, 1.7], [0.80, 0.95, 0.92, 0.76]),
        np.interp(bv, [-0.3, 0.3, 0.8, 1.7], [1.0, 1.0, 0.82, 0.52])], 1)
    return np.concatenate([d, v]), np.concatenate([a[:, 2], mag]), c.astype(np.float32)


@_jit
def _stars(img, cvg, D, mag, col, R, foc, cx, cy, gain, m0, sig):
    H, W, _ = img.shape
    for k in range(len(D)):
        z = R[2, 0] * D[k, 0] + R[2, 1] * D[k, 1] + R[2, 2] * D[k, 2]
        if z <= 0.05 or mag[k] > m0 + 0.8:
            continue
        x = cx + foc * (R[0, 0] * D[k, 0] + R[0, 1] * D[k, 1] + R[0, 2] * D[k, 2]) / z
        y = cy - foc * (R[1, 0] * D[k, 0] + R[1, 1] * D[k, 1] + R[1, 2] * D[k, 2]) / z
        if x < -4 or y < -4 or x > W + 3 or y > H + 3:
            continue
        # compressed magnitude scale; fades to nothing at the limit so zooms don't pop
        b = gain * (min(7.0, 10 ** (-0.4 * 0.95 * (mag[k] - m0))) - 0.497) / 0.9
        if b <= 0:
            continue
        for j in range(max(0, int(y - 3)), min(H, int(y + 4))):
            for i in range(max(0, int(x - 3)), min(W, int(x + 4))):
                w = b * math.exp(-((i - x) ** 2 + (j - y) ** 2) / (2 * sig * sig)) * (1 - cvg[j, i])
                img[j, i, 0] += w * col[k, 0]
                img[j, i, 1] += w * col[k, 1]
                img[j, i, 2] += w * col[k, 2]


@_jit
def _dot(img, zb, cv, x, y, z, s0, s1, col, a0, a1):
    H, W, _ = img.shape
    r = 5 * s1
    for j in range(max(0, int(y - r)), min(H, int(y + r + 1))):
        for i in range(max(0, int(x - r)), min(W, int(x + r + 1))):
            d2 = (i - x) ** 2 + (j - y) ** 2
            c = a0 * math.exp(-d2 / (2 * s0 * s0))
            w = c + a1 * (1 / (1 + d2 / (s1 * s1)) ** 2) * max(0.0, 1 - math.sqrt(d2) / r)
            if cv[j, i] > 0 and z > zb[j, i]:
                w *= 1 - cv[j, i]
                c *= 1 - cv[j, i]
            for k in range(3):
                img[j, i, k] += w * col[k] + 0.6 * c * (1 - col[k])


@_jit
def _tone(img, out, exposure, noise, white):
    H, W, _ = img.shape
    iw2 = 1 / (white * white)
    norm = 1 / (white * (1 + white * iw2) / (1 + white))
    for j in range(H):
        for i in range(W):
            r, g, b = img[j, i, 0] * exposure, img[j, i, 1] * exposure, img[j, i, 2] * exposure
            m = max(r, max(g, b), 1e-9)
            # shoulder on the brightest channel keeps hue; mixed with per-channel so
            # really hot spots still go pale
            t = m * (1 + m * iw2) / (1 + m) * norm / m
            for k in range(3):
                x = max(0.0, img[j, i, k] * exposure)
                x = 0.6 * x * t + 0.4 * x * (1 + x * iw2) / (1 + x) * norm
                x = x * 12.92 if x <= 0.0031308 else 1.055 * min(1.0, x) ** (1 / 2.4) - 0.055
                x = x + 0.22 * (x * x * (3 - 2 * x) - x)  # gentle S curve in display space
                out[j, i, k] = np.uint8(min(255.0, max(0.0, x * 255 + noise[j, i] + 0.5)))


@lru_cache(None)
def _noise(H, W):
    r = np.random.default_rng(1)
    n = r.random((H, W)) - r.random((H, W))
    return (0.7 * (n - cv2.GaussianBlur(n, (0, 0), 1.0))).astype(np.float32)


@lru_cache(None)
def _backdrop(H, W, color):
    y, x = np.mgrid[0:H, 0:W]
    r = np.hypot((x - W / 2) / H, (y - H * 0.5) / H)
    v = 1.0 - 0.62 * smoothstep(r, 0.05, 0.75)
    return (v[..., None] * np.array(color)).astype(np.float32)


# ---------------------------------------------------------------------- frame
class Frame:
    def __init__(self, cam, background=(0.0016, 0.0030, 0.0078)):
        self.cam = cam
        self.img = _backdrop(cam.H, cam.W, tuple(background)).copy()
        self.z = np.full((cam.H, cam.W), np.inf, np.float32)
        self.cov = np.zeros((cam.H, cam.W), np.float32)
        self._buf = np.zeros_like(self.img)
        self._lined = False

    def stars(self, gain=0.11, rot=None, density=170):
        """rot: matrix from J2000 equatorial to the scene frame (identity if the scene
        is ICRF). density = roughly how many stars are on screen at any zoom."""
        c = self.cam
        D, mag, col = _starfield()
        sr = 4 * math.atan(math.tan(math.radians(c.fov / 2))) * math.atan(0.8 * math.tan(math.radians(c.fov / 2)))
        # total N(<10.6) ~ 425000 over the sphere, slope 0.5 per mag
        m0 = min(10.2, 10.6 + 2 * math.log10(max(density * 4 * math.pi / max(sr, 1e-9) / 425000, 1e-4)))
        R = c.R if rot is None else np.ascontiguousarray(c.R @ np.asarray(rot, float))
        s = max(0.55, 0.85 * c.scale)
        _stars(self.img, self.cov, D, mag, col, R, c.focal, c.cx, c.cy, gain * min(1.0, c.scale * 1.3), m0, s)

    def sphere(self, body, center, M, sun_dir, fill_dir=None):
        """M: inertial->body-fixed matrix. sun_dir: from the body towards the Sun.
        fill_dir: where the night-side light comes from (e.g. Earth, for earthshine)."""
        assert not self._lined, "draw spheres before lines and dots"
        c = self.cam
        C = c.R @ (np.asarray(center, float) - c.pos)
        D = np.linalg.norm(C)
        ext = body.radius + (14 * body.atm_h if body.atm > 0 else 0)
        if D <= body.radius * 1.0001:
            raise ValueError("camera is inside a sphere")
        x0, x1, y0, y1 = 0, c.W, 0, c.H
        ang = math.asin(min(1.0, ext / D))
        th = math.atan2(math.hypot(C[0], C[1]), C[2])
        if th - ang > math.radians(75):
            return
        if th + ang < math.radians(75):  # exact box from the tangent planes on each axis
            def span(a, z):
                t = math.atan2(a, z)
                e = math.asin(min(1.0, ext / math.hypot(a, z)))
                return math.tan(t - e), math.tan(t + e)
            a, b = span(C[0], C[2])
            x0, x1 = max(0, int(c.cx + c.focal * a) - 2), min(c.W, int(c.cx + c.focal * b) + 3)
            a, b = span(C[1], C[2])
            y0, y1 = max(0, int(c.cy - c.focal * b) - 2), min(c.H, int(c.cy - c.focal * a) + 3)
        if x0 >= x1 or y0 >= y1:
            return
        rpx = body.radius / D * c.focal
        ss = 1 if rpx > 60 else (2 if rpx > 25 else 4)
        (cd, co, cs), (ad, ao, ash) = _load(body.kind)
        sun = c.R @ unit(sun_dir)
        fill = c.R @ unit(fill_dir) if fill_dir is not None else np.zeros(3)
        amb = body.ambient * (1.0 if fill_dir is not None else 2.0)
        _sphere(self.img, self.z, self.cov, x0, x1, y0, y1, c.cx, c.cy, c.focal, C, body.radius,
                np.ascontiguousarray(np.asarray(M, float) @ c.R.T), sun, fill, ss, body.kind == "moon",
                cd, co, cs, ad, ao, ash, _LUT, body.gain, amb, body.atm, body.atm_h,
                body.clouds, body.specular, body.relief, 0.8)

    def tracks(self, points, color=(1.0, 0.33, 0.05), intensity=1.0, width=1.6, knee=3.0,
               pale=0.8, smooth=True):
        """Additive glowing polylines, depth-tested per pixel against the spheres.
        points (N,3) with NaN rows between tracks, or a list of (Ni,3) arrays.
        color: (3,) or (N,3) linear RGB. intensity: scalar or (N,). width: px at 1080 wide.
        knee: where overlap starts to compress (None = plain addition); one call = one layer.
        pale: how far dense places drift to a lighter tint. Good fan of 256: width 0.6,
        intensity 0.35-0.5. Single hero line: width 2.2, intensity 1.5.
        Returns the number of screen segments drawn."""
        if isinstance(points, (list, tuple)):
            brk = np.full((1, 3), np.nan)
            points = np.concatenate([a for p in points for a in (np.asarray(p, float), brk)])
        P = np.ascontiguousarray(points, dtype=np.float64)
        n = len(P)
        col = np.ascontiguousarray(np.broadcast_to(np.asarray(color, np.float32), (n, 3)))
        it = np.ascontiguousarray(np.broadcast_to(np.asarray(intensity, np.float32), (n,)))
        c = self.cam
        want = width * c.scale / 2.355
        sig = max(math.hypot(want, 0.29), 0.52)  # pixel footprint; never thinner than a pixel can show
        amp = min(1.0, want / sig * 1.15)
        near = 1e-6 * np.linalg.norm(c.pos) + 1e-3
        k = _polyline(self._buf, self.z, self.cov, c.W, c.H, P, col, it, c.pos, c.R, c.focal,
                      c.cx, c.cy, near, sig, amp, 1.6, smooth, _CDF)
        _merge(self.img, self._buf, knee or 0.0, pale)
        self._lined = True
        return k

    def dot(self, p, color=(1.0, 0.86, 0.66), size=5.0, power=3.0, halo=0.16):
        """Glowing head. size = core diameter in px at 1080 wide."""
        x, y, z = self.cam.project(p)
        self._lined = True
        if not np.isfinite(x) or abs(x) > 1e5 or abs(y) > 1e5:
            return
        s = max(0.55, size * self.cam.scale / 2.355)
        _dot(self.img, self.z, self.cov, x, y, z, s, s * 3.2, np.asarray(color, np.float32), power, power * halo)

    def finish(self, exposure=1.0, bloom=0.20, white=4.5, dither=True):
        """Bloom, tone map, dither. Returns uint8 RGB."""
        a = self.img
        H, W = a.shape[:2]
        if bloom > 0:
            lv, src, tot = [], a, 0.0
            wts = (0.30, 0.26, 0.20, 0.14, 0.10)
            for i in range(len(wts)):
                src = cv2.resize(src, (max(2, src.shape[1] // 2), max(2, src.shape[0] // 2)), interpolation=cv2.INTER_AREA)
                src = cv2.GaussianBlur(src, (0, 0), 1.6 * max(self.cam.scale, 0.35) if i == 0 else 1.6)
                lv.append(src)
            up = lv[-1] * wts[-1]
            for i in range(len(wts) - 2, -1, -1):
                up = cv2.resize(up, (lv[i].shape[1], lv[i].shape[0]), interpolation=cv2.INTER_LINEAR)
                up = up + lv[i] * wts[i]
            a = a * (1 - 0.4 * bloom) + bloom * cv2.resize(up, (W, H), interpolation=cv2.INTER_LINEAR)
        out = np.empty((H, W, 3), np.uint8)
        _tone(a.astype(np.float32), out, exposure, _noise(H, W) if dither else np.zeros((H, W), np.float32), white)
        return out


# -------------------------------------------------------------------- encoder
def _ffmpeg(path, w, h, fps, crf, preset):
    return subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
         "-r", str(fps), "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-threads", "1",
         "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)


def _chunk(frame_fn, a, b, path, fps, crf, preset):
    cv2.setNumThreads(1)
    tmp, pipe = path.with_suffix(".part.mp4"), None
    for i in range(a, b):
        f = np.ascontiguousarray(frame_fn(i))
        if pipe is None:
            pipe = _ffmpeg(tmp, f.shape[1], f.shape[0], fps, crf, preset)
        pipe.stdin.write(f.tobytes())
    pipe.stdin.close()
    if pipe.wait():
        raise RuntimeError("ffmpeg failed")
    tmp.rename(path)


def render_video(frame_fn, n_frames, out, tag, fps=30, crf=16, preset="medium", chunk=30, workers=2,
                 frames=None, max_seconds=None):
    """frame_fn(i) -> uint8 RGB. Renders video/chunks/<tag>/AAAAA_BBBBB.mp4 and joins them.
    Finished chunks are reused, so CHANGE tag (or delete the folder) when the scene changes.
    frames=(a, b) limits the range; max_seconds stops starting new chunks after that time.
    Returns out when complete, None while chunks are missing."""
    d = HERE / "chunks" / tag
    d.mkdir(parents=True, exist_ok=True)
    a, b = frames or (0, n_frames)
    todo = [(i, min(i + chunk, b)) for i in range(a, b, chunk)]
    paths = [d / f"{x:05d}_{y:05d}.mp4" for x, y in todo]
    wait = [(x, y, p) for (x, y), p in zip(todo, paths) if not p.exists()]
    if wait:  # load once here; forked workers share the memory
        _load("earth"), _load("moon"), _starfield()
    ctx, live, t0, bad = mp.get_context("fork"), [], time.time(), []
    while (wait and not bad) or live:
        while wait and not bad and len(live) < workers and not (max_seconds is not None and time.time() - t0 > max_seconds):
            x, y, p = wait.pop(0)
            q = ctx.Process(target=_chunk, args=(frame_fn, x, y, p, fps, crf, preset))
            q.start()
            live.append((q, p))
        if not live:
            break
        time.sleep(0.05)
        for q, p in live[:]:
            if not q.is_alive():
                live.remove((q, p))
                if q.exitcode:
                    bad.append(p.name)
                else:
                    print(f"{p.name} done, {time.time() - t0:.0f} s", flush=True)
    if bad:
        raise RuntimeError(f"chunks failed: {bad}")
    if not all(p.exists() for p in paths):
        return None
    lst = d / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in paths))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    "-movflags", "+faststart", str(out)], check=True)
    return out


def file_tag(*paths, extra=""):
    """Short hash of source/data files: a safe chunk tag that changes with them."""
    h = hashlib.sha1(extra.encode())
    for p in paths:
        h.update(Path(p).read_bytes())
    return h.hexdigest()[:10]
