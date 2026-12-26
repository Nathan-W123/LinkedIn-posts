"""Builds every solid of the machine (mm, z up, same frame as src/machine.py) and writes them to one binary + index.

python3 video/scene.py [out_dir]   -> parts.bin, parts.json   (about 2 min, cached by render.py)
Most parts are signed distance fields -> marching cubes -> decimation, normals taken from the field, so every edge is rounded.
Part frames: see `at` notes; the group matrices come from shots.py."""
import json, os, sys
import numpy as np
from skimage import measure
import fast_simplification as fs
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import machine as m

PI = np.pi
CUT = .2                    # the machine is sliced here (y): bed, plate and cloth are shown from this plane back
SH = m.SHAFT_Z
PARTS = {}


# ------------------------------------------------------------------ distance fields
def box(p, lo, hi, r=0.0):
    lo, hi = np.array(lo, float), np.array(hi, float)
    q = np.abs(p - (lo + hi) / 2) - (hi - lo) / 2 + r
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


AX = {"x": (0, (1, 2)), "y": (1, (0, 2)), "z": (2, (0, 1))}


def cyl(p, ax, c, r, lo, hi, e=0.0):
    i, (a, b) = AX[ax]
    d = np.hypot(p[..., a] - c[0], p[..., b] - c[1]) - r + e
    h = np.abs(p[..., i] - (lo + hi) / 2) - (hi - lo) / 2 + e
    return np.hypot(np.maximum(d, 0), np.maximum(h, 0)) + np.minimum(np.maximum(d, h), 0) - e


def cap(p, a, b, r, r2=None):
    a, b = np.array(a, float), np.array(b, float)
    u = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - u[..., None] * (b - a), axis=-1) - (r if r2 is None else r + (r2 - r) * u)


def slab(p, ax, lo, hi, d2, e):
    """extrude a 2-D field d2 along an axis with rounded edges"""
    i = AX[ax][0]
    h = np.abs(p[..., i] - (lo + hi) / 2) - (hi - lo) / 2 + e
    d = d2 + e
    return np.hypot(np.maximum(d, 0), np.maximum(h, 0)) + np.minimum(np.maximum(d, h), 0) - e


