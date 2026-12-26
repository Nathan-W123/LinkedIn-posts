"""Rotary-hook lockstitch (301) machine: geometry, linkages and both thread paths.

mm, z up, throat plate top z=0, needle axis x=y=0, +x = feed, +y = into the arm.
theta = main shaft angle in degrees, 0 = needle at top, monotonic over stitches.
state(theta, scenario, **opt)   -> dict of mechanism positions
threads(theta, scenario, **opt) -> dict of (N,3) polylines, N constant per name
opt: pre  = finished stitches before stitch 0 (default per scenario, see SCEN)
     nmax = highest number of stitches that will be sewn in the shot (sets N; default 24)
     feed_shift = degrees the feed is late (default 0; bad_timing 200)
"""
import numpy as np

PI = np.pi
STROKE, ROD = 30.7, 45.0
R1 = STROKE / 2
TIP_BDC = -17.0
PIN_ABOVE_TIP = 72.0
SHAFT_Z = TIP_BDC + PIN_ABOVE_TIP + R1 + ROD
EYE_H = 4.4                       # eye centre above tip
CATCH = 205.0                     # main shaft angle at which the hook point is at the needle
HZ, RP = -22.0, 13.2              # hook axis height, hook point radius
RT = 12.0                         # radius the thread rides at (between case holder and hook)
YB = 9.85                         # y of the leg behind the case holder
CROTCH = 14.0                     # the thread sits this many degrees behind the point
C0, C1 = 0.5, 2.5                 # cloth bottom / top (drawn 2 mm thick; 0.5 gap leaves room for two crossing threads)
CM = 0.5 * (C0 + C1)
ZT, ZU, ZH = C1 + .15, .13, .39   # thread centre line on top of the cloth / on the plate / just under the cloth
PLATE_B = -1.6
STITCH, FEED_HALF, DOG_UP = 2.5, 75.0, 0.8
T_REL0, T_REL1 = 300.0, 314.0     # loop slides off the hook point
T_IN, T_HAND = 80.0, 95.0         # stitch cycle starts; finished stitch handed to the seam

# take-up four-bar: crank pin on the same shaft (radius r2, phase psi), coupler carrying the eye, rocker
TAKEUP = dict(r2=11.6, psi=-6.4, sgn=1.0, a=14.1, c=37.2, gx=-23.6, gz=26.4, ex=36.8, ez=-2.17, branch=-1.0)

SPOOL = np.array([34., 2., 172.])
G_TOP = np.array([30., -5., 150.])
DISC = np.array([26., -7., 78.])
G_FACE = np.array([4., -5., 66.])

SCEN = {  # hook, bobbin, takeup, feed, pre
    "tail_eye":   dict(hook=0, takeup=0, feed=0, pre=0),
    "no_hook":    dict(hook=0, takeup=0, feed=0, pre=0),
    "one_stitch": dict(hook=1, takeup=0, feed=0, pre=0),
    "no_takeup":  dict(hook=1, takeup=0, feed=0, pre=0),
    "no_feed":    dict(hook=1, takeup=1, feed=0, pre=0),
    "bad_timing": dict(hook=0, takeup=1, feed=1, pre=12, feed_shift=200.0),
    "full":       dict(hook=1, takeup=1, feed=1, pre=12),
}


