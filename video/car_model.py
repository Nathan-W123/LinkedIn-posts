"""A generic open-wheel car built from lofts, tubes and boxes. No team, livery or logo.

Car frame: x forward, y left, z up, metres, origin on the ground under the path reference point
(center of mass: front axle +1.8, rear axle -1.6). Returns separate parts so wheels can spin and steer.
"""
import numpy as np

WHITE, ORANGE, CARBON, TIRE, RIM, REDLIGHT, VISOR, DARK = 10, 11, 12, 13, 14, 15, 16, 17


class Mesh:
    def __init__(self):
        self.v, self.n, self.f, self.m = [], [], [], []
        self.c = 0

    def add(self, v, f, mat, n=None):
        v = np.asarray(v, float); f = np.asarray(f, int)
        if n is None:                                       # smooth normals inside the part
            fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); n = np.zeros_like(v)
            for k in range(3):
                np.add.at(n, f[:, k], fn)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        self.v.append(v); self.n.append(n); self.f.append(f + self.c)
        self.m.append(np.full(len(f), mat) if np.isscalar(mat) else np.asarray(mat)); self.c += len(v)

    def flat(self, v, f, mat):
        v = np.asarray(v, float); f = np.asarray(f, int)
        self.add(v[f].reshape(-1, 3), np.arange(3 * len(f)).reshape(-1, 3), mat)

    def arrays(self):
        return np.vstack(self.v), np.vstack(self.n), np.vstack(self.f), np.concatenate(self.m)


def grid_faces(a, b, close=True):
    f = []
    for i in range(a - 1):
        for j in range(b if close else b - 1):
            p, q = i * b + j, i * b + (j + 1) % b
            f += [[p, q, p + b], [q, q + b, p + b]]
    return f


def superellipse(k, p):
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    return np.sign(np.cos(t)) * abs(np.cos(t))**(2 / p), np.sign(np.sin(t)) * abs(np.sin(t))**(2 / p)


def loft(m, sections, mat, k=40, refine=8):
    """sections: x, y center, z bottom, z top, half width, squareness."""
    from scipy.interpolate import PchipInterpolator
    S = np.array(sections, float); u = np.arange(len(S)); uu = np.linspace(0, len(S) - 1, (len(S) - 1) * refine + 1)
    S = PchipInterpolator(u, S)(uu)
    v = []
    for x, yc, zb, zt, hw, p in S:
        c, s = superellipse(k, p)
        v += list(np.c_[np.full(k, x), yc + hw * c, .5 * (zb + zt) + .5 * (zt - zb) * s])
    f = grid_faces(len(S), k)
    n = len(v); v += [[S[0, 0], S[0, 1], .5 * (S[0, 2] + S[0, 3])], [S[-1, 0], S[-1, 1], .5 * (S[-1, 2] + S[-1, 3])]]
    for j in range(k):
        f += [[n, (j + 1) % k, j], [n + 1, n - k + j, n - k + (j + 1) % k]]
    f = np.array(f); v = np.array(v)
    if callable(mat):
        mat = mat(v[f].mean(1))
    m.add(v, f, mat)


def tube(m, pts, r, mat, k=10, flat=1.0):
    pts = np.array(pts, float); v = []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; t /= np.linalg.norm(t)
        a = np.cross(t, [0, 0, 1.0]); a = a / np.linalg.norm(a) if np.linalg.norm(a) > 1e-3 else np.array([0, 1.0, 0])
        b = np.cross(a, t); th = np.linspace(0, 2 * np.pi, k, endpoint=False)
        v += list(p + r * (np.cos(th)[:, None] * a + flat * np.sin(th)[:, None] * b))
    m.add(v, grid_faces(len(pts), k), mat)


def box(m, x0, x1, y0, y1, z0, z1, mat):
    v = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
    m.flat(v, [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [1, 5, 7], [1, 7, 3], [0, 2, 6], [0, 6, 4]], mat)


def wing(m, x, z, chord, half, angle, mat, camber=.12, thick=.08, sweep=0., droop=0., ny=25):
    """Inverted aerofoil spanning y in [-half, half]; angle in degrees, trailing edge up."""
    t = np.linspace(0, 2 * np.pi, 28, endpoint=False); c = .5 * (1 - np.cos(t / 1)); up = np.sign(np.sin(t))
    prof = np.c_[-c * chord, (up * thick * 1.6 * (np.sqrt(np.maximum(c, 0)) * (1 - c)) - camber * 4 * c * (1 - c)) * chord]
    a = np.radians(-angle); rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); prof = prof @ rot.T
    v = []
    for y in np.linspace(-half, half, ny):
        q = abs(y) / half
        v += [[x + p[0] - sweep * q**1.5, y, z + p[1] + droop * q**2] for p in prof]
    m.add(v, grid_faces(ny, 28), mat)