def poly2(x, y, V):
    V = np.asarray(V, float)
    d = np.full(x.shape, 1e18); s = np.ones(x.shape)
    for i in range(len(V)):
        a, b = V[i], V[i - 1]
        e = b - a; wx, wy = x - a[0], y - a[1]
        t = np.clip((wx * e[0] + wy * e[1]) / (e @ e), 0, 1)
        d = np.minimum(d, (wx - e[0] * t) ** 2 + (wy - e[1] * t) ** 2)
        c1, c2, c3 = y >= a[1], y < b[1], e[0] * wy > e[1] * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def su(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def ss(a, b, k):                       # smooth a minus b
    return -su(-a, b, k)


def U(*d):
    return np.minimum.reduce(d)


def ramp(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


# ------------------------------------------------------------------ meshing
def put(name, V, N, mat):
    PARTS[name] = (np.asarray(V, np.float32).reshape(-1, 3), np.asarray(N, np.float32).reshape(-1, 3), mat)
    print(f"{name:16s} {len(PARTS[name][0]) // 3:7d} tris", flush=True)


def corner_normals(T, f, h):
    c = T.mean(1, keepdims=True)
    P = (T + .12 * (c - T)).reshape(-1, 3)
    n = np.stack([f(P + h * e) - f(P - h * e) for e in np.eye(3)], -1)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    return n


def sdf(name, f, lo, hi, step, tris, mat, nh=None):
    lo, hi = np.array(lo, float) - 2.37 * step, np.array(hi, float) + 2.41 * step
    ax = [np.arange(a, b + step, step) for a, b in zip(lo, hi)]
    out = []
    for x in np.array_split(ax[0], max(1, len(ax[0]) * len(ax[1]) * len(ax[2]) // 1500000)):
        g = np.stack(np.meshgrid(x, ax[1], ax[2], indexing="ij"), -1)
        out.append(f(g).astype(np.float32))
    G = np.concatenate(out)
    V, F, _, _ = measure.marching_cubes(G, 0.0, spacing=(step,) * 3)
    V = V + lo
    # marching cubes winding -> outward
    if len(F) > tris:
        V, F = fs.simplify(V.astype(np.float32), F.astype(np.int32), target_count=tris, agg=2)
    T = V[F]
    n = corner_normals(T, f, nh or step * .5)
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    bad = (fn * n.reshape(-1, 3, 3).mean(1)).sum(1) < 0
    T[bad] = T[bad][:, ::-1]; n = n.reshape(-1, 3, 3); n[bad] = n[bad][:, ::-1]
    put(name, T, n, mat)


def lathe(name, prof, mat, ax="y", c=(0, 0), seg=96, raw=False, a0=0, a1=360):
    """prof: list of (radius, height); smooth normals inside gentle bends, hard at sharp ones (profiles carry their own bevels)"""
    P = np.array(prof, float)
    d = P[1:] - P[:-1]
    nn = np.stack([d[:, 1], -d[:, 0]], 1); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
    n0, n1 = nn.copy(), nn.copy()
    for i in range(len(nn) - 1):
        if nn[i] @ nn[i + 1] > .55:
            v = nn[i] + nn[i + 1]; v /= np.linalg.norm(v); n1[i] = v; n0[i + 1] = v
    a = np.radians(np.linspace(a0, a1, seg + 1))
    def pt(r, h, t):
        return np.stack([r * np.sin(t), h, r * np.cos(t)], -1)
    V, N = [], []
    for i in range(len(d)):
        A, B = a[:-1], a[1:]
        o = np.ones(seg)
        q = [pt(P[i, 0] * o, P[i, 1] * o, A), pt(P[i, 0] * o, P[i, 1] * o, B), pt(P[i + 1, 0] * o, P[i + 1, 1] * o, B), pt(P[i + 1, 0] * o, P[i + 1, 1] * o, A)]
        k = [pt(n0[i, 0] * o, n0[i, 1] * o, A), pt(n0[i, 0] * o, n0[i, 1] * o, B), pt(n1[i, 0] * o, n1[i, 1] * o, B), pt(n1[i, 0] * o, n1[i, 1] * o, A)]
        for t in ((0, 1, 2), (0, 2, 3)):
            V.append(np.stack([q[j] for j in t], 1)); N.append(np.stack([k[j] for j in t], 1))
    V, N = np.concatenate(V), np.concatenate(N)
    fn = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
    ok = np.linalg.norm(fn, axis=1) > 1e-9
    V, N, fn = V[ok], N[ok], fn[ok]
    bad = (fn * N.mean(1)).sum(1) < 0
    V[bad] = V[bad][:, ::-1]; N[bad] = N[bad][:, ::-1]
    if ax == "z":
        V, N = V[..., [0, 2, 1]], N[..., [0, 2, 1]]; V, N = V[:, ::-1], N[:, ::-1]
        V = V + np.array([c[0], c[1], 0.])
    elif ax == "y":
        V = V + np.array([c[0], 0., c[1]])
    if raw:
        return V, N
    put(name, V, N, mat)


def rod(r, a, b, e=.4):
    """bevelled cylinder profile"""
    k = [(r - e + e * np.sin(t), e - e * np.cos(t)) for t in np.linspace(0, PI / 2, 5)]
    return [(0, a)] + [(q[0], a + q[1]) for q in k] + [(q[0], b - q[1]) for q in k[::-1]] + [(0, b)]


# ------------------------------------------------------------------ parts
def needle_field(eye_z=m.EYE_H, eye=True, groove=True, scarf=True, length=38.6, eye_w=.23):
    def f(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        r = .45 * np.clip(z / 2.6, 0, 1) ** .72 + .03 + (.55 * ramp(26.4, 28.6, z))
        d = (np.hypot(x, y) - r) * .8
        d = np.maximum(d, z - length); d = np.maximum(d, -z)
        if groove:
            g = np.maximum(np.maximum(np.abs(x) - .2, y + .2), np.maximum(3.4 - z, z - 27) * .3)
            d = ss(d, g, .05)
        if scarf:
            yl = .28 + .3 * (1 - ramp(4.3, 5.1, z) * (1 - ramp(9.0, 10.4, z)))
            d = -su(-d, -(y - yl), .05)
        if eye:
            e = np.hypot(x, np.maximum(np.abs(z - eye_z) - (.8 - eye_w), 0)) - eye_w
            d = ss(d, e, .07)
        return d
    return f


def needles():
    B = ([-1.05, -1.05, 0], [1.05, 1.05, 38.6])
    def mk(name, f, tris=15000):
        # fine low part, coarse shank: two boxes glued at z=14
        T, N = [], []
        for lo, hi, st, n in ((-.02, 14.25, .045, tris), (13.95, 38.6, .1, 5000)):
            sdf("_", lambda p, lo=lo, hi=hi: np.maximum(f(p), np.maximum(lo - p[..., 2], p[..., 2] - hi)), (-1.05, -1.05, lo), (1.05, 1.05, hi), st, n, "steel", .02)
            v, nn, _ = PARTS.pop("_"); T.append(v); N.append(nn)
        put(name, np.concatenate(T), np.concatenate(N), "needle")
    mk("needle", needle_field())
    mk("needle_tail", needle_field(eye=True, eye_z=30.5, groove=False, scarf=False), 9000)
    # the hole travels from the back end to the tip (shot 4)
    zs = np.linspace(30.5, m.EYE_H, 34)
    for i, z in enumerate(zs):
        k = i / 33
        f = needle_field(eye_z=z, groove=False, scarf=False)
        T, N = [], []
        lo, hi = max(z - 1.6, 0), z + 1.6
        for a, b, st, n in ((-.02, lo + .15, .07, 3500), (lo - .15, hi + .15, .045, 7000), (hi - .15, 38.6, .09, 4500)):
            if b - a < .2:
                continue
            sdf("_", lambda p, a=a, b=b: np.maximum(f(p), np.maximum(a - p[..., 2], p[..., 2] - b)), (-1.05, -1.05, a), (1.05, 1.05, b), st, n, "steel", .02)
            v, nn, _ = PARTS.pop("_"); T.append(v); N.append(nn)
        put(f"morph{i:02d}", np.concatenate(T), np.concatenate(N), "needle")

    def hand(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        r = .62 * np.clip(z / 9, 0, 1) ** .6 + .03
        fl = ramp(29, 32.5, z)
        r = r * (1 - .55 * ramp(34.6, 36.2, z))
        d = (np.hypot(x / (1 + .22 * fl), y * (1 + .25 * fl)) - r) * .75
        d = np.maximum(np.maximum(d, z - 36.), -z)
        e = np.hypot(x, np.maximum(np.abs(z - 32.8) - 1.15, 0)) - .33
        return ss(d, e, .1)
    sdf("hand_needle", hand, (-1, -1, 0), (1, 1, 36), .06, 22000, "needle", .03)


def bar():
    def f(p, up=0.0):
        z = p[..., 2]
        r = 1.95 + 1.55 * ramp(39.5, 46, z)
        d = np.maximum(np.hypot(p[..., 0], p[..., 1]) - r, np.maximum(30.2 + up - z, z - 80)) * .9
        d = su(d, cyl(p, "z", (0, 0), 2.08, 30.6 + up, 33.4 + up * .6, .3), .3)
        s = cyl(p, "x", (0, 35.2), 1.5, -4.6, -1.5, .3)
        return U(su(d, s, .6), cyl(p, "z", (0, 0), 4.4, 67.5, 76.5, .6))
    sdf("bar", f, (-5.3, -5.3, 30), (5.3, 5.3, 80), .28, 16000, "steel", .1)
    sdf("bar_tail", lambda p: f(p, 1.6), (-5.3, -5.3, 31), (5.3, 5.3, 80), .28, 16000, "steel", .1)
    def screw(p):
        d = cyl(p, "x", (0, 35.2), 2.7, -10.2, -4.5, .5)
        a = np.arctan2(p[..., 1], p[..., 2] - 35.2)
        return d + .12 * np.cos(18 * a) * (np.hypot(p[..., 1], p[..., 2] - 35.2) > 2)
    sdf("bar_screw", screw, (-10.4, -3, 32), (-4.3, 3, 38.5), .16, 9000, "brass", .08)
    def guide(p):
        q = p - np.array([1.6, -2.2, 33.])
        ring = np.hypot(np.hypot(q[..., 0], q[..., 1]) - .85, q[..., 2]) - .26
        return U(ring, cap(p, (1.0, -1.6, 33), (.6, -.9, 33.2), .3))
    sdf("bar_guide", guide, (.2, -3.5, 32.4), (3, -.5, 33.8), .07, 5000, "brass", .04)
    sdf("bar_lug", lambda p: su(cyl(p, "y", (0, 72), 3.0, 3, 9.4, .5), cyl(p, "z", (0, 0), 4.9, 68, 76, .6), .8), (-5, -5, 67), (5, 9.6, 77), .3, 7000, "steel", .1)


def drive():
    lathe("shaft_main", rod(5, 13.5, 232, .8), "steel", seg=72)
    # crank: frame = shaft axis at origin, pin up (+z)
    R, r2, psi = m.R1, m.TAKEUP["r2"], np.radians(m.TAKEUP["psi"])
    Bp = (r2 * np.sin(psi), r2 * np.cos(psi))
    def crank(p):
        x, z = p[..., 0], p[..., 2]
        d2 = np.minimum(np.hypot(x, z) - 9.5, np.maximum(np.hypot(x, z) - 20.5, z + 2 + .25 * np.abs(x)))
        d2 = su(d2, np.hypot(x, z - R * .5) - 0 - 7.6 + np.maximum(z - R * .5, 0) * .0, 3)
        d2 = su(d2, np.hypot(x, z - R) - 5.2, 4)
        d = slab(p, "y", 9.4, 14.5, d2, .9)
        d = ss(d, np.hypot(np.hypot(x, z) - 6.4, p[..., 1] - 9.2) - .7, .3)
        web = slab(p, "y", .9, 2.9, cap(np.stack([x, 0 * x, z], -1), (0, 0, R), (Bp[0], 0, Bp[1]), 2.7), .5)
        return U(d, cyl(p, "y", (0, R), 2.4, 1, 10, .3), web, cyl(p, "y", Bp, 1.7, -3.2, 2, .3))
    sdf("crank", crank, (-21, -3.3, -21), (21, 14.6, 21), .4, 18000, "steel", .15)
    def rodf(p):                        # frame: small end at origin, big end at +z ROD, y centre 6
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        L = m.ROD
        d2 = su(np.hypot(x, z) - 4.6, np.hypot(x, z - L) - 5.4, .1)
        shank = np.maximum(np.abs(x) - (2.5 + .02 * z), np.maximum(2 - z, z - L + 2))
        d = slab(p, "y", 4.1, 7.9, su(d2, shank, 3.0), .7)
        pocket = np.maximum(np.abs(x) - 1.1, np.maximum(8 - z, z - L + 9))
        d = ss(d, np.maximum(pocket, 5.1 - y - 0 * y) if False else np.maximum(pocket, y - 5.0), .5)
        d = ss(d, np.maximum(pocket, 7.0 - y), .5)
        return np.maximum(d, np.maximum(2.45 - np.hypot(x, z - L), -99))
    sdf("conrod", rodf, (-6, 4, -5), (6, 8, 51), .3, 16000, "steel", .12)
    T = m.TAKEUP
    def coup(p):                        # frame: B at origin, D on +x, eye at (ex, ., ez) (z = second axis)
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        u = np.clip((x - T["a"]) / (T["ex"] - T["a"]), 0, 1)
        yc = -1 - 4 * ramp(.35, .75, u)
        w = 2.9 - 1.5 * ramp(0, 1, u)
        zc = T["ez"] * ramp(0, 1, u) + 2.2 * np.sin(PI * u) * (x > T["a"])
        q = np.stack([x, 0 * x, z - zc], -1)
        d2 = np.maximum(np.abs(z - zc) - w, np.maximum(-x, x - T["ex"] + 1.9))
        d2 = su(d2, np.hypot(x, z) - 3.4, 2); d2 = su(d2, np.hypot(x - T["a"], z) - 3.6, 2); d2 = su(d2, np.hypot(x - T["ex"], z - T["ez"]) - 2.7, 1.5)
        d2 = np.maximum(d2, 1.15 - np.hypot(x - T["ex"], z - T["ez"]))
        h = np.abs(y - yc) - .85 + .45; d = d2 + .45
        return (np.hypot(np.maximum(d, 0), np.maximum(h, 0)) + np.minimum(np.maximum(d, h), 0) - .45) * .8
    sdf("lever", coup, (-4, -6.4, -6), (41, .4, 5), .22, 22000, "brass", .1)
    lathe("lever_pin", rod(1.6, -5.2, .6, .3), "steel", seg=32)
    g = T["c"]
    def rock(p):                        # frame: G at origin, D on +x at distance c
        x, z = p[..., 0], p[..., 2]
        d2 = np.maximum(np.abs(z) - (2.4 - .02 * x), np.maximum(-x, x - g))
        d2 = su(d2, np.hypot(x, z) - 4.2, 2.5); d2 = su(d2, np.hypot(x - g, z) - 3.2, 2.5)
        return slab(p, "y", -4.5, -2.7, d2, .5)
    sdf("rocker", rock, (-4.5, -4.6, -4.5), (g + 3.5, -2.5, 4.5), .28, 9000, "steel", .1)
    lathe("rocker_stud", rod(2.2, -5.6, 16, .4), "steel", c=(T["gx"], SH + T["gz"]), seg=40)
    def wheel(p):
        r = np.hypot(p[..., 0], p[..., 2]); a = np.arctan2(p[..., 0], p[..., 2])
        d = cyl(p, "y", (0, 0), 38, 218, 231, 3.2)
        d = ss(d, np.maximum(np.maximum(16 - r, r - 30), 223.5 - p[..., 1]), 2)
        for k in range(5):
            t = 2 * PI * k / 5
            d = ss(d, cyl(p, "y", (23 * np.sin(t), 23 * np.cos(t)), 5.2, 210, 240), 1.2)
        d = U(d, cyl(p, "y", (0, 0), 11, 214, 234, 2))
        return d + .35 * np.cos(60 * a) * np.exp(-((r - 38) / .8) ** 2) * .5
    sdf("handwheel", wheel, (-39, 213, -39), (39, 235, 39), .85, 20000, "enamel2", .3)
    # lower shaft, pulleys, belt, gears
    lathe("shaft_low", rod(4.2, 5, 203, .6), "steel", seg=48)
    lathe("shaft_hook", rod(4, 13, 46, .6), "steel", seg=48)
    gear("pulley", 30, 1.0, 186, 197, 5, tooth=.75, mat="brass", flange=True)
    gear("gear32", 32, 1.0, 30, 37, 4.2, mat="brass"); gear("gear16", 16, 1.0, 30, 37, 4, mat="steel"); gear("gear14", 14, 1.0, 30, 37, 2.5, mat="steel")
    lathe("idler_stud", rod(2.3, 27, 44, .4), "steel", c=(15, m.HZ), seg=32)
    e1 = m.STITCH / (2 * np.sin(np.radians(m.FEED_HALF))); e2 = m.DOG_UP / (1 - np.cos(np.radians(m.FEED_HALF)))
    # both eccentrics: throw along +z of the shaft frame at theta=0
    sdf("cam_feed", lambda p: U(cyl(p, "y", (0, e1), 7, 13, 18, .6), cyl(p, "y", (0, 0), 6, 11.5, 19, .5)), (-9, 11, -9), (9, 20, 9), .3, 7000, "brass", .1)
    sdf("cam_lift", lambda p: U(cyl(p, "y", (0, e2), 7, 21, 26, .6), cyl(p, "y", (0, 0), 6, 19.5, 27, .5)), (-9, 19, -9), (9, 28, 9), .3, 7000, "brass", .1)
    return e1, e2


def gear(name, n, mod, y0, y1, bore, mat, tooth=1.0, flange=False):
    rp, ra, rf = n * mod / 2, n * mod / 2 + mod * tooth * .95, n * mod / 2 - 1.2 * mod * tooth
    # rounded trapezoid tooth: half angle at pitch = quarter pitch minus backlash
    def f(p):
        x, z = p[..., 0], p[..., 2]
        r = np.hypot(x, z); a = np.arctan2(x, z); w = 2 * PI / n
        a = np.abs((a + w / 2) % w - w / 2)
        half = (w / 4) * .94 * rp / np.maximum(r, 1) * 1.0 - (r - rp) * np.tan(np.radians(20)) / np.maximum(r, 1)
        d2 = np.minimum(r - rf, np.maximum((a - half) * r * .9, r - ra))
        web = np.maximum(np.maximum(bore + 3.5 - r, r - rf + 2.6), np.maximum(y0 + 1.6 - p[..., 1], -99))
        d = slab(p, "y", y0, y1, d2, .18)
        if rf > 9:
            d = ss(d, np.maximum(np.maximum(bore + 4 - r, r - rf + 2.4), p[..., 1] - y0 - 1.8), .5)
        if flange:
            d = U(d, cyl(p, "y", (0, 0), ra + 1.6, y0 - 1.4, y0, .4), cyl(p, "y", (0, 0), ra + 1.6, y1, y1 + 1.4, .4))
        return U(d, cyl(p, "y", (0, 0), bore + 2.4, y0 - 2.2, y1 + 2.2, .5))
    R = ra + 2
    sdf(name, f, (-R, y0 - 2.4, -R), (R, y1 + 2.4, R), .22 if n < 20 else .3, 13000 if n > 20 else 8000, mat, .08)


def belt_path():
    """closed belt centre line in x-z: main pulley -> lower pulley, both r=15 (equal), as a function giving (P, tangent) for arc length."""
    A, B, r = np.array([0, SH]), np.array([38., m.HZ]), 15.9
    d = B - A; L = np.linalg.norm(d); u = d / L; n = np.array([-u[1], u[0]])
    return A, B, r, L, u, n


def belt():
    A, B, r, L, u, n = belt_path()
    def pt(s):
        P = 2 * L + 2 * PI * r; s = s % P
        if s < L: return A + n * r + u * s, u
        s -= L
        if s < PI * r:
            t = s / r; q = n * np.cos(t) + u * np.sin(t); return B + q * r, -n * np.sin(t) + u * np.cos(t)
        s -= PI * r
        if s < L: return B - n * r - u * s, -u
        s -= L; t = s / r; q = -n * np.cos(t) - u * np.sin(t); return A + q * r, n * np.sin(t) - u * np.cos(t)
    P = 2 * L + 2 * PI * r
    V, N = [], []
    S = np.linspace(0, P, 260)
    sec = [(-.6, 187), (.7, 187), (.7, 196), (-.6, 196)]
    for a, b in zip(S[:-1], S[1:]):
        (p, t), (q, w) = pt(a), pt(b)
        np_, nq = np.array([t[1], -t[0]]), np.array([w[1], -w[0]])
        for i in range(4):
            (h0, y0), (h1, y1) = sec[i], sec[(i + 1) % 4]
            k = lambda c, m_, h, y: np.array([c[0] - m_[0] * h, y, c[1] - m_[1] * h])
            Q = [k(p, np_, h0, y0), k(q, nq, h0, y0), k(q, nq, h1, y1), k(p, np_, h1, y1)]
            nn = np.cross(Q[1] - Q[0], Q[3] - Q[0]); nn /= np.linalg.norm(nn) + 1e-9
            c = np.mean(Q, 0); mid = np.array([(p[0] + q[0]) / 2, 191.5, (p[1] + q[1]) / 2])
            if (c - mid) @ nn < 0: Q = Q[::-1]; nn = -nn
            for tt in ((0, 1, 2), (0, 2, 3)):
                V.append([Q[j] for j in tt]); N.append([nn] * 3)
    put("belt", V, N, "rubber")
    # one rib, instanced along the belt by shots.py (frame: x along belt, z outwards)
    sdf("belt_rib", lambda p: box(p, (-.9, 187.2, .5), (.9, 195.8, 1.25), .3), (-1, 187, .4), (1, 196, 1.3), .2, 300, "rubber", .1)


def hook():
    """Rotary hook as a claw: hub, open three-spoke back, half-height rim, and one wall that sweeps forward into the free point (sizes of GEO["hook"])."""
    from scipy.interpolate import PchipInterpolator
    # blade panel (-42..0) standing free: behind it the loop leaves over the open side, so there is only the rim
    edge = PchipInterpolator([-200, -120, -70, -47, -43.5, -41, -16, 170], [11.2, 11.0, 10.7, 10.3, 5.0, .95, .92, .92])
    def f(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        r = np.hypot(x, z); a = np.degrees(np.arctan2(x, z))                 # clockwise from top, 0 = point
        a = (a + 200) % 360 - 200
        fe = np.where(a > -16, 11.2, edge(a))
        g = 1 + 3.5 * np.exp(-((a + 43.5) / 4) ** 2)     # keeps the field close to a true distance on the steep part
        rin = 12.32 + .8 * np.clip((a + 12) / 12, 0, 1) ** 1.3
        arc = r * PI / 180
        wall = np.maximum(np.maximum(r - 13.2, rin - r), np.maximum((fe - y) / g, np.maximum(y - 12.4, (a + 15.8) * arc)))
        yb = 1.28 - .62 * np.clip((a + 9) / 9, 0, 1)
        fin = np.maximum(np.maximum(r - 13.2, rin - r), np.maximum(np.maximum(.42 - y, y - yb), np.maximum(a * arc, (-a - 34) * arc)))
        d = su(wall, fin, .9) + .06
        rim = np.maximum(np.maximum(r - 13.2, 12.0 - r), np.maximum(11.2 - y, y - 14))
        sp = 1e9
        for t in (-30, 90, 210):
            u = np.radians(t); dx, dz = np.sin(u), np.cos(u)
            al, ac = x * dx + z * dz, np.abs(x * dz - z * dx)
            sp = np.minimum(sp, np.maximum(ac - 1.9 - .05 * al, np.maximum(-al, al - 12.8)))
        d2 = np.minimum(su(np.maximum(sp, -99), r - 5.6, 2.2), 99)
        back = slab(p, "y", 12.2, 14.4, d2, .5)
        return U(su(d, su(rim, back, .8), .5), cyl(p, "y", (0, 0), 5.2, 12, 20, .8)) + .05
    sdf("hook", f, (-13.4, 0, -13.4), (13.4, 20.2, 13.4), .13, 60000, "hooksteel", .06)


def case():
    zc = m.HZ
    def shell(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        d = cyl(p, "y", (0, 0), 11.7, .95, 9.35, .85)
        ins = cyl(p, "y", (0, 0), 10.95, 1.75, 12, .3)
        d = np.maximum(d, -ins)
        d = ss(d, box(p, (-3, -1, 3.5), (3, 2.9, 14), .5), .3)                 # needle relief
        d = np.maximum(d, -box(p, (-4.6, -1, 8.5), (-1.4, 2.7, 12.6), .3))       # notch for the finger
        return ss(d, cyl(p, "y", (0, 0), 2.6, -1, 3), .3)
    sdf("case", shell, (-11.9, .8, -11.9), (11.9, 9.5, 11.9), .2, 30000, "glass", .08)
    def notch(p):                       # bright steel edging of the notch the stop finger stands in
        d = U(box(p, (-4.95, .85, 8.1), (-1.55, 2.68, 8.5), .14), box(p, (-4.98, .85, 8.1), (-4.6, 2.68, 11.0), .14))
        return np.maximum(d, np.hypot(p[..., 0], p[..., 2]) - 11.72)
    sdf("case_notch", notch, (-5, .8, 8), (-1.5, 2.8, 11.1), .06, 5000, "steel", .03)
    def ring(p):                                                         # bright steel lip round the front so the still case reads
        r = np.hypot(p[..., 0], p[..., 2])
        return np.hypot(r - 11.35, p[..., 1] - 1.25) - .28
    lathe("case_lip", [(11.45 + .16 * np.cos(t), 9.2 + .16 * np.sin(t)) for t in np.linspace(0, 2 * PI, 13)], "steel", seg=120)
    e = lambda y0, y1: [(3.2, y0), (10.2, y0), (10.4, y0 + .12), (10.4, y1 - .12), (10.2, y1), (3.2, y1), (3.2, y0)]
    lathe("bobbin_front", e(2.5, 3.0), "glass", seg=96); lathe("bobbin_back", e(8.2, 8.7), "glass", seg=96)
    lathe("bobbin_core", [(2.4, 2.45), (3.3, 2.45), (3.9, 3.0), (3.9, 8.2), (3.3, 8.75), (2.4, 8.75), (2.4, 2.45)], "steel", seg=64)
    # wound thread
    pr = [(4, 3.1)]
    k = 11
    for i in range(k):
        yc = 3.1 + (i + .5) * 5.0 / k
        pr += [(7.62 + .24 * np.cos(t), yc + 5.0 / k / 2 * np.sin(t)) for t in np.linspace(-1.5, 1.5, 6)]
    pr += [(4, 8.1)]
    lathe("bobbin_wind", pr, "blue", seg=110)
    X = m.GEO["bobbin_exit"]
    def eyelet(p):
        q = p - np.array([X[0], .55, X[2] - zc])
        return np.hypot(np.hypot(q[..., 0], q[..., 2]) - .62, q[..., 1]) - .2
    sdf("case_eyelet", eyelet, (X[0] - 2.6, .2, X[2] - zc - 1.4), (X[0] + 1, 1, X[2] - zc + 1), .06, 5000, "brass", .03)
    fx, fz = m.GEO["finger"]["at"]
    a = np.radians(m.GEO["finger"]["slant_deg"])
    def finger(p):                      # stop finger: thin tongue in the notch, thicker body in front; it belongs to the machine half that is cut away
        dx, dz = p[..., 0] - fx, p[..., 2] - fz
        u, v = dx * np.cos(a) - dz * np.sin(a), dx * np.sin(a) + dz * np.cos(a)
        q = np.stack([u, p[..., 1], v], -1)
        tip = box(q, (-.6, -3.6, -.9), (.6, 1.6, .9), .25)
        body = box(q, (-1.0, -9.5, -1.15), (1.0, -2.7, 1.15), .3)
        return ss(su(tip, body, .5), cyl(q, "z", (0, -6.6), .75, -3, 3), .15)
    sdf("finger", finger, (-5, -9.6, -13), (-1, 1.7, -9.4), .07, 12000, "steel", .03)
    def mount(p):                       # the bracket up to the (removed) front of the bed, shown as glass
        return su(box(p, (fx - 2.2, -10.2, fz - 2.2), (fx + 2.2, -8.6, -1.7), .5), box(p, (fx - 4.5, -14, -3.6), (fx + 4.5, -8.6, -1.7), .5), 1.0)
    sdf("finger_mount", mount, (-8, -14.2, -14), (2, -8.4, -1.5), .16, 5000, "ghost", .06)


def plates():
    G = m.GEO["plate"]
    def f(p):
        d = box(p, (-26, -24, m.PLATE_B), (26, 24, 0), .22)
        hole = np.hypot(p[..., 0], p[..., 1]) - G["hole_r"]
        d = ss(d, hole, .15)
        for (a, b) in G["slots_y"]:
            c = (a + b) / 2; w = (b - a) / 2
            d = ss(d, np.hypot(np.maximum(np.abs(p[..., 0]) - 10 + w, 0), p[..., 1] - c) - w, .15)
        return d
    lo, hi = (-26, .2, -1.7), (26, 24, .1)
    sdf("plate_back", lambda p: np.maximum(f(p), CUT - p[..., 1]), (-26, CUT, -1.6), (26, 24, 0), .15, 26000, "steel", .05)
    sdf("plate_front", lambda p: np.maximum(f(p), p[..., 1] - CUT), (-26, -24, -1.6), (26, CUT, 0), .15, 26000, "steel", .05)


def teeth_poly():
    P = []
    x = -7.5
    while x < 7.4:
        P += [(x + .1, -.8), (x + .55, -.05), (x + .75, -.02), (x + 1.4, -.8)]
        x += 1.5
    return [(-7.5, -2.3)] + P[:0] + [(-7.5, -.8)] + P + [(7.5, -.8), (7.5, -2.3)]


def dogs():
    V = teeth_poly()
    for nme, (a, b) in zip(("dog_front", "dog_back"), m.GEO["feed_dog"]["rows_y"]):
        def f(p, a=a, b=b):
            return slab(p, "y", a, b, poly2(p[..., 0], p[..., 2], V), .06)
        sdf(nme, f, (-7.6, a, -2.4), (7.6, b, 0), .07, 9000, "dogsteel", .025)
    def link(p):                        # carries both rows and runs back to the two eccentrics on the lower shaft
        d = box(p, (5.3, -4.6, -4.3), (8.0, 27, -2.2), .5)
        d = su(d, box(p, (4.5, 11, -6.2), (48, 27, -2.6), .9), 1.0)
        return d
    sdf("dog_link", link, (4, -4.7, -6.3), (48, 27, -2.1), .3, 9000, "steel", .1)
    lx, lz = 38, m.HZ
    def yoke(p):                        # vertical cheeks either side of the feed eccentric (exact x motion), flat pad on the lift eccentric (exact z motion)
        d = U(box(p, (lx - 10.4, 13, lz - 9), (lx - 7.02, 18, -3), .7), box(p, (lx + 7.02, 13, lz - 9), (lx + 10.4, 18, -3), .7))
        pad = box(p, (lx - 7, 20.6, lz + 7.02 - 0), (lx + 7, 26.4, -3), .8)
        return U(d, pad)
    sdf("dog_yoke", yoke, (lx - 10.5, 12.8, lz - 9.2), (lx + 10.5, 26.6, -2.8), .3, 9000, "steel", .1)


def foot():
    def f(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        b = m.C1 + .2
        lift = 5.5 * ramp(9, 17, x) + 3.0 * ramp(-3.2, -8, x)
        d = np.maximum(box(np.stack([x, y, z - lift], -1), (-7, 1.7, b), (15, 6.6, b + 1.7), .4) * .8, -99)
        d = su(d, box(p, (5, 1.8, b + .8), (11, 7.5, b + 9), .9), 1.2)
        return U(d, cyl(p, "z", (12.5, 5.2), 2.9, b + 6, 93, .5), cyl(p, "z", (12.5, 5.2), 4.6, b + 5, b + 15, .8))
    sdf("foot", f, (-8, .5, 2.5), (18, 11, 94), .35, 12000, "steel", .12)


def casing():
    def outer(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        arm = box(p, (-31, -20, 86), (31, 212, 153), 17)
        head = box(p, (-31, -20, 50), (31, 44, 153), 12)
        w = 26 * ramp(60, 5, z)
        pil = box(np.stack([np.where(x > 0, np.maximum(x - w, np.minimum(x, 0)), x), y, z], -1), (-31, 146, -20), (31, 212, 150), 14)
        return su(su(arm, head, 14), pil, 26)
    def shell(p):
        d = outer(p)
        d = np.maximum(d, -(d + 4.2))
        d = np.maximum(d, 5.5 - p[..., 1])                                     # nose plate off
        d = np.maximum(d, 1.2 - p[..., 2])
        # webs that carry the shaft bearings
        for y0, y1 in ((17, 22), (140, 145)):
            web = np.maximum(outer(p) + 1, slab(p, "y", y0, y1, np.maximum(-99 + 0 * p[..., 0], np.maximum(p[..., 2] - 160, 92 - p[..., 2])), .8))
            d = np.minimum(d, web)
        d = np.maximum(d, 5.7 - np.hypot(p[..., 0], p[..., 2] - SH))
        return d
    def cut(p):                                                             # near side sliced away
        d = shell(p)
        c = -15 - p[..., 0]
        return -su(-d, -c, .8)
    sdf("casing", cut, (-16, 5, 0), (60, 213, 154), 1.05, 52000, "enamel", .4)
    sdf("casing_full", shell, (-32, 5, 0), (60, 213, 154), 1.3, 60000, "ghost", .4)
    bear = lambda y0, y1: [(5.1, y0), (8.2, y0), (8.8, y0 + .6), (8.8, y1 - .6), (8.2, y1), (5.1, y1), (5.1, y0)]
    lathe("bearing_a", bear(15.5, 23.5), "brass", c=(0, SH), seg=64); lathe("bearing_b", bear(138.5, 146.5), "brass", c=(0, SH), seg=64)
    # needle-bar bushing on a bracket from the head's far wall
    def bush(p):
        d = su(cyl(p, "z", (0, 0), 6.2, 46, 53, .8), box(p, (0, 1.5, 47), (28, 9.5, 52), 1.2), 2)
        d = np.maximum(d, 3.65 - np.hypot(p[..., 0], p[..., 1]))
        return np.maximum(d, -box(p, (1, -9, 40), (8.5, -1.5, 60), .5)) if True else d
    sdf("bushing", bush, (-6.5, -6.5, 45), (29, 10, 54), .4, 9000, "brass", .15)
    gx, gy, gz = m.G_FACE
    def gface(p):
        q = p - m.G_FACE
        return U(np.hypot(np.hypot(q[..., 0], q[..., 1]) - 1.9, q[..., 2]) - .45, cap(p, (gx + 2.2, gy, gz), (15, -4, gz - 2), .7), cap(p, (15, -4, gz - 2), (28, 8, gz - 4), .7))
    sdf("guide_face", gface, (gx - 2.6, -7.6, gz - 6), (29, 9, gz + 2.2), .2, 5000, "steel", .08)
    gt = m.G_TOP + np.array([0, -5., 0])          # drawn further forward than the model so that the take-up lever clears this thread
    sdf("guide_top", lambda p: U(np.hypot(np.hypot(p[..., 0] - gt[0], p[..., 1] - gt[1]) - 1.9, p[..., 2] - gt[2]) - .45, cap(p, (gt[0] - .8, gt[1] + 1.9, gt[2] - .2), (25, 9, 147), .8)),
        (22, -12.6, 145), (32.6, 10, 152.2), .2, 4000, "steel", .08)
    dx, dy, dz = m.DISC
    disc = lambda s: [(0, dy + s * .55), (6.5, dy + s * .55), (8.9, dy + s * 1.5), (9.1, dy + s * 1.9), (8.6, dy + s * 2.1), (6.4, dy + s * 1.3), (0, dy + s * 1.3)][::int(s)]
    lathe("disc_a", disc(1), "steel", c=(dx, dz), seg=72); lathe("disc_b", disc(-1), "steel", c=(dx, dz), seg=72)
    lathe("disc_stud", rod(2, dy - 12, 12, .4), "steel", c=(dx, dz), seg=32)
    def knob(p):
        r = np.hypot(p[..., 0] - dx, p[..., 2] - dz); a = np.arctan2(p[..., 0] - dx, p[..., 2] - dz)
        return cyl(p, "y", (dx, dz), 6, dy - 12.5, dy - 6.5, 1) + .25 * np.cos(20 * a) * (r > 4)
    sdf("disc_knob", knob, (dx - 7, dy - 13, dz - 7), (dx + 7, dy - 6, dz + 7), .3, 9000, "brass", .1)
    # spool of needle thread
    c = m.SPOOL[:2] + 16 * np.array([-1, 1]) / np.sqrt(2)
    lathe("spool_core", [(0, 152.4), (15.6, 152.4), (16.4, 153.2), (16.4, 154.2), (15.6, 155), (9, 156), (9, 182), (12.4, 183), (13, 183.8), (13, 185), (12.4, 185.8), (3, 185.8)], "ivory", ax="z", c=c, seg=72)
    lathe("spool_pin", rod(2, 146, 191, .9), "steel", ax="z", c=c, seg=32)
    pr = [(9, 155.8)]
    k = 23
    for i in range(k):
        h = i / (k - 1); rr = 15.6 - 3.4 * ramp(.86, 1.02, h) - 1.0 * ramp(.1, -.02, h)
        z = 156.2 + (i + .5) * 25.6 / k
        pr += [(rr - .35 + .42 * np.cos(t), z + 25.6 / k / 2 * np.sin(t)) for t in np.linspace(-1.5, 1.5, 5)]
    pr += [(9, 182)]
    lathe("spool_wind", pr, "red", ax="z", c=c, seg=64)


def bed():
    def outer(p):
        return box(p, (-58, -60, -47), (66, 216, -1.75), 9)
    def f(p):
        d = outer(p)
        top = np.maximum(d, -(d + 4))
        d = np.maximum(top, CUT - p[..., 1])
        d = np.maximum(d, -box(p, (-22, -1, -10), (22, 22.5, 3), .4))              # throat plate pocket
        d = np.maximum(d, -box(p, (4, 150, -10), (60, 208, 5), 3))                 # belt comes through
        d = np.minimum(d, np.maximum(outer(p) + 1, slab(p, "y", 47, 51, np.maximum(p[..., 0] - 70, -99), .5)))
        d = np.maximum(d, 4.6 - np.hypot(p[..., 0], p[..., 2] - m.HZ)); d = np.maximum(d, 4.8 - np.hypot(p[..., 0] - 38, p[..., 2] - m.HZ))
        return d
    sdf("bed", f, (-58, 0, -47), (66, 216, -1.7), 1.1, 34000, "enamel", .4)
    sdf("bed_front", lambda p: np.maximum(np.maximum(outer(p), -(outer(p) + 4)), p[..., 1] - CUT), (-58, -60, -47), (66, CUT, -1.7), 1.3, 9000, "ghost", .4)


def build(out):
    os.makedirs(out, exist_ok=True)
    needles(); bar(); drive(); belt(); hook(); case(); plates(); dogs(); foot(); casing(); bed()
    idx, off = {}, 0
    with open(os.path.join(out, "parts.bin"), "wb") as f:
        for k, (V, N, mt) in PARTS.items():
            idx[k] = dict(off=off, n=len(V), mat=mt)
            f.write(V.tobytes()); f.write(np.clip(N * 32767, -32767, 32767).astype(np.int16).tobytes())
            b = V.nbytes + N.size * 2; pad = -b % 4; f.write(b"\0" * pad); off += b + pad
    json.dump(idx, open(os.path.join(out, "parts.json"), "w"))
    print("total", sum(len(v[0]) for v in PARTS.values()) // 3, "tris", off // 1000000, "MB")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get("SEWING_BUILD", "build"), "parts"))