def sm(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def rad(d):
    return d * PI / 180


# ---------------------------------------------------------------- linkages
def needle_tip(theta):
    a = rad(theta)
    pin = SHAFT_Z + R1 * np.cos(a) - np.sqrt(ROD ** 2 - (R1 * np.sin(a)) ** 2)
    return pin - PIN_ABOVE_TIP


def takeup(theta, p=None):
    """Closed-form four-bar. Returns crank pin B, rocker joint D, ground pivot G, eye E (x,z), vectorised."""
    p = p or TAKEUP
    th = rad(np.asarray(theta, float) * p["sgn"] + p["psi"])
    B = np.stack([p["r2"] * np.sin(th), SHAFT_Z + p["r2"] * np.cos(th)], -1)
    G = np.array([p["gx"], SHAFT_Z + p["gz"]])
    v = G - B
    d = np.linalg.norm(v, axis=-1)
    u = v / d[..., None]
    q = (d ** 2 + p["a"] ** 2 - p["c"] ** 2) / (2 * d)
    h2 = p["a"] ** 2 - q ** 2
    h = np.sqrt(np.maximum(h2, 0)) * p["branch"]
    n = np.stack([-u[..., 1], u[..., 0]], -1)
    D = B + q[..., None] * u + h[..., None] * n
    e1 = (D - B) / p["a"]
    e2 = np.stack([-e1[..., 1], e1[..., 0]], -1)
    E = B + p["ex"] * e1 + p["ez"] * e2
    return B, D, G, E, h2


def feed_dog(theta, shift=0.0):
    a = rad(theta - shift)
    H = DOG_UP / (1 - np.cos(rad(FEED_HALF)))
    X = STITCH / (2 * np.sin(rad(FEED_HALF)))
    return X * np.sin(a), H * (np.cos(a) - np.cos(rad(FEED_HALF)))


def cloth_x(theta, shift=0.0):
    """Cloth travel: follows the feed dog exactly while its teeth are above the plate."""
    th = theta - shift
    n = np.floor((th + 180) / 360)
    d = min(max(th - 360 * n, -FEED_HALF), FEED_HALF)
    X = STITCH / (2 * np.sin(rad(FEED_HALF)))
    return STITCH * n + X * np.sin(rad(d))


def hook_phi(theta):
    """Clockwise from the top as the viewer sees it; 0 = point at the needle. Unwrapped."""
    return 2 * (theta - CATCH)


def cyl(ang, r, y):
    a = rad(ang)
    return (r * np.sin(a), y, HZ + r * np.cos(a))


# ---------------------------------------------------------------- polyline helpers
def arc(P):
    return np.concatenate([[0], np.cumsum(np.sqrt(((P[1:] - P[:-1]) ** 2).sum(1)))])


def plen(P):
    return float(np.sqrt(((P[1:] - P[:-1]) ** 2).sum(1)).sum())


def resample(P, n, lo=0.0, hi=None):
    P = np.asarray(P, float)
    s = arc(P)
    hi = s[-1] if hi is None else hi
    t = np.linspace(lo, hi, n)
    return np.stack([np.interp(t, s, P[:, i]) for i in range(3)], 1)


def smooth(P, k=3):
    P = P.copy()
    for _ in range(k):
        P[1:-1] = .25 * P[:-2] + .5 * P[1:-1] + .25 * P[2:]
    return P


# ---------------------------------------------------------------- needle-thread loop
def _chord(H, Q, r=RT + .05):
    """Where the straight line H->Q (x,z) enters and leaves the case-holder circle."""
    c = np.array([0, HZ])
    d = Q - H
    L = np.hypot(*d) + 1e-9
    u = d / L
    m = float((c - H) @ u)
    near = H + u * min(max(m, 0), L)
    h2 = r * r - ((c - H) ** 2).sum() + m * m
    if h2 <= 0:
        return near, near, 0.0
    h = np.sqrt(h2)
    return H + u * min(max(m - h, 0), L), H + u * min(max(m + h, 0), L), h


def _legs(eye, hx, bights, ky, needle_in):
    """Full loop: eye -> hole -> front leg -> bight nodes -> behind the case -> hole (cloth top).
    bights: list of xyz, front first. ky: 0 = back leg runs direct, 1 = back leg fully behind the case."""
    ez = eye[2]
    out = sm((ez - 5.5) / 3.5)                       # needle still in the hole: front leg leaves it on the hook side
    yf, xf = lerp(.32, -.4, out), lerp(.5, 0, out)
    px = min(hx, .8)
    F = [(hx + xf, lerp(yf, -.1, sm(ez / 20 - .4)), min(ez, ZT)), (hx + xf, yf, min(ez, C0 - .05)), (px * .7 + xf, yf, min(ez, PLATE_B))]
    b0, b9 = np.array(bights[0]), np.array(bights[-1])
    f2 = np.array(F[2])
    mids = [f2 + (b0 - f2) * u for u in (.35, .7)]
    mids = [(m[0], -.45, m[2]) for m in mids]
    yk = lerp(.32, .6, needle_in)
    H = np.array([px * .7, PLATE_B - .2])
    a, b, _ = _chord(H, b9[[0, 2]])
    L = np.hypot(*(b9[[0, 2]] - H)) + 1e-9
    ya = lerp(lerp(yk, b9[1], np.hypot(*(a - H)) / L), YB, ky)
    yb = lerp(lerp(yk, b9[1], np.hypot(*(b - H)) / L), YB, ky)
    K = [(b[0], yb, b[1]), (a[0], ya, a[1]), (H[0], yk, H[1]), (hx, yk, .12), (hx + .2 * (1 - needle_in), lerp(.1, .6, needle_in), C0),
         (hx + .2 * (1 - needle_in), lerp(.1, .62, needle_in), ZT)]
    return np.array(F + mids + list(bights) + K, float)


REL = [  # loop sliding off the point: (angle from point, r, y) for 6 nodes; interpolated in cylinder coordinates
    [(-14, 12.0, -.1), (-14, 12.0, 1.5), (-14, 12.9, 1.85), (-17, 13.65, 2.6), (-31, 13.65, 5), (-45, 13.6, 9.7)],
    [(3, 12.0, -.1), (3, 12.0, 1.5), (3, 12.9, 1.85), (-4, 13.8, 1.7), (-30, 13.8, 3), (-46, 13.6, 6)],
    [(4, 12.0, -.2), (4, 12.0, -.2), (2, 12.8, -.2), (-14, 13.6, -.2), (-46, 13.3, -.2), (-49, 12.0, 3)],
    [(4, 12.0, -.2), (4, 12.0, -.2), (2, 12.0, -.2), (-14, 12.0, -.2), (-46, 12.0, -.1), (-49, 12.0, 4)],
    [(4, 12.0, -.2), (4, 12.0, 1.8), (4, 12.0, 3.8), (4, 12.0, 5.8), (4, 12.0, 7.8), (4, 12.0, 9.85)]]
REL = np.array(REL, float)
REL_T = np.array([0, .22, .46, .54, 1.0])     # share of the slip-off time per step


def hook_loop(theta_c, eye, hx, needle_in):
    """Loop held by the hook (theta_c = angle within the stitch cycle, CATCH..T_REL1)."""
    phi = hook_phi(theta_c)
    if theta_c <= T_REL0:
        n = REL[0].copy()
        lead = sm((phi - 27) / 60)
        n[4, 0] = lerp(-17, -31, lead)
        n[5, 0] = lerp(-17, -45, lead)
        back = sm((phi - 35) / 42)
        n[4, 2] = lerp(2.6, 5, back)
        n[5, 2] = lerp(2.7, 9.7, back)
        n[:, 0] = np.maximum(n[:, 0] + phi, 0)
    else:
        u = (theta_c - T_REL0) / (T_REL1 - T_REL0)
        i = min(int(np.searchsorted(REL_T, u, side="right")) - 1, 3)
        n = lerp(REL[i], REL[i + 1], sm((u - REL_T[i]) / (REL_T[i + 1] - REL_T[i])))
        n[:, 0] += phi
        back = 1.0
    return _legs(eye, hx, [cyl(*q) for q in n], back, needle_in)


BETA_OFF = 322.0
SEAT = 7.0                        # value of the free-loop parameter for a finished lock


def free_loop(s, eye, hx, beta0, var=None, off=(0., 0.)):
    """Loop that has left the hook. s 0..1: slides round the case holder (beta0 -> BETA_OFF);
    1..2 comes off over its top to the front; 2..3 shrinks to the plate hole; 3..4 over the hole edge,
    4..5 along under the cloth to its own hole; 5..6 closes there; 6..7 pulled up into the middle of the cloth.
    The bobbin thread runs over the back leg and under the bight: that is what locks them."""
    if s <= 1:
        be = lerp(beta0, BETA_OFF, s)
        P = _legs(eye, hx, [cyl(be, RT, y) for y in (-.2, 1.8, 3.8, 5.8, 7.8, YB)], 1.0, 0.0)
        return P
    px = min(hx, .8)
    ez = eye[2]
    top = [(hx - .2, -.1, min(ez, ZT)), (hx - .2, -.14, C0 - .05), (px * .7 - .2, -.38, PLATE_B)]

    def key(j):
        if j == 1:
            return free_loop(1.0, eye, hx, beta0)
        if j == 2:
            xb, yb, zb = var if var is not None else (-5.2, -.7, -8.6)
            fx, fz = xb / -5.2, (zb - PLATE_B) / (-8.6 - PLATE_B)
            zz = lambda q: PLATE_B + (q - PLATE_B) * fz
            e = 1.0 if var is None else 1.7                       # rounder end on a loose loop
            return np.array(top + [(-1.0 * fx, lerp(-.4, yb, .25), zz(-4.6)), (-2.6 * fx, lerp(-.5, yb, .6), zz(-6.6)),
                                   (xb, yb, zb), (xb - .5 * e, yb + .1, zb - .1 * e), (xb - .8 * e, yb + .25, zb + .1 * e), (xb - .9 * e, yb + .4, zb + .5 * e),
                                   (xb - .8 * e, yb + .55, zb + .9 * e), (xb - .3 * e if var is not None else xb * .85, yb * .8 + .3, zb + 1.5 * e),
                                   (-3.0 * fx, lerp(.3, yb + .8, .0 if var is None else .7), zz(-5.9)), (-1.2, .5, zz(-3.9)),
                                   (px * .7 - .1, .45, PLATE_B - .2), (hx, .32, .12), (hx + .2, .1, C0), (hx + .2, .1, ZT)], float)
        if j == 3:
            return np.array(top + [(-.8, -.38, -2.2), (-.9, -.38, -2.7),
                                   (-1.0, -.35, -3.2), (-1.1, -.25, -3.4), (-1.15, -.1, -3.5), (-1.15, .1, -3.5), (-1.1, .25, -3.4), (-1.0, .35, -3.2),
                                   (-.9, .4, -2.7), (-.7, .42, -2.2), (px * .7 - .1, .42, PLATE_B - .2), (hx, .32, .12),
                                   (hx + .2, .1, C0), (hx + .2, .1, ZT)], float)
        x, y = hx + off[0], off[1]
        if j == 4:
            return np.array([(hx - .2, -.1, ZT), (hx - .2, -.12, C0), (px * .5, -.33, .38), (-.2, -.36, .38), (-.42, -.34, .38), (-.56, -.27, .39),
                             (-.66, -.14, .39), (-.7, -.03, .39), (-.7, .06, .39), (-.67, .17, .36), (-.6, .27, .28), (-.42, .34, .14),
                             (-.2, .36, .12), (px * .5, .36, .12), (hx, .32, .12), (hx + .2, .1, C0), (hx + .2, .1, ZT)], float)
        if j == 5:
            return np.array([(x - .2, y - .1, ZT), (x - .2, y - .1, C0), (x - .28, y - .22, .4), (x - .34, y - .3, .39), (x - .42, y - .32, .39), (x - .5, y - .28, .39),
                             (x - .58, y - .18, .39), (x - .62, y - .06, .39), (x - .62, y + .06, .39), (x - .6, y + .18, .33), (x - .5, y + .28, .2),
                             (x - .35, y + .32, .12), (x - .2, y + .33, .12), (x - .1, y + .33, .12), (x, y + .32, .12), (x + .2, y + .1, C0), (x + .2, y + .1, ZT)], float)
        if j == 6:                                 # small loop right under the cloth: back leg low, front leg high
            return np.array([(x - .2, y - .1, ZT), (x - .2, y - .1, .9), (x - .2, y - .1, .7), (x - .21, y - .1, .6), (x - .2, y - .1, .5), (x - .18, y - .09, .4),
                             (x - .13, y - .07, .27), (x - .06, y - .04, .16), (x, y, .12), (x + .06, y + .04, .12), (x + .12, y + .08, .14),
                             (x + .17, y + .1, .22), (x + .2, y + .1, .32), (x + .2, y + .1, .42), (x + .2, y + .1, .55), (x + .2, y + .1, .9), (x + .2, y + .1, ZT)], float)
        zb = CM - .17
        a = np.linspace(0, PI, 11)
        c = lambda t: -.1 * np.cos(t)
        q = [(x - .2, y - .1, ZT), (x - .2, y - .1, CM + .5), (x - .2, y - .1, CM + .2)] + \
            [(x - .2 * np.cos(t), y + c(t), zb + .2 - .2 * np.sin(t)) for t in a] + \
            [(x + .2, y + .1, CM + .2), (x + .2, y + .1, CM + .5), (x + .2, y + .1, ZT)]
        return np.array(q, float)
    i = min(int(s), 6)
    P = lerp(key(i), key(i + 1), s - i)
    return P


# ---------------------------------------------------------------- one stitch cycle, needle thread
def upstream_len(theta, sc):
    E = takeup_eye(theta, sc)
    return float(np.linalg.norm(DISC - E) + np.linalg.norm(E - G_FACE))


TH_LOW = 295.0


def takeup_eye(theta, sc):
    th = theta if SCEN[sc]["takeup"] else TH_LOW
    e = takeup(th)[3]
    return np.array([e[0], -5.0, e[1]])


def bar_guide(theta):
    return np.array([1.6, -2.2, needle_tip(theta) + 33.0])


def bulge(theta_c, eye, amp_time, xh=0.0):
    """Leg on the scarf side while the needle has started to rise. Same thread length as at the bottom."""
    rise = max(needle_tip(theta_c) - TIP_BDC, 0) if theta_c > 180 else 0
    a = np.sqrt(4 * 6.0 * rise) / PI * amp_time
    u = np.linspace(0, 1, 9)
    return [(eye[0] + (xh - eye[0]) * w * .3, .59 + a * np.sin(PI * w) ** 1.0, eye[2] + .3 + 6.0 * w) for w in u]


def clear_parts(P):
    """Push thread points out of the plate (up on to it, or into the needle hole) and under the positioning finger tip."""
    P = P.copy()
    x, y, z = P.T
    r = np.hypot(x, y)
    lim = GEO["plate"]["hole_r"] - .2
    ins = (z < .15) & (z > PLATE_B - .13) & (r > lim)
    up = ins & ((.15 - z) <= (r - lim))
    P[up, 2] = .15
    side = ins & ~up
    P[side, :2] *= (lim / r[side])[:, None]
    f = GEO["finger"]
    a = rad(f["slant_deg"])
    dx, dz = x - f["at"][0], z - f["at"][1]
    u, v = np.abs(dx * np.cos(a) - dz * np.sin(a)), np.abs(dx * np.sin(a) + dz * np.cos(a))
    q = lambda w: w * w * (3 - 2 * w)
    w = q(np.clip((1.25 - u) / .45, 0, 1)) * q(np.clip((2.3 - v) / 1.1, 0, 1)) * np.clip((y + 1.1) / .4, 0, 1)
    P[:, 1] = np.maximum(P[:, 1], P[:, 1] + (2.05 - P[:, 1]) * w)
    return P


def eye_exit(eye, tip):
    """From the eye down the hook side of the needle to its point (only while the eye is above the cloth)."""
    ez = eye[2]
    w = sm((ez - ZT) / 1.5)
    lo = lambda q: lerp(ez, min(max(q, ZT + .1), ez), w)
    return np.array([(eye[0], .6 * w, ez - .3 * w), (eye[0], .6 * w, lo(tip + 2.3)), (eye[0], w * lerp(.6, .14, sm((tip - ZT + 2.3) / 2.3)), lo(tip))])


def with_exit(eye, tip, body):
    X = eye_exit(eye, tip)
    if eye[2] > ZT:
        up = np.cumprod(body[:, 2] >= X[-1, 2]).astype(bool)
        body = np.where(up[:, None], X[-1], body)
    return np.vstack([eye, X, body])


def down_leg(theta_c, eye, amp, xh=0.0):
    """Loop not (yet) hooked: eye -> up the scarf side -> hole -> cloth top."""
    ez = eye[2]
    top = (lerp(eye[0], xh, sm(ZT - ez)), .62 * sm(ZT + .5 - ez), max(ez, ZT) if ez > ZT else ZT)
    if ez > PLATE_B - 7:
        a = sm((PLATE_B - 1 - ez) / 6)
        P = [(eye[0], .6 * sm(ZT + .5 - ez), min(ez + .3 + 6 * w * a, max(ez, ZT))) for w in np.linspace(0, 1, 9)]
    else:
        P = bulge(theta_c, eye, amp, xh)
    return np.array(P + [(eye[0], .6 * sm(ZT + .5 - ez), max(min(PLATE_B, ZT), ez) if ez > PLATE_B else PLATE_B), top], float)


def _eye(theta, sc, shift=0.0):
    z = needle_tip(theta) + (30.5 if sc == "tail_eye" else EYE_H)
    return np.array([float(needle_x(theta, z, sc, shift)), 0., z])


def loose_var(k):
    """Where the end of a slack loop hangs: in front of the case holder, left of the positioning finger."""
    r = np.random.RandomState(100 + int(k)).rand(3)
    x = -4.4 - 4.4 * r[0]
    return x, -1.5 - 3.5 * r[1], max(-8.0 - 7.0 * r[2], PLATE_B + 1.9 * x)


def _cyc(theta):
    n = int(np.floor((theta - T_IN) / 360))
    return n, theta - 360 * n


def loop_nodes(theta_c, eye, hx, s, off=(0., 0.)):
    """Nodes eye -> ... -> cloth-top end of the back leg, for a hooked cycle. s = free-loop parameter."""
    phi = hook_phi(theta_c)
    if phi <= 4:
        return down_leg(theta_c, eye, 1.0)
    if theta_c <= T_REL1:
        nin = 1 - sm((theta_c - 262) / 25)
        A = hook_loop(theta_c, eye, hx, nin)
        if phi < 11:
            B = down_leg(theta_c, eye, 1.0)
            u = sm((phi - 4) / 7)
            return lerp(resample(B, 80), resample(A, 80), u)
        return A
    return free_loop(s, eye, hx, hook_phi(T_REL1) + 4, off=off)


def loose_s(theta_c):
    """Loop travel when nothing pulls it (one_stitch, no_takeup): it only falls clear of the case holder."""
    return 1.0 * sm((theta_c - T_REL1) / 40) + 1.0 * sm((theta_c - 335) / 40)


_TAB = {}


def _need(theta_c, sc, s):
    """Thread between the tension discs and the previous stitch, in stitch-0 coordinates."""
    eye = _eye(theta_c, sc, 0)
    hx = _hx(theta_c, sc)
    P = loop_nodes(theta_c, eye, hx, s)
    xp = _hx(theta_c, sc) + (STITCH if SCEN[sc]["feed"] else 0) - .2
    top = np.array([[xp, 0, ZT]])
    g = bar_guide(theta_c)
    return (upstream_len(theta_c, sc) + float(np.linalg.norm(G_FACE - g)) + float(np.linalg.norm(g - eye))
            + plen(np.vstack([with_exit(eye, needle_tip(theta_c), P), top])))


def _hx(theta_c, sc):
    """x of the hole made in this cycle."""
    return cloth_x(theta_c) - cloth_x(180.0) if SCEN[sc]["feed"] else 0.0


def _tables(sc):
    """Thread budget over one cycle: need (loop as the hook demands / seated later), total available, disc slip."""
    if sc in _TAB:
        return _TAB[sc]
    t = np.arange(T_IN, T_IN + 361.0, 1.0)
    need = np.array([_need(q, sc, SEAT) for q in t])
    use = STITCH * (1 if SCEN[sc]["feed"] else 0) + 2 * (ZT - CM) + .3
    M = need.max() - use
    late = t > T_REL1
    pull = np.where(late, np.maximum.accumulate(np.where(late, need, 0)) - M, 0)
    early = np.maximum(np.maximum.accumulate(np.where(late, 0, need)) - M, 0)
    slip = np.clip(np.maximum(pull, 0), 0, use)
    _TAB[sc] = dict(t=t, need=need, M=M, use=use, slip=slip, early=early, slack0=None)
    q = T_REL1
    _TAB[sc]["slack0"] = float(M - _need(q, sc, 0.0))
    return _TAB[sc]


_S = {}


def _s_table(sc):
    """free-loop parameter vs angle, solved so that thread length is conserved (slack at cast-off dies out in 12 deg)."""
    if sc in _S:
        return _S[sc]
    T = _tables(sc)
    ts = np.arange(T_REL1, T_IN + 360.01, .5)
    out = []
    for q in ts:
        avail = T["M"] + np.interp(q, T["t"], T["slip"]) - max(T["slack0"], 0) * (1 - sm((q - T_REL1) / 12))
        lo, hi = 0.0, SEAT
        for _ in range(24):
            m = .5 * (lo + hi)
            if _need(q, sc, m) > avail:
                lo = m
            else:
                hi = m
        out.append(hi)
    out = np.maximum.accumulate(out)
    _S[sc] = (ts, np.array(out))
    return _S[sc]


def s_of(theta_c, sc):
    if theta_c <= T_REL1:
        return 0.0
    if not SCEN[sc]["takeup"]:
        return loose_s(theta_c)
    return float(np.interp(theta_c, *_s_table(sc)))


# ---------------------------------------------------------------- public API
def _opt(sc, o):
    d = dict(pre=SCEN[sc]["pre"], nmax=24, feed_shift=SCEN[sc].get("feed_shift", 0.0))
    d.update(o)
    return d


DRAG = 1.6      # mm; how far the cloth can pull a stiff needle before the teeth start to slip under it


def _t_in():
    if not hasattr(_t_in, "v"):
        lo, hi = 0., 180.
        for _ in range(40):
            m = .5 * (lo + hi)
            lo, hi = (m, hi) if needle_tip(m) > C1 else (lo, m)
        _t_in.v = lo
    return _t_in.v


def _drag(theta, shift):
    """bad_timing: (cloth travel, needle displacement at the cloth). The cloth is hung up on the needle, so it moves less."""
    n = np.floor(theta / 360)
    t, ti = theta - 360 * n, _t_in()
    f = lambda q: cloth_x(360 * n + q, shift) - cloth_x(360 * n, shift)
    g = lambda d: DRAG * (1 - np.exp(-max(d, 0) / DRAG))
    inside = g(f(min(max(t, ti), 360 - ti)) - f(ti))
    per = f(ti) + g(f(360 - ti) - f(ti)) + f(360.) - f(360 - ti)
    x = n * per + f(min(t, ti)) + (inside if t > ti else 0) + (f(t) - f(360 - ti) if t > 360 - ti else 0)
    d = inside if ti < t <= 360 - ti else 0.0
    if t > 360 - ti:                               # springs back and rings once it is out
        w = t - (360 - ti)
        d = g(f(360 - ti) - f(ti)) * np.exp(-w / 8) * np.cos(w * .3)
    return float(x), float(d)


def _bend(theta, sc, shift):
    return _drag(theta, shift)[1] if sc == "bad_timing" else 0.0


def needle_x(theta, z, sc, shift):
    """Sideways position of the needle centre line at height z."""
    z = np.asarray(z, float)
    d = _bend(theta, sc, shift)
    if d == 0:
        return np.zeros_like(z)
    tip = needle_tip(theta)
    zl = max(tip, .5 * (C0 + C1))
    w = np.clip((tip + 30 - z) / (tip + 30 - zl), 0, 1)
    x = d * (3 * w ** 2 - w ** 3) / 2
    u = np.clip((zl - z) / 2.3, 0, 1)
    return np.where(z < zl, d + (min(d, .55) - d) * u * u * (3 - 2 * u), x)      # the plate hole holds it back


def state(theta, scenario="full", **opt):
    o = _opt(scenario, opt)
    S = SCEN[scenario]
    a = rad(theta)
    pin = np.array([R1 * np.sin(a) * TAKEUP["sgn"], 6.0, SHAFT_Z + R1 * np.cos(a)])
    tip = float(needle_tip(theta))
    th = theta if S["takeup"] else TH_LOW
    B, D, G, E, _ = takeup(th)
    dx, dz = feed_dog(theta, o["feed_shift"]) if S["feed"] else (0.0, -1.0)
    v3 = lambda p, y: np.array([p[0], y, p[1]])
    phi = hook_phi(theta)
    zz = np.linspace(tip + 30, tip, 40)
    return dict(theta=theta, stitch=int(np.floor(theta / 360)), needle_z=tip, needle_bend=_bend(theta, scenario, o["feed_shift"]),
                eye=_eye(theta, scenario, o["feed_shift"]), needle_curve=np.stack([needle_x(theta, zz, scenario, o["feed_shift"]), 0 * zz, zz], 1),
                bar_z=tip + 30.0, crank_center=np.array([0, 6., SHAFT_Z]), crank_pin=pin,
                conrod_end=np.array([0, 6., tip + PIN_ABOVE_TIP]),
                takeup_B=v3(B, -1.), takeup_D=v3(D, -1.), takeup_G=v3(G, -1.), takeup_eye=v3(E, -5.),
                hook_angle=phi, hook_point=np.array(cyl(phi, RP, .6)),
                feed_dog=(float(dx), float(dz)), cloth_dx=0.0 if not S["feed"] else (_drag(theta, o["feed_shift"])[0] if scenario == "bad_timing" else float(cloth_x(theta))),
                presser_foot=0.0, main_shaft=theta * TAKEUP["sgn"], lower_shaft=theta * TAKEUP["sgn"], hook_shaft=2 * theta,
                bobbin_angle=-(theta / 360) * GEO["thread_per_stitch"] / 8.0 * 180 / PI * S["hook"])


NL, NSEG, NSLOT, NTAIL = 260, 24, 24, 24


def _off(k, sc):
    """no_feed: locks crowd the same hole a little apart."""
    if sc != "no_feed":
        return (0., 0.)
    rr, an = min(.32 * np.sqrt(max(k, 0)), .95), 2.4 * k
    return (rr * np.cos(an), rr * np.sin(an))


def _jit(k, sc):
    """no_feed: every knot lands on the last one, a bit off, so the lump grows."""
    if sc != "no_feed":
        return None
    r = np.random.RandomState(7 + int(k)).rand(4)
    g = min(k, 12) / 12
    ang = 2.4 * k + r[0]
    return ang, .35 + .75 * g * r[1], .25 + 1.3 * g * r[2], r[3]


def _top_slot(k, theta, sc, o):
    """Finished stitch k of the needle thread: from the end of stitch k-1 to its own end (cloth top, x_k - .2)."""
    x = _x(k, theta, sc, o["feed_shift"])
    xp = _prev(k, theta, sc, o)
    if SCEN[sc]["takeup"]:
        ox, oy = _off(k, sc)
        px, py = _off(k - 1, sc)
        L = free_loop(SEAT, np.array([0, 0, 40.]), x, 230., off=(ox, oy))[::-1]
        run = [(xp - .2 + px, py - .1, ZT), (lerp(xp, x, .25), -.05, ZT + .03), (lerp(xp, x, .75), .05, ZT + .03)]
        j = _jit(k, sc)
        if j is not None:
            an, r, h, q = j
            run = run[:1] + [(r * np.cos(an + w * 5.2), r * np.sin(an + w * 5.2), ZT + h * np.sin(PI * w)) for w in np.linspace(.05, .95, 9)]
    else:
        L = free_loop(2.0, np.array([0, 0, 40.]), x, 230., loose_var(k))[::-1]
        run = [(xp - .2, -.1, ZT), (x, .0, ZT + .1)]
    return np.vstack([run, L])


def _strand(theta, sc, n, tc, o, s):
    """Live bobbin thread from the case slot X up to the end of finished stitch n-1 (in that order)."""
    hx = _x(n, theta, sc, o["feed_shift"])
    xp = _prev(n, theta, sc, o)
    ox, oy = _off(n, sc)
    px, py = _off(n - 1, sc)
    c = sm((tc - 290) / 30) * (1 - sm((tc - 415) / 25))     # moves to the middle of the hole while the needle is out
    S2, S1 = np.array([lerp(-.8, -.4, c), .1, PLATE_B]), np.array([lerp(-.75, -.3, c), .12, .05])
    end = np.array([xp - .3 + px, -.3 + py, .13 if SCEN[sc]["takeup"] else ZH])
    line = [lerp(S1, end, u) for u in (.3, .5, .7)]
    beh = [np.array(q) for q in ((-.6, .7, ZH), (0., .92, ZH), (.5, .86, ZH))]
    zl = .13 if SCEN[sc]["takeup"] else ZH
    rel = [np.array(q) for q in ((hx - .45, .1, zl), (hx - .1, .44, ZH), (hx + .35, .5, ZH))]
    q = min(max(s - 6, 0), 1) if SCEN[sc]["takeup"] else 0.0
    t = min(max(s - 5, 0), 1) if SCEN[sc]["takeup"] else 0.0
    lx, ly = hx + ox, oy
    tight = [np.array(p) for p in ((lx - .3, ly - .3, .13), (lx, ly, ZH), (lx + .3, ly + .42, ZH))]
    lock = [np.array(p) for p in ((lx - .3, ly - .3, .13), (lx, ly, CM + .2), (lx + .3, ly + .42, ZH))]
    N = [lerp(a, b, sm((tc - T_IN) / 15)) for a, b in zip(line, beh)]
    if SCEN[sc]["hook"]:
        w = sm((tc - 280) / 30)
        N = [lerp(lerp(lerp(a, b, w), d, t), c, q) for a, b, c, d in zip(N, rel, lock, tight)]
    else:
        w = sm((tc - 285) / 40)
        N = [lerp(a, b, w) for a, b in zip(N, line)]
    X = np.array(GEO["bobbin_exit"])
    P = [X, S2, S1, N[0]]
    if q > 0:
        P += [lerp(lerp(N[0], N[1], .5), np.array([lx - .08, ly - .28, CM - .2]), q), N[1], lerp(lerp(N[1], N[2], .5), np.array([lx + .08, ly + .28, CM - .2]), q)]
    else:
        P += [lerp(N[0], N[1], .5), N[1], lerp(N[1], N[2], .5)]
    P += [N[2], end]
    if SCEN[sc]["hook"] and _parked(n, sc, o):
        P = [X, S2, S1] + [lerp(S1, PARK, u) for u in (.3, .6)] + [PARK]
    return np.array(P)


PARK = np.array([-.45, .1, ZH])


def _parked(k, sc, o):
    return not SCEN[sc]["takeup"] and k > -o["pre"]


def _bob_slot(k, theta, sc, o):
    """Finished stitch k of the bobbin thread: from the end of stitch k-1 to its own end."""
    x = _x(k, theta, sc, o["feed_shift"])
    xp = _prev(k, theta, sc, o)
    if _parked(k, sc, o):
        return PARK + np.linspace(0, .02, 6)[:, None] * np.array([1., 0, 0])
    ox, oy = _off(k, sc)
    px, py = _off(k - 1, sc)
    run = [(xp - .3 + px, -.3 + py, .13 if SCEN[sc]["takeup"] else ZH), (lerp(xp, x, .3), -.05, ZU + .1), (lerp(xp, x, .7), .1, ZU + .1)]
    if SCEN[sc]["takeup"]:
        X, Y = x + ox, oy
        up = [(X + .3, Y + .42, ZH), (X + .08, Y + .28, CM - .2), (X, Y, CM + .2), (X - .08, Y - .28, CM - .2), (X - .3, Y - .3, .13)]
        j = _jit(k, sc)
        if j is not None:
            an, r, h, q = j
            run = run[:1] + [(.8 * r * np.cos(-an - w * 5), .8 * r * np.sin(-an - w * 5), ZU - .8 * h * np.sin(PI * w)) for w in np.linspace(.05, .95, 9)]
    else:
        up = [(x + .35, .5, ZH), (x + .1, .47, ZH), (x - .1, .44, ZH), (x - .3, .25, ZH), PARK]
    return np.array(run + up, float)


def _x(k, theta, sc, shift):
    if not SCEN[sc]["feed"]:
        return 0.0
    if sc == "bad_timing":
        return _drag(theta, shift)[0] - STITCH * (k + 1)
    return cloth_x(theta, shift) - STITCH * k - cloth_x(180.)


def _prev(k, theta, sc, o):
    """x where stitch k-1 ends."""
    return _x(k, theta, sc, o["feed_shift"]) + (STITCH if SCEN[sc]["feed"] or k <= -o["pre"] else 0.0)


def _seam(theta, sc, o, n, slot, cover, start):
    """Finished stitches -pre..nmax-1 as fixed blocks, newest first. Unmade stitches are collapsed on `start`.
    cover = how much (0..1) of the newest finished stitch n-1 already belongs to the seam."""
    blocks, live_tail = [], None
    for k in range(o["nmax"] - 1, -o["pre"] - 1, -1):
        if k > n - 1:
            blocks.append(None)
            continue
        Q = smooth(resample(slot(k, theta, sc, o), 72), 1)
        if k == n - 1 and cover < 1:
            L = arc(Q)[-1]
            a = np.minimum(np.linspace(0, L, NSLOT), cover * L)
            s = arc(Q)
            blocks.append(np.stack([np.interp(a, s, Q[:, i]) for i in range(3)], 1)[::-1])
            live_tail = resample(Q, 40, cover * L, L)[::-1]
        else:
            blocks.append(resample(Q, NSLOT)[::-1])
    return blocks, live_tail


def _tail(theta, sc, o, z, side):
    first = -o["pre"]
    x = _x(first, theta, sc, o["feed_shift"]) + STITCH - (.2 if side > 0 else .3)
    u = np.linspace(0, 1, NTAIL)
    y0 = -.1 if side > 0 else -.3
    return np.stack([x + 24 * u, y0 + 1.6 * np.sin(5 * u) * u, np.full(NTAIL, z)], 1)


def _sag(a, b, extra, n, d=np.array([-1., -.25, 0.])):
    """Straight run a->b with `extra` mm of slack shown as a shallow bow."""
    u = np.linspace(0, 1, n)
    L = np.linalg.norm(b - a)
    A = 2 / PI * np.sqrt(max(extra, 0) * L * (1 + max(extra, 0) / (3 * L)))
    return a + (b - a) * u[:, None] + d / np.linalg.norm(d) * (A * np.sin(PI * u))[:, None]


def threads(theta, scenario="full", info=None, **opt):
    sc, o = scenario, _opt(scenario, opt)
    S = SCEN[sc]
    n, tc = _cyc(theta)
    if S["hook"] and n < -o["pre"]:          # before the first stitch: needle waiting above
        n, tc = -o["pre"], theta + 360 * o["pre"]
    bend = _bend(theta, sc, o["feed_shift"])
    eye = _eye(theta, sc, o["feed_shift"])
    made = n if S["hook"] else 0
    made = min(max(made, -o["pre"]), o["nmax"])
    cover = sm((tc - T_IN) / (T_HAND - T_IN)) if S["hook"] else 1.0
    s = s_of(tc, sc) if S["hook"] else 0.0
    # --- needle thread below the needle bar guide
    blocks, lt = _seam(theta, sc, o, made, _top_slot, cover, None)
    tail = _tail(theta, sc, o, ZT, 1)
    has = made > -o["pre"]
    anchor = np.array([_x(made - 1, theta, sc, o["feed_shift"]) - .2 + _off(made - 1, sc)[0], _off(made - 1, sc)[1] - .1, ZT]) if has else tail[0]
    if sc == "tail_eye":
        body = np.array([(0, .6, eye[2]), (1.2, .5, lerp(eye[2], ZT, .55)), (2.2, .2, ZT + .8)])
    elif S["hook"]:
        hx = _x(n, theta, sc, o["feed_shift"])
        body = loop_nodes(tc, eye, hx, s, _off(n, sc))
        if not S["takeup"] and s > 1:
            body = free_loop(s, eye, hx, hook_phi(T_REL1) + 4, loose_var(n))
    else:
        body = down_leg(tc, eye, 1 - sm((tc - 200) / 22), bend)
    P = [eye[None], body] if sc == "tail_eye" else [with_exit(eye, needle_tip(theta), body)]
    P.append(anchor[None] if lt is None else lt)
    live = clear_parts(smooth(resample(np.vstack(P), NL), 3)) if sc != "tail_eye" else smooth(resample(np.vstack(P), NL), 3)
    live[0] = eye
    seam_end = live[-1]
    seam = [np.repeat(seam_end[None], NSLOT, 0) if b is None else b for b in blocks]
    # --- above
    E = takeup_eye(theta, sc)
    g = bar_guide(theta) + np.array([0, 0, 0])
    slack = 0.0
    if S["takeup"]:
        if S["hook"]:
            T = _tables(sc)
            slack = T["M"] + np.interp(tc, T["t"], T["slip"]) - _need(tc, sc, s)
        else:
            slack = 0.0
    groove = np.array([[0, -.42, lerp(eye[2] + .6, g[2] - 2.5, w)] for w in np.linspace(1, 0, 14)])
    groove[:, 0] = needle_x(theta, groove[:, 2], sc, o["feed_shift"])
    if sc == "tail_eye":
        groove = np.array([lerp(g, eye, w) for w in np.linspace(.1, .95, 14)])
    up = [_sag(SPOOL, G_TOP, 0, NSEG), _sag(G_TOP, DISC, 0, NSEG), _sag(DISC, E, 0, NSEG), _sag(E, G_FACE, slack, 2 * NSEG),
          _sag(G_FACE, g, 0, NSEG), groove]
    top = np.vstack(up + [live] + seam + [tail])
    # --- bobbin thread
    bb, blt = _seam(theta, sc, o, made, _bob_slot, cover, None)
    btail = _tail(theta, sc, o, ZH, -1)
    st = _strand(theta, sc, n if S["hook"] else made, tc, o, s)
    if not S["hook"]:
        st[-1] = (_x(made - 1, theta, sc, o["feed_shift"]) - .3 , -.3, ZH)
    if blt is not None:
        st = np.vstack([st[:-1], blt])
    elif not has:
        st[-1] = btail[0]
    ph = rad(state(theta, sc, **opt)["bobbin_angle"])
    rb = GEO["bobbin_fill_r"]
    w = np.linspace(-2.5 * 2 * PI, 0, 60)
    a_end = rad(-60.)
    wind = np.stack([rb * np.sin(a_end + w), 3.6 + 4 * (w / w[0]), HZ + rb * np.cos(a_end + w)], 1)
    X = np.array(GEO["bobbin_exit"])
    inner = np.array([wind[-1], cyl(-48, 10.6, 3.2), cyl(-36, 10.9, 2.0), cyl(-26, 11.0, 1.2), cyl(-14, 10.6, .45), X])
    blive = smooth(resample(st, 150), 3)
    bobbin = np.vstack([wind, smooth(resample(inner, 40), 3), blive]
                       + [np.repeat(blive[-1][None], NSLOT, 0) if b is None else b for b in bb] + [btail])
    if info is not None:
        i0 = sum(len(q) for q in up)
        info.update(live=slice(i0, i0 + NL), seam=slice(i0 + NL, len(top)), blive=slice(100, 250), slack=slack, s=s, n=n, tc=tc, ph=ph)
    return dict(top=top, bobbin=bobbin)


GEO = dict(
    needle=dict(length=38.6, blade_d=.9, shank_d=2.0, shank_len=10.0, eye_h=EYE_H, eye_w=.38, eye_len=1.2, long_groove_side="-y",
                scarf_side="+y", scarf_from_tip=(4.9, 9.8), scarf_y=.28, tip_len=2.5, clamp_above_tip=30.0),
    needle_bar=dict(d=7.0, length=50.0, stroke=STROKE, guide_offset=(1.6, -2.2, 33.0)),
    crank=dict(center=(0, 6.0, SHAFT_Z), r=R1, conrod=ROD, pin_above_tip=PIN_ABOVE_TIP),
    takeup=TAKEUP,
    hook=dict(center=(0, HZ), r_point=RP, r_in=12.3, finger_y=(.36, 1.3), finger_front_recess=(.5, 5.0), gap_to_needle=.08, crotch_deg=CROTCH,
              finger_deg=(-16.0, 0.0), wall_deg=(-42.0, -16.0), wall_y=(.86, 12.0), rim_y=(10.8, 12.0), disc_y=(12.0, 13.5), disc_r=13.2, direction="clockwise seen from the front (-y)",
              shaft_d=8.0, catch_deg=CATCH),
    case_holder=dict(r=11.7, y=(.9, 9.4), needle_relief=dict(half_width=3.0, z_min=-18.5, y_front=2.9)),
    bobbin_case=dict(r=11.0, y=(.9, 9.0)), bobbin=dict(r=10.5, y=(2.4, 8.8), core_r=4.0), bobbin_fill_r=8.0,
    bobbin_exit=(-1.35, .1, -11.9),
    finger=dict(at=(-2.95, -11.2), half_w=.6, half_len=.9, slant_deg=-17.0, y_tip=1.6, notch_floor=2.7, notch_half_w=1.3, arm_y=(-9.0, 1.6)),
    plate=dict(z=(PLATE_B, 0.0), hole_r=1.1, slots_y=((-5.0, -2.4), (2.4, 5.0)), slots_x=(-10.0, 10.0)),
    cloth=dict(z=(C0, C1)),
    feed_dog=dict(rows_y=((-4.7, -2.7), (2.7, 4.7)), x=(-7.5, 7.5), tooth_pitch=1.5, tooth_h=.8, body_h=2.3, up=DOG_UP, stitch=STITCH, half_window=FEED_HALF),
    presser_foot=dict(x=(-6.0, 14.0), y=(-7.0, 7.0), z_bottom=C1 + .2, needle_slot_r=2.0),
    shafts=dict(main=(0, SHAFT_Z), lower=(38.0, HZ), ratio_hook=2.0),
    tension_disc=dict(at=tuple(DISC), r=9.0), guides=dict(top=tuple(G_TOP), face=tuple(G_FACE)), spool=dict(at=tuple(SPOOL), r=16.0, h=45.0),
    thread_d=.24, thread_per_stitch=STITCH + 2.5)