def plate(m, outline_xz, y, mat, t=.012):
    p = np.array(outline_xz, float); n = len(p); import mapbox_earcut as e
    tri = np.array(e.triangulate_float64(p, np.array([n], np.uint32))).reshape(-1, 3)
    a = np.c_[p[:, 0], np.full(n, y - t), p[:, 1]]; b = a + [0, 2 * t, 0]
    v = np.vstack([a, b]); f = [*tri, *(tri[:, ::-1] + n)]
    for i in range(n):
        j = (i + 1) % n; f += [[i, j, j + n], [i, j + n, i + n]]
    m.flat(v, f, mat)


def wheel(width, radius=.36):
    m = Mesh(); h = width / 2; k = 64
    prof = [(.235, h * .86), (.30, h * .98), (.335, h * .96), (.355, h * .82), (radius, h * .55), (radius, -h * .55),
            (.355, -h * .82), (.335, -h * .96), (.30, -h * .98), (.235, -h * .86)]
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    v = [[r * np.cos(a), y, r * np.sin(a)] for r, y in prof for a in t]
    m.add(v, grid_faces(len(prof), k), TIRE)
    for sg in (1, -1):                                      # colored sidewall ring, dished rim with spokes
        ring = [[r * np.cos(a), sg * (h * .985), r * np.sin(a)] for r in (.285, .30) for a in t]
        m.add(ring, grid_faces(2, k), ORANGE)
        disc = [[.235 * np.cos(a), sg * h * .80, .235 * np.sin(a)] for a in t] + [[0, sg * h * .62, 0]]
        m.add(disc, [[i, (i + 1) % k, k] for i in range(k)], DARK)
        for i in range(10):
            a = 2 * np.pi * i / 10; d = np.array([np.cos(a), 0, np.sin(a)])
            tube(m, [d * .04 + [0, sg * h * .72, 0], d * .225 + [0, sg * h * .86, 0]], .016, RIM, 6)
        rim = [[(.225 + .018 * np.cos(b)) * np.cos(a), sg * h * .86 + .018 * np.sin(b), (.225 + .018 * np.cos(b)) * np.sin(a)]
               for a in np.linspace(0, 2 * np.pi, k + 1) for b in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
        m.add(rim, grid_faces(k + 1, 8), RIM)
        tube(m, [[0, sg * h * .5, 0], [0, sg * h * .84, 0]], .045, ORANGE, 12)
    return m


def body():
    m = Mesh()
    stripe = WHITE                                          # the center stripe is painted in the shader
    # nose, survival cell and engine cover
    loft(m, [(2.98, 0, .17, .24, .07, 2.4), (2.75, 0, .17, .31, .12, 2.6), (2.2, 0, .19, .45, .17, 2.8), (1.6, 0, .17, .57, .235, 3),
             (1.0, 0, .12, .64, .30, 3), (.55, 0, .10, .66, .36, 3), (.15, 0, .10, .64, .38, 3), (-.2, 0, .10, .66, .38, 3)], stripe)
    loft(m, [(-.12, 0, .12, .98, .13, 2.3), (-.35, 0, .10, .97, .24, 2.1), (-.8, 0, .10, .90, .27, 2.0), (-1.3, 0, .11, .74, .22, 2.0),
             (-1.8, 0, .14, .54, .14, 2.0), (-2.2, 0, .20, .42, .07, 2.0)], stripe)
    loft(m, [(-.10, 0, .76, .95, .10, 2.4), (-.075, 0, .775, .935, .085, 2.4)], DARK)                   # air intake
    plate(m, [(-.7, .84), (-1.95, .46), (-2.12, .52), (-2.05, .80), (-1.2, .90), (-.75, .93)], 0, WHITE)  # shark fin
    for s in (1, -1):                                       # sidepods with undercut, inlets, floor, mirrors
        loft(m, [(.62, s * .56, .30, .58, .19, 3.2), (.45, s * .56, .25, .60, .23, 3.2), (.0, s * .54, .18, .59, .26, 3), (-.6, s * .47, .13, .50, .25, 2.6),
                 (-1.2, s * .34, .12, .36, .18, 2.4), (-1.75, s * .22, .13, .26, .09, 2.2)],
             lambda c: np.where(c[:, 2] < .24, CARBON, WHITE))
        loft(m, [(.635, s * .56, .33, .55, .16, 3.2), (.60, s * .56, .33, .55, .16, 3.2)], DARK)
        plate_floor(m, s)
        box(m, .72, .80, s * .66 - .09, s * .66 + .09, .70, .775, CARBON)
        box(m, .712, .722, s * .66 - .08, s * .66 + .08, .708, .768, RIM)
        tube(m, [[.76, s * .33, .60], [.76, s * .60, .72]], .010, CARBON, 6)
        # suspension arms
        for x0, z0, x1, z1 in ((2.05, .42, 1.82, .50), (1.45, .44, 1.78, .50), (2.05, .24, 1.82, .22), (1.45, .22, 1.78, .22), (1.55, .52, 1.80, .24)):
            tube(m, [[x0, s * .17, z0], [x1, s * .70, z1]], .017, CARBON, 6, .5)
        for x0, z0, x1, z1 in ((-1.2, .42, -1.58, .50), (-1.95, .40, -1.62, .50), (-1.2, .24, -1.58, .22), (-1.95, .26, -1.62, .22)):
            tube(m, [[x0, s * .14, z0], [x1, s * .62, z1]], .017, CARBON, 6, .5)
        # rear wing endplates and pylons, front wing endplates
        plate(m, [(-1.92, .40), (-2.02, .92), (-2.42, .94), (-2.46, .70), (-2.36, .40)], s * .50, WHITE)
        plate(m, [(-2.02, .84), (-2.02, .92), (-2.42, .94), (-2.44, .84)], s * .515, ORANGE)
        plate(m, [(2.95, .07), (2.93, .19), (2.42, .32), (2.36, .07)], s * .93, WHITE)
    # cockpit, driver and halo
    loft(m, [(.62, 0, .55, .655, .19, 2.6), (.4, 0, .55, .672, .23, 2.8), (.0, 0, .55, .67, .23, 2.8), (-.12, 0, .55, .66, .18, 2.6)], DARK)
    th, ph = np.meshgrid(np.linspace(0, np.pi, 20), np.linspace(0, 2 * np.pi, 32), indexing="ij")
    hv = np.c_[(.155 * np.sin(th) * np.cos(ph)).ravel() + .12, (.125 * np.sin(th) * np.sin(ph)).ravel(), (.145 * np.cos(th)).ravel() + .755]
    hf = np.array(grid_faces(20, 32)); c = hv[hf].mean(1)
    m.add(hv, hf, np.where((c[:, 0] > .18) & (abs(c[:, 2] - .765) < .04), VISOR, ORANGE))
    a = np.linspace(-np.pi * .62, np.pi * .62, 32)
    tube(m, [[.10 + .62 * np.cos(t) if abs(t) < np.pi / 2 else .10 + .5 * np.cos(t), .30 * np.sin(t) if abs(t) < np.pi / 2 else .30 * np.sign(t), .84 + .045 * np.cos(t)] for t in a],
         .030, CARBON, 12)
    tube(m, [[.71, 0, .87], [.80, 0, .78], [.93, 0, .62]], .026, CARBON, 10)
    for s in (1, -1):
        tube(m, [[-.10, s * .30, .82], [-.28, s * .29, .70], [-.34, s * .27, .6]], .030, CARBON, 10)
    # wings
    wing(m, 2.98, .115, .30, .93, 4, CARBON, sweep=.10); wing(m, 2.74, .165, .24, .93, 16, WHITE, sweep=.08, droop=.02)
    wing(m, 2.56, .235, .19, .93, 26, ORANGE, sweep=.05, droop=.02)
    wing(m, -2.02, .80, .30, .50, 14, CARBON); wing(m, -2.27, .875, .17, .50, 34, ORANGE)
    wing(m, -2.05, .43, .24, .50, 12, CARBON)
    for s in (1, -1):
        tube(m, [[-1.95, s * .08, .40], [-2.12, s * .09, .82]], .022, CARBON, 8, .5)
    # diffuser and rain light
    v = [[-1.55, -.50, .05], [-1.55, .50, .05], [-2.25, -.50, .27], [-2.25, .50, .27], [-1.55, -.50, .09], [-1.55, .50, .09], [-2.25, -.50, .30], [-2.25, .50, .30]]
    m.flat(v, [[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [2, 6, 3], [3, 6, 7]], CARBON)
    for y in (-.5, -.25, .25, .5):
        plate(m, [(-1.55, .05), (-1.55, .09), (-2.25, .29), (-2.28, .08)], y, CARBON, .006)
    box(m, -2.27, -2.20, -.05, .05, .27, .42, REDLIGHT)
    return m


def plate_floor(m, s):
    import mapbox_earcut as e
    p = np.array([(1.05, .25), (.95, .62), (.6, .80), (-1.05, .80), (-1.30, .58), (-1.6, .50), (-1.6, 0), (1.05, 0)], float); p[:, 1] *= s
    tri = np.array(e.triangulate_float64(p, np.array([len(p)], np.uint32))).reshape(-1, 3); n = len(p)
    v = np.vstack([np.c_[p, np.full(n, .05)], np.c_[p, np.full(n, .085)]]); f = [*tri, *(tri + n)]
    for i in range(n):
        j = (i + 1) % n; f += [[i, j, j + n], [i, j + n, i + n]]
    m.flat(v, f, CARBON)


WHEELS = [(1.8, .80, .28, True), (1.8, -.80, .28, True), (-1.6, .755, .375, False), (-1.6, -.755, .375, False)]  # x, y, width, steers


def parts():
    out = [(body().arrays(), None)]
    for x, y, w, st in WHEELS:
        out.append((wheel(w).arrays(), (x, y, .36, st)))
    return out
