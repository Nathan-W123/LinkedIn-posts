"""The 18 shots: main-shaft angle against time, cameras, what is visible, and the few motions machine.py does not have.

pose(frame_float) -> (look, pose) for the renderer. All mechanism motion = machine.state / machine.threads at theta(t)."""
import base64, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import machine as m

B = json.load(open(os.path.join(HERE, "..", "audio", "beats.json")))
FPS, FRAMES = B["fps"], B["frames"]
CUTS = [0] + [int(round(b["start"] * FPS)) - 3 for b in B["beats"][1:]] + [FRAMES]
SH, HZ = m.SHAFT_Z, m.HZ
sm, lerp = m.sm, m.lerp
ORANGE_T = 1.2


def shot_of(f):
    f = min(max(f, 0), FRAMES - 1e-6)
    i = int(np.searchsorted(CUTS, f, side="right")) - 1
    return i + 1, (f - CUTS[i]) / FPS, (CUTS[i + 1] - CUTS[i]) / FPS


def curve(t, *kt):
    """smooth monotone curve through (time, value) pairs (PCHIP)."""
    from scipy.interpolate import PchipInterpolator
    k = np.array(kt, float)
    if t <= k[0, 0]: return float(k[0, 1])
    if t >= k[-1, 0]: return float(k[-1, 1])
    return float(PchipInterpolator(k[:, 0], k[:, 1])(t))


def arrive(t, t0=0.0, hold=.35, fade=ORANGE_T):
    """orange glow of a new part: full at t0, real material `fade` seconds after the hold"""
    return 1 - sm((t - t0 - hold) / fade)


def ease_out(u):
    u = min(max(u, 0), 1)
    return 1 - (1 - u) ** 3


# ---------------------------------------------------------------- matrices (row major 4x4)
def Mt(R=np.eye(3), p=(0, 0, 0)):
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = p
    return M


def Ry(deg):                                       # +z turns towards +x: clockwise seen from the front (-y)
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def frame_x(ex, ez):                               # local x along (ex,ez), local z = +90 deg
    n = np.hypot(ex, ez); ex, ez = ex / n, ez / n
    return np.array([[ex, 0, -ez], [0, 1, 0], [ez, 0, ex]])


def frame_z(ex, ez):                               # local z along (ex,ez)
    n = np.hypot(ex, ez); ex, ez = ex / n, ez / n
    return np.array([[ez, 0, ex], [0, 1, 0], [-ex, 0, ez]])


def f32(a):
    return base64.b64encode(np.ascontiguousarray(a, np.float32).tobytes()).decode()


# gear mesh: idler and hook gear phases so that teeth meet gaps
def _mesh(phiA, nA, alpha, nB):
    fa = ((alpha - phiA) * nA / 360)
    return alpha + 180 - (.5 - fa) * 360 / nB        # angle of a tooth of B at rest


G14 = _mesh(0, 32, -90, 14)
G16 = _mesh(G14, 14, -90, 16)


def belt_ribs(theta):
    A, Bc, r = np.array([0, SH]), np.array([38., HZ]), 15.0
    d = Bc - A; L = np.linalg.norm(d); u = d / L; n = np.array([-u[1], u[0]])
    P = 2 * L + 2 * np.pi * r; N = 121
    # path A(+n side) -> B, round B, back, round A. n = side the belt goes down on for a clockwise pulley
    s0 = np.radians(theta) * r
    out = []
    for k in range(N):
        s = (s0 + k * P / N) % P
        if s < L: p, t = A + n * r + u * s, u
        elif s < L + np.pi * r:
            a = (s - L) / r; q = n * np.cos(a) + u * np.sin(a); p, t = Bc + q * r, -n * np.sin(a) + u * np.cos(a)
        elif s < 2 * L + np.pi * r: p, t = Bc - n * r - u * (s - L - np.pi * r), -u
        else:
            a = (s - 2 * L - np.pi * r) / r; q = -n * np.cos(a) - u * np.sin(a); p, t = A + q * r, n * np.sin(a) - u * np.cos(a)
        M = Mt(frame_x(*t), (p[0], 0, p[1])); out.append(M)
    return f32(np.array(out))


# ---------------------------------------------------------------- scene assembly
class Pose:
    def __init__(s):
        s.o, s.tubes, s.cloth, s.cam, s.weave = {}, {}, {}, None, .55

    def add(s, part, M=np.eye(4), key=None, **k):
        d = dict(part=part, m=[round(float(v), 5) for v in np.asarray(M).ravel()])
        d.update({a: b for a, b in k.items() if b is not None})
        s.o[key or part] = d

    def tube(s, key, P, r, c, **k):
        P = np.asarray(P, float); r = np.broadcast_to(np.asarray(r, float), (len(P),))
        s.tubes[key] = dict(p=f32(P), r=f32(r), c=c, **k)

    def out(s):
        return dict(objs=s.o, tubes=s.tubes, cloth=s.cloth, cam=s.cam, weave=s.weave)


def needle(P, S, part="needle", bar=True, tail=False, glow=0, eye=None, clamp_glow=0, dz=0, dim=None, bar_dz=0, fat=1.0):
    T = Mt(np.diag([fat, fat, 1.]), (0, 0, S["needle_z"] + dz))
    k = {}
    if abs(S["needle_bend"]) > 1e-4:
        c = S["needle_curve"][::-1]
        k["bend"] = [float(v) for v in np.interp(np.linspace(0, 30, 31), c[:, 2] - S["needle_z"], c[:, 0])]
    P.add(part, T, glow=glow, eye=eye, dim=dim, **k)
    if bar:
        T = Mt(p=(0, 0, S["needle_z"] + dz + bar_dz))
        for q in (("bar_tail",) if tail else ("bar", "bar_guide")) + ("bar_screw", "bar_lug"):
            P.add(q, T, glow=clamp_glow, dim=dim)


def head(P, S, lever=True, glow=0, crank=True, dim=None):
    if crank:
        P.add("crank", Mt(Ry(S["main_shaft"]), (0, 0, SH)), dim=dim)
        e, p = S["conrod_end"], S["crank_pin"]
        P.add("conrod", Mt(frame_z(p[0] - e[0], p[2] - e[2]), (e[0], 0, e[2])), dim=dim)
    if lever:
        b, d, g, e = S["takeup_B"], S["takeup_D"], S["takeup_G"], S["takeup_eye"]
        P.add("lever", Mt(frame_x(d[0] - b[0], d[2] - b[2]), (b[0], 0, b[2])), glow=glow, dim=dim if not glow else None)
        P.add("lever_pin", Mt(p=(d[0], 0, d[2])), glow=glow, dim=dim)
        P.add("rocker", Mt(frame_x(d[0] - g[0], d[2] - g[2]), (g[0], 0, g[2])), glow=glow * .0, dim=dim)
        P.add("rocker_stud", dim=dim)


def thread_guides(P, dim=None, spool=True):
    for q in ("guide_face", "guide_top", "disc_a", "disc_b", "disc_stud", "disc_knob") + (("spool_core", "spool_pin", "spool_wind") if spool else ()):
        P.add(q, dim=dim)


def hook(P, S, glow=0, off=(0, 0, 0), dim=None):
    P.add("hook", Mt(Ry(S["hook_angle"]), np.array([0, 0, HZ]) + off), glow=glow, dim=dim)
    P.add("shaft_hook", Mt(Ry(S["hook_angle"]), np.array([0, 0, HZ]) + off), dim=dim)


def bobbin(P, S, glow=0, off=(0, 0, 0), a=.16, finger=1.0, dim=None, wind=True, wob=0.0, finger_glow=0):
    o = np.array([0, 0, HZ]) + off
    W = Ry(wob)
    P.add("case", Mt(W, o), a=a, glow=glow, order=12)
    P.add("case_lip", Mt(W, o), glow=glow, dim=dim); P.add("case_eyelet", Mt(W, o), glow=glow, dim=dim); P.add("case_notch", Mt(W, o), glow=glow, dim=dim)
    R = Ry(S["bobbin_angle"] + wob)
    P.add("bobbin_back", Mt(R, o), a=a * .7, glow=glow, order=10); P.add("bobbin_front", Mt(R, o), a=a * .7, glow=glow, order=11)
    P.add("bobbin_core", Mt(R, o), glow=glow * .8, dim=dim)
    if wind: P.add("bobbin_wind", Mt(R, o), dim=dim)
    if finger:
        P.add("finger", Mt(p=off), dim=dim, glow=finger_glow, a=finger if finger < 1 else None)
        P.add("finger_mount", Mt(p=off), a=.045 * finger, order=21)


def dogs(P, S, front=True, back=True, link=True, glow=0, dim=None):
    T = Mt(p=(S["feed_dog"][0], 0, S["feed_dog"][1]))
    for q, on in (("dog_front", front), ("dog_back", back), ("dog_link", link), ("dog_yoke", link == "full")):
        if on: P.add(q, T, glow=glow if q in ("dog_front", "dog_back") else glow * .12, dim=dim)


def lower(P, S, glow=0, dim=None, hookgear=True, a=None):
    th = S["lower_shaft"]
    Lw = Mt(Ry(th), (38, 0, HZ))
    for q in ("shaft_low", "cam_feed", "cam_lift", "gear32"): P.add(q, Lw, glow=glow if q == "shaft_low" else 0, dim=dim)
    P.add("pulley", Lw, key="pulley_low", dim=dim)
    P.add("pulley", Mt(Ry(th), (0, 0, SH)), key="pulley_main", dim=dim)
    P.add("gear14", Mt(Ry(G14 - th * 32 / 14), (15, 0, HZ)), dim=dim); P.add("idler_stud", dim=dim)
    P.add("gear16", Mt(Ry(G16 + 2 * th), (0, 0, HZ)), dim=dim)
    P.add("belt", dim=dim); P.add("belt_rib", inst=belt_ribs(th), dim=dim)


def main_shaft(P, S, glow=0, off=0, dim=None, wheel=True):
    T = Mt(Ry(S["main_shaft"]), (0, off, SH))
    P.add("shaft_main", T, glow=glow, dim=dim)
    if wheel: P.add("handwheel", T, dim=dim)


def holes_for(S, th, sc, o, extra=None):
    """open holes in the cloth: one at every stitch, a wider one round the needle"""
    H = []
    n, tc = m._cyc(th)
    x = lambda k: m._x(k, th, sc, o.get("feed_shift", m.SCEN[sc].get("feed_shift", 0)))
    pre = o.get("pre", m.SCEN[sc]["pre"])
    lo = -pre if m.SCEN[sc]["feed"] else 0
    hi = n if m.SCEN[sc]["hook"] else 0
    for k in range(lo, hi): H.append([float(x(k)), .34])
    zc = np.clip(m.C1 - S["needle_z"], 0, 2.6) / 2.6
    bend = float(S["needle_bend"])
    nx = float(x(hi)) if m.SCEN[sc]["feed"] and sc != "bad_timing" else bend
    if zc > 0: H.append([nx if tc < 285 else float(x(hi)), .36 + .24 * zc])
    elif m.SCEN[sc]["hook"] and tc > 270 or sc in ("no_hook",): H.append([float(x(hi)) if m.SCEN[sc]["feed"] else 0., .5])
    return H


def bend_over(Q, edge=62.0, br=9.0):
    """threads lying on the cloth follow it over the bed edge (same path as setCloth in scene.js)"""
    Q = Q.copy(); s, h = Q[:, 0].copy(), Q[:, 2] - m.C0; a = s - edge; on = (a > 0) & (np.abs(h) < 6)
    q = np.pi / 2 * br; lim = 46 - 2 * br
    t = np.clip(a / br, 0, np.pi / 2); px = edge + br * np.sin(t); pz = m.C0 - br * (1 - np.cos(t)); nx, nz = np.sin(t), np.cos(t)
    d = a - q; k = d > 0; px = np.where(k, edge + br + np.minimum(d, lim) * .06, px); pz = np.where(k, m.C0 - br - np.minimum(d, lim), pz); nx, nz = np.where(k, 1, nx), np.where(k, 0, nz)
    e = d - lim; k = e > 0; t = np.clip(e / br, 0, np.pi / 2); rest = np.maximum(e - q, 0)
    px = np.where(k, edge + br + lim * .06 + br * (1 - np.cos(t)) + rest, px); pz = np.where(k, m.C0 - br - lim - br * np.sin(t), pz); nx, nz = np.where(k, np.cos(t), nx), np.where(k, np.sin(t), nz)
    Q[on, 0] = (px + nx * h)[on]; Q[on, 2] = (pz + nz * h)[on]
    return Q


def cloth(P, S, dx=None, holes=(), front=0.0, back=1.0, edge=None, depth=60, dim=None, len=None):
    dx = S["cloth_dx"] if dx is None else dx
    base = dict(dx=float(dx), holes=[[float(h[0]), float(h[1])] for h in holes if abs(h[0]) < 14.5], depth=depth)
    if edge: base["edge"] = edge
    if len: base["len"] = len
    if dim: base["dim"] = dim
    if back > 0: P.cloth["cloth_back"] = dict(base, side=1, a=back)
    if front > 0: P.cloth["cloth_front"] = dict(base, side=-1, a=front)


def plate(P, front=0.0, back=1.0, dim=None):
    if back: P.add("plate_back", dim=dim, a=back if back < 1 else None)
    if front >= 1: P.add("plate_front", dim=dim)
    elif front > 0: P.add("plate_front", mat="ghost", a=front, order=14)


def needle_r(z, fat=1.0):
    """drawn radius of needle, shank and clamp nose at height z above the point"""
    r = (.45 * np.clip(z / 2.6, 0, 1) ** .72 + .03 + .55 * np.clip((z - 26.2) / 2.0, 0, 1)) * fat
    return np.where(z > 30, np.maximum(r, 2.08), r)


def clear_needle(Q, r, S, fat, sc):
    """Threads are drawn thicker than the model's: move them out of the needle by that much (not inside the hole). In the long groove the thread sits between the lips."""
    Q = Q.copy(); zr = Q[:, 2] - S["needle_z"]; ze = S["eye"][2] - S["needle_z"]
    xb = m.needle_x(0, 0, "full", 0) * 0 + np.interp(zr, S["needle_curve"][::-1, 2] - S["needle_z"], S["needle_curve"][::-1, 0]) if abs(S["needle_bend"]) > 1e-4 else 0 * zr
    x, y = Q[:, 0] - xb, Q[:, 1]; rho = np.hypot(x, y) + 1e-9
    lip = .40 * fat + np.sqrt(np.maximum(r ** 2 - (.2 * fat) ** 2, 0)); deep = .2 * fat + r
    groove = (y < 0) & (np.abs(x) < .3) & (zr > 3.4) & (zr < 26)
    need = np.where(groove, np.where(r > .2 * fat, lip, deep), needle_r(zr, fat) + r)
    e = np.abs(zr - ze); w = np.clip((e - .5) / .9, 0, 1); w = w * w * (3 - 2 * w)
    on = (zr > -.1) & (zr < 34) & (rho < need)
    ux, uy = np.where(rho > .08, x / rho, 0), np.where(rho > .08, y / rho, 1.)
    d = np.where(on, (need - rho) * w, 0)
    k = np.array([1, 2, 3, 2, 1.]) / 9
    dx, dy = np.convolve(d * ux, k, "same"), np.convolve(d * uy, k, "same")
    Q[:, 0] += np.where(on, d * ux, dx); Q[:, 1] += np.where(on, d * uy, dy)
    return Q


def red(P, th, sc, r=.18, r_up=None, xray=0, seg=10, yarn=None, cutlen=None, info=None, key="red", dim=None, slack=0, fat=1.0, draw=True, nosh=None, bed=None, **o):
    info = {} if info is None else info
    T = m.threads(th, sc, info, **o)
    Q = T["top"].copy()
    n = m.NSEG
    # the two legs at the take-up eye pass on either side of the ring
    E = Q[3 * n - 1].copy()
    Q[:n, 1] += np.linspace(0, -5, n); Q[n:2 * n, 1] += np.linspace(-5, 0, n)       # guide on the arm sits 5 mm further forward (see scene.py)
    ra = .95 + (r if r_up is None else r_up)
    for a, b, s in ((2 * n, 3 * n, ra), (3 * n, 5 * n, -ra)):
        d = np.linalg.norm(Q[a:b] - E, axis=1); Q[a:b, 1] += s * np.exp(-((d - 3) / 3.2) ** 2) * (1 - np.exp(-d / .8))
    if slack:
        u = np.linspace(0, 1, 2 * n); Q[3 * n:5 * n] = m._sag(E, m.G_FACE, slack, 2 * n)
    r_up = r if r_up is None else r_up
    z0 = S_tip(th, sc) + 46
    w = np.clip((Q[:, 2] - z0) / 14, 0, 1)
    rad = r + (r_up - r) * w
    Q = clear_needle(Q, rad, m.state(th, sc, **o), fat, sc)
    if bed: Q = bend_over(Q, bed)
    info.update(Q=Q, rad=rad)
    if draw: P.tube(key, Q, rad, "red", seg=seg, yarn=yarn or .30 / r, **({"xray": xray} if xray else {}), **({"dim": dim} if dim else {}), **({"nosh": 1} if nosh else {}))
    return T, info


def S_tip(th, sc):
    return m.needle_tip(th)


def blue(P, T, r=.18, seg=10, reveal=1.0, off=(0, 0, 0), hide=False, xray=0, wob=0.0, bed=None):
    Q = T["bobbin"].copy()
    # the lead from the wound thread leaves the case beside the stop finger, not through it: over the bobbin's rim, out of the open recess, to the eyelet
    c = [Q[59]] + [np.array(m.cyl(*q)) for q in ((-46, 8.5, 3.5), (-28, 9.4, 3.5), (-15, 10.1, 3.5), (-9, 10.75, 3.2), (-7.4, 10.85, 2.6), (-7.4, 10.6, 1.4))] + [Q[100]]
    Q[60:100] = m.smooth(m.resample(np.array(c), 42), 2)[1:-1]
    if wob:
        w = np.clip((-5 - Q[:, 2]) / 6.5, 0, 1); a = np.radians(wob) * w; x, z = Q[:, 0].copy(), Q[:, 2] - HZ
        Q[:, 0], Q[:, 2] = x * np.cos(a) + z * np.sin(a), HZ - x * np.sin(a) + z * np.cos(a)
    if reveal < 1:
        s = m.arc(Q); L = s[-1] * 0 + s[250] if len(Q) > 250 else s[-1]
        k = s <= max(reveal, .02) * L
        Q = Q[k]
    Q = Q + np.asarray(off)
    if bed: Q = bend_over(Q, bed)
    P.tube("blue", Q, r, "blue", seg=seg, yarn=.30 / r, **({"xray": xray} if xray else {}))


# ---------------------------------------------------------------- cameras and light
def cam(P, at, az, el, w, fov=24, cy=805, roll=0):
    """w = mm across the 1080 px width at the target; az = degrees from straight-on front towards -x; el up"""
    a, e = np.radians(az), np.radians(el)
    d = w * 16 / 9 / 2 / np.tan(np.radians(fov / 2))
    eye = np.array(at, float) + d * np.array([-np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    P.cam = dict(eye=eye.tolist(), at=[float(v) for v in at], fov=fov, cy=cy, near=max(d * .12, .5), far=d * 6 + 900)


def cam_at(P, at, az, el, d, fov, cy, cx):
    """camera at distance d; (cx, cy) = where the target lands on the finished (mirrored) 1080x1920 frame"""
    a, e = np.radians(az), np.radians(el)
    eye = np.array(at, float) + d * np.array([-np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    P.cam = dict(eye=eye.tolist(), at=[float(v) for v in at], fov=float(fov), cy=float(cy), cx=float(cx), near=8., far=d * 6 + 900)


def light(az, el, focus, fr, key=(-.75, .85, .75), rim=(.9, .55, -.65), keyC=2.6, env=(2.6, 2.4, 1.5, 1.2), bg=1.0, ao=2.0, soft=.09, expo=1.0, fill=.16, bgc=(.5, .60), warm=0, xbox=None, shade=1.0, sky=1.0, shR=1.6, fade=0.0):
    """key / rim / soft boxes are given in camera axes (right, up, towards camera) of the shot's first camera, so every shot is lit from the same side.
    The picture is mirrored afterwards, so -right here is right on screen."""
    a, e = np.radians(az), np.radians(el)
    C = np.array([-np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    Rr = np.array([np.cos(a), -np.sin(a), 0.]); Up = np.cross(C, Rr)
    W = lambda v: (v[0] * Rr + v[1] * Up + v[2] * C).tolist()
    k = np.array([1.0, .93, .84]) * keyC
    return dict(key=W(key), rim=W(rim), keyC=k.tolist(), rimC=(np.array([.55, .78, 1.0]) * 1.5).tolist(), fill=[fill * .9, fill, fill * 1.1], sky=(np.array([.085, .10, .125]) * sky).tolist(), gnd=(np.array([.020, .022, .030]) * sky).tolist(),
                env=list(env), boxes=[W((-.55, .85, .35)), W((-1.0, .15, .10)), W((1.0, .1, .22)), W((.15, .95, -.35))], front=W((-.25, .25, .93)), bg0=[.0042 * bg, .0055 * bg, .0085 * bg], bg1=[.030 * bg, .046 * bg, .064 * bg], bgc=list(bgc),
                focus=list(map(float, focus)), fr=fr, ao=ao, soft=soft, expo=expo, shade=shade, xbox=xbox, shR=shR, fade=fade)


# ---------------------------------------------------------------- own animations (not in machine.py)
def hand_path(ze, L, r=0.0):
    """Hand sewing: thread fixed in the cloth at x=9 (previous stitch), over to the hole at 0, down (or up) to the needle's eye at height ze, constant length L."""
    ZT = m.C1 + .2
    A = np.array([9., -.1, ZT])
    if ze > ZT + .5:                              # needle still above: bow from A to the eye
        Eb = np.array([0, 0, ze])
        c = np.linalg.norm(Eb - A)
        extra = max(L - c, 0)
        u = np.linspace(0, 1, 90)
        H = 2 / np.pi * np.sqrt(extra * c * (1 + extra / (3 * c)))
        w = sm((ze - ZT - .5) / 16)
        d = lerp(np.array([0, -.25, .95]), np.array([.75, -.35, .35]), w)
        P = A + (Eb - A) * u[:, None] + d / np.linalg.norm(d) * (H * np.sin(np.pi * u) ** 1.0)[:, None]
        P[:, 2] = np.maximum(P[:, 2], ZT)
        return P
    top = max(L - (ZT - ze), 9.0)                 # thread left on top of the cloth
    ex = top - 9.0
    u = np.linspace(0, 1, 60)
    H = 2 / np.pi * np.sqrt(max(ex, 0) * 9 * (1 + ex / 27))
    P = np.stack([9 * (1 - u), -.1 + 0 * u - .25 * H * np.sin(np.pi * u), ZT + H * np.sin(np.pi * u) * .95], 1)
    k = m.smooth(np.vstack([P, m.resample(np.array([[0, 0, ZT - .3], [0, 0, ze]]), 50)]), 4)
    return k


def slip_path(u, eye, tip):
    """Shot 8: loop let go with nothing inside it. u 0..1 hangs free and shrinks to the plate, 1..2 up through plate and cloth. Same nodes as machine.free_loop."""
    beta = m.hook_phi(m.T_REL1) + 4
    a = m.resample(m.free_loop(0.0, eye, 0.0, beta), 140)
    # without a case behind it the back leg springs straight to the front one
    b = m.resample(m.free_loop(2.0, eye, 0.0, beta, (-2.2, .5, -13.0)), 140)
    c = m.resample(m.free_loop(3.0, eye, 0.0, beta), 140)
    d = m.resample(np.array([[0, .1, m.ZT], [.05, .1, m.ZT + .02], [.1, .05, m.ZT]]), 140)
    if u < .55: Q = lerp(a, b, sm(u / .55))
    elif u < 1.2: Q = lerp(b, c, sm((u - .55) / .65))
    else: Q = lerp(c, d, sm((u - 1.2) / .8))
    return Q


ZE0 = 30.5                                         # eye height of the tail-eye needle
ZS = np.linspace(ZE0, m.EYE_H, 34)


def tail_thread(eye, front_y, top):
    """thread coming down the front of the needle, through the hole, hanging behind it (shot 4)"""
    ze = eye[2]
    P = np.array([(1.0, -4.0, top), (.6, front_y - .5, ze + 9), (0, front_y, ze + 5), (0, front_y, ze + 1.0), (0, -.25, ze + .1), (0, .45, ze - .3), (0, .95, ze - 2.0), (.3, 1.3, ze - 7), (1.2, 1.6, ze - 16), (3.0, 1.8, ze - 30)])
    return m.smooth(m.resample(P, 220), 5)


# ---------------------------------------------------------------- the shots
# Shots 17 and 18 follow the sound's shaft angle exactly (audio/rhythm.json).
_r = json.load(open(os.path.join(HERE, "..", "audio", "rhythm.json")))
RF, RT = np.array(_r["frames"], float), np.array(_r["theta"], float)
assert int(RF[-1]) == FRAMES, "rhythm.json and beats.json do not belong together"


def payoff_theta(f):
    if f < RF[0]: return RT[0] + (f - RF[0]) * (RT[1] - RT[0])
    if f > RF[-1]: return RT[-1] + open_theta((f - RF[-1]) / FPS)
    return float(np.interp(f, RF, RT))


def open_theta(t):                                 # starts at top with the speed shot 18 ends with; slows so the needle goes down on "down", up on "back up"
    from scipy.interpolate import CubicHermiteSpline
    v0 = (RT[-1] - RT[-2]) * FPS
    k = [(0, 0, v0), (1.12, 360, 225), (1.92, 540, 195), (3.0, 720, 150), (5.2, 1050, 150)]
    a = np.array(k, float)
    return float(CubicHermiteSpline(a[:, 0], a[:, 1], a[:, 2])(t))


N0 = 4                                             # stitches sewn before the loop point


PRE = 62                                           # stitches already in the cloth in the whole-machine shots: the seam runs over the bed edge and out of frame


def full_machine(P, th, o, r=.42, r_up=.62, seg=8):
    o = dict(o, pre=PRE)
    S = m.state(th, "full", **o)
    needle(P, S, fat=1.8); head(P, S); thread_guides(P); hook(P, S); bobbin(P, S, a=.09); dogs(P, S, front=False, link="full")
    lower(P, S); main_shaft(P, S)
    for q in ("bearing_a", "bearing_b", "bushing", "foot"): P.add(q)
    for k, d in P.o.items():                        # only the big still shapes cast shadows: one clean edge on the cloth, no flicker
        if k not in ("handwheel", "foot", "bushing"): d["nosh"] = 1
    P.add("casing"); P.add("bed"); plate(P); P.add("table", Mt(p=(0, 0, -47.2)))
    cloth(P, S, holes=holes_for(S, th, "full", o), edge=62, depth=80)
    T, i = red(P, th, "full", r=r, r_up=r_up, seg=seg, fat=1.8, nosh=1, bed=62, **o)
    blue(P, T, r=r * .9, seg=seg, bed=62)
    return S


def opening(P, th, t):                             # t = seconds from the loop point: shot 18 is the negative side of the same camera move
    """Whole machine at the loop point (frame 0), sewing end close from 1.2 s on; shot 18 goes the other way."""
    S = full_machine(P, 360 * N0 + th, dict(nmax=9), r=.45, r_up=.7, seg=10)
    u = t / 4.8
    w = 1 - sm(t / 1.2) if t >= 0 else sm((t + 2.42) / 1.25)                    # 1 = whole machine
    # close: sewing end, bobbin over a quarter of the frame. wide: spool beside the headline, arm below it
    near = np.array([6, 30, 45 + 7 * sm((t - 2.9) / 1.7), 35 - 3 * u, -10 + .6 * u, (127 - 4 * u + 13 * sm((t - 2.9) / 1.7)) * np.tan(np.radians(44)), 88, 566, 540])
    far = np.array([0, 80, 72, 48 - 3 * u, 10 + .5 * u, (505 - 20 * u) * np.tan(np.radians(23)), 46, 922, 492])
    x, y, z, az, el, size_, fov, cy, cx = near + (far - near) * w
    cam_at(P, (x, y, z), az, el, size_ / np.tan(np.radians(fov / 2)), fov, cy, cx)
    # only while the headline stands in front of the close view: a gentle darkening right behind it
    fade = sm((t - .35) / .8) * (1 - sm((t - 2.85) / .6)) if t > 0 else 0.0
    return light(lerp(30, 42, w), lerp(6, 10, w), (0, lerp(20, 70, w), lerp(20, 30, w)), lerp(150, 235, w), ao=lerp(9, 13, w), keyC=3.0, env=(2.8, 2.6, 1.6, 1.4), bg=1.25, fill=.24, shR=5, fade=.86 * fade)


def s1(P, t, D): return opening(P, open_theta(t), t)
def s18(P, t, D): return opening(P, payoff_theta(CUTS[17] + t * FPS) - RT[-1], t - D)


def s2(P, t, D):
    ze = curve(t, (0, 44), (.35, 43), (1.45, 4), (2.0, -14), (2.75, -24.3), (3.7, -26.6))      # height of the hole
    zt = ze - 32.8
    P.add("hand_needle", Mt(p=(0, 0, zt)))
    L = 9 + (m.C1 + .2) + 25.8
    Q = hand_path(ze, L)
    P.tube("red", Q, .26, "red", seg=12, yarn=1.0)
    st = np.array([[9, -.1, 2.7], [9.0, .05, 2.2], [9.0, .1, .7], [9.3, .1, .28], [13.7, .1, .28], [14, .1, .7], [14, .05, 2.2], [14.3, -.1, 2.7], [19, -.1, 2.7], [19.3, 0, 2.2], [19.3, .1, .7], [19.6, .1, .28], [23.7, .1, .28], [24, .1, .7], [24, .05, 2.4], [24.3, -.1, 2.7], [40, -.1, 2.7]])
    P.tube("red_old", m.smooth(m.resample(st, 260), 3), .26, "red", seg=12, yarn=1.0)
    cloth(P, None, dx=0, holes=[[0, .72 if zt < 2.5 else 0.0], [9.05, .34], [13.9, .34], [19.2, .34], [24, .34]])
    u = t / D
    cam(P, (3.5, 0, 2.5 - 11 * sm((t - .9) / 1.6)), 11 + 20 * u, 8 - 8 * u, 48 - 9 * u, fov=24)
    return light(18, 6, (3, 0, 0), 48, ao=3)


def s3(P, t, D):
    th = curve(t, (0, -44), (.45, -14), (.9, 24), (2.05, 158), (2.45, 180), (2.75, 196), (D + .2, 352))
    S = m.state(th, "tail_eye")
    g = arrive(t, .55, .3)
    needle(P, S, part="needle_tail", tail=True, clamp_glow=g, bar_dz=22 * (1 - ease_out((t - .05) / .75)))
    info = {}
    T = m.threads(th, "tail_eye")
    eye = S["eye"]
    # thread: from high left, through the hole at the back end, slack down to the cloth where it is held
    ZT = m.C1 + .22
    P0 = np.array([(11, -7, eye[2] + 17), (4, -4.0, eye[2] + 4.5), (0, -1.3, eye[2] + .2), (0, 0, eye[2]), (0, 1.3, eye[2] - .5), (2.0, 1.2, lerp(eye[2], ZT, .45)), (4.6, .3, lerp(eye[2], ZT, .85)), (7, -.1, ZT), (12, -.1, ZT), (40, -.4, ZT)])
    from scipy.interpolate import PchipInterpolator
    q = np.linspace(0, len(P0) - 1, 260); Q = np.stack([PchipInterpolator(np.arange(len(P0)), P0[:, i])(q) for i in range(3)], 1); Q[:, 2] = np.maximum(Q[:, 2], ZT)
    P.tube("red", m.smooth(Q, 4), .24, "red", seg=12, yarn=1.1)
    cloth(P, S, dx=0, holes=[[0, .60 if S["needle_z"] < 2.5 else .42 if t > 2 else 0.]])
    u = t / D
    dn = 1 - (S['needle_z'] + 17) / 30.7
    cam(P, (1.0, 0, 19 - 13.5 * dn), -30 + 10 * u, -9 - 3 * u, 55 - 6 * u, fov=26)
    return light(-26, -10, (2, 0, 8), 50, ao=3, key=(-.7, .9, .55), sky=1.35)


def s4(P, t, D):
    th = 372 + 5 * t
    S = m.state(th, "no_hook")
    k = sm((t + .02) / 1.36)
    i = int(round(k * 33)); ze = ZS[i]
    g = 1 - .75 * sm((t - 1.45) / .4)
    needle(P, S, part=f"morph{i:02d}", tail=True, eye=[0, 0, float(ze), float(g)])
    eye = np.array([0, 0, S["needle_z"] + ze])
    cloth(P, S, dx=0, holes=[[0, .45]])
    zc = S["needle_z"] + lerp(ZE0 - 3, m.EYE_H + 1.0, sm((t - .2) / 1.2))
    cam(P, (0, 0, zc), 26 - 16 * t / D, 4 + 4 * k, 13 - 1.2 * t - 1.0 * k, fov=22)
    return light(24, 4, (0, 0, S["needle_z"] + 15), 34, ao=1.2, bgc=(.5, .58))


def nohook(P, th, r=.18, sc="no_hook", seg=12, scl=1.0, **k):
    S = m.state(th, sc)
    needle(P, S)
    T, i = red(P, th, sc, r=r, seg=seg, **k)
    return S, T


def s5(P, t, D):
    th = curve(t, (0, 138), (.35, 178), (.6, 192), (1.92, 296), (2.7, 350), (D + .1, 384))
    S, T = nohook(P, th, r=.21)
    cloth(P, S, dx=0, holes=holes_for(S, th, "no_hook", {}), depth=26)
    plate(P)
    u = t / D
    cam(P, (.6, 0, -1 + 6.0 * sm((t - .4) / 1.7) + 1.6 * u), 26 - 13 * u, 5 + u, 36 - 4 * u, fov=24)
    return light(22, 5, (0, 0, 2), 34, ao=2.2)


def s6(P, t, D):
    th = curve(t, (0, 172), (.45, 181), (1.4, 187), (4.6, 204.4), (D + .1, 207))
    S, T = nohook(P, th, r=.18, sc="one_stitch", seg=16)
    P.o.pop("bar_lug", None)
    cloth(P, S, dx=0, holes=holes_for(S, th, "one_stitch", {}), depth=24.5)
    plate(P)
    u = t / D
    cam(P, (.1, .55, -6.0 - .5 * sm(t / 4) - .5 * u), 62 + 13 * u, -7, 17.8 - 2.6 * sm(t / 4.5) - 2.6 * u, fov=20)
    return light(66, -7, (0, 0, -6), 20, ao=1.3, key=(-.8, .6, .8), sky=1.5, fill=.5, soft=.07)


def s7(P, t, D):
    th = curve(t, (0, 178), (.5, 190), (1.25, 206), (D + .1, 241))
    S, T = nohook(P, th, r=.19, sc="one_stitch", seg=14)
    P.o.pop("bar_lug", None)
    hook(P, S, glow=arrive(t, .45, .4, 1.0), off=(0, 9 * (1 - ease_out(t / .6)), 0))
    cloth(P, S, dx=0, holes=holes_for(S, th, "one_stitch", {}), depth=24.5)
    plate(P)
    u = t / D
    cam(P, (0, 6.0 - 1.5 * u, -19.0), 44 - 10 * u, -9, 33 - 3 * u, fov=24)
    return light(36, -12, (0, 3, -14), 26, ao=2.0, key=(-.7, .75, .85), sky=1.25, fill=.2)


REL_T = .88                                        # time in shot 8 at which the hook lets go


def s8(P, t, D):
    th = curve(t, (0, 243), (.3, 291), (.5, 301.5), (REL_T, 314), (D - .15, 366), (D + .1, 372))
    S = m.state(th, "one_stitch"); needle(P, S); hook(P, S)
    info = {}
    T = m.threads(th, "one_stitch", info)
    Q = T["top"]
    if th > m.T_REL1:
        u = curve(t, (REL_T, 0), (REL_T + .40, .62), (REL_T + .82, 1.25), (REL_T + 1.15, 2.0))
        eye = S["eye"]
        body = slip_path(u, eye, S["needle_z"])
        up = Q[:info["live"].start]
        ex = m.eye_exit(eye, S["needle_z"])
        x = np.vstack([eye[None], ex, body[body[:, 2] <= max(ex[-1, 2], m.ZT)], T["top"][info["live"].stop - 1][None]])
        Q = np.vstack([up, m.clear_parts(m.smooth(m.resample(x, 260), 3)), m._tail(th, "one_stitch", dict(pre=0, feed_shift=0), m.ZT, 1)])
    Q = clear_needle(Q, np.full(len(Q), .24), S, 1.0, "one_stitch")
    P.tube("red", Q, .24, "red", seg=12, yarn=1.2)
    cloth(P, S, dx=0, holes=[[0, .58 if S["needle_z"] < 2.5 else .55]])
    plate(P)
    u = t / D
    cam(P, (.5, 0, -18.0 + 6 * sm((t - .7) / 1.2)), 12 + 5 * u, 2, 39 - 4 * u, fov=24)
    return light(12, 2, (0, 2, -10), 42, ao=2.6, env=(5.0, 2.8, 1.8, 1.4))


def s9(P, t, D):
    th = curve(t, (0, 18), (D + .1, 78))
    S = m.state(th, "one_stitch"); needle(P, S); hook(P, S)
    k = ease_out(t / .75)
    off = np.array([0, -26 * (1 - k), 7 * (1 - k)])
    g = arrive(t, .55, .45)
    bobbin(P, S, glow=g, off=off, a=.13 + .1 * g, finger_glow=g)
    T, i = red(P, th, "one_stitch", r=.24, seg=12)
    blue(P, T, r=.24, seg=12, reveal=sm((t - .75) / 1.7) if t < 2.6 else 1.0, off=off if t < .75 else (0, 0, 0))
    cloth(P, S, dx=0, holes=[[0, .5]], back=.30)
    plate(P, back=.35)
    u = t / D
    cam(P, (-.5, 2, -17 + 2.5 * u), 33 - 9 * u, 31 - 5 * u, 41 - 4 * u, fov=24)
    return light(33, 30, (0, 0, -16), 36, ao=2.6, key=(-.75, .8, .85))


def way(t, T, *V):
    """camera way-points: T = times, V = one list of values per channel"""
    return [curve(t, *zip(T, v)) for v in V]


def s10(P, t, D):
    # one move: around the case (front) -> in to the finger while the loop slips through its gap -> back to the link
    th = curve(t, (0, 212), (.5, 224), (1.6, 268), (2.3, 289), (3.3, 299.5), (3.75, 305), (4.4, 314.5), (4.75, 322), (5.35, 346), (5.95, 364), (D + .1, 374))
    S = m.state(th, "one_stitch"); needle(P, S); hook(P, S)
    # the case is only held by the finger in its notch: the hook's drag leans it on the finger, then it rocks free inside that play and the thread goes through the gap
    wob = curve(t, (0, 3.5), (2.05, 3.5), (2.5, -.9), (2.85, 3.0), (3.2, -.6), (3.5, 1.6), (3.8, -1.0), (4.5, -.8), (5.2, 1.2), (D, .6))
    bobbin(P, S, a=.11, wob=wob)
    T, i = red(P, th, "one_stitch", r=.27, seg=14, xray=.6)
    blue(P, T, r=.25, seg=12, wob=wob)
    cloth(P, S, dx=0, holes=holes_for(S, th, "one_stitch", {}))
    plate(P)
    k = [0, 1.2, 2.55, 4.5, 6.0, D + .1]
    x, y, z, az, el, w = way(t, k, [0, -.2, -2.6, -2.8, -2.6, -2.6], [3, 2.6, .8, .8, .2, 0], [-18.4, -18.2, -12.0, -11.8, -7.4, -6.6], [20, 26, 57, 60, 36, 30], [8, 9, 21, 22, 6, 4], [33, 32, 12.5, 11.8, 15.5, 14])
    cam(P, (x, y, z), az, el, w, fov=24, cy=800)
    return light(28, 10, (0, 1, -15), 30, ao=2.2, xbox=[[-14, .8, -36], [14, 12, -2.5]], key=(-.7, .8, .95), fill=.22)


def frame_parts(P, dim=.8, casing=True):
    if casing: P.add("casing", dim=dim)
    P.add("bed", dim=dim)


def slack_above(e, grow, sway):
    """the one loose thread above the cloth: from the needle's eye (or its hole while the eye is below) over in one loose round bight that stands off the cloth, back to the hole. e = eye position."""
    from scipy.interpolate import CubicSpline
    ZT = m.ZT + .14
    top = np.array([e[0], .0, max(e[2], ZT)]); h = top[2] - ZT; g = grow * (1 - .30 * min(h / 25, 1))
    P = [top]
    w = .35 * sway
    P += [np.array(q) * [g, 1, 1] for q in ((-3.0, 1.0, ZT + 2.0 + .05 * h), (-6.6, 1.7, ZT + 4.0 + w), (-10.9 - w, 1.9, ZT + 4.5 + w), (-14.0 - w, 1.6, ZT + 2.7), (-13.2 - w, 1.2, ZT + .5), (-9.4, 1.0, ZT), (-5.4, .8, ZT), (-2.2, .4, ZT + .25))] + [np.array([-.35, -.05, ZT - .1])]
    P = np.array(P); u = np.r_[0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(P, axis=0), axis=1)))]
    Q = CubicSpline(u, P)(np.linspace(0, u[-1], 200))
    q = np.sin(np.pi * np.clip(np.linspace(0, 1, 200) / .22, 0, 1)) * min(h / 8, 1); Q[:, 1] -= .9 * q; Q[:, 2] -= .10 * h * q      # belly of the hanging part
    Q[:, 2] = np.where(Q[:, 1] > .1, np.maximum(Q[:, 2], ZT), Q[:, 2])
    lie = (Q[:, 2] < ZT) & (Q[:, 1] > -.12)                                       # in front of the cut face, not in it
    Q[lie, 1] = -.12
    R = m.smooth(Q, 45)                                                           # thread bends in curves, never in corners
    lie = (R[:, 2] < ZT) & (R[:, 1] > -.12); R[lie, 1] = -.12
    R[:, 2] = np.where(R[:, 1] > .1, np.maximum(R[:, 2], ZT), R[:, 2])
    return R


def big_loop(q, sway=0.0, n=170):
    """The one loose loop under the cloth, linked round the blue thread. q = 1: hanging wide open in front of the case; it shrinks towards its hole;
    q < .3: the model's own last steps (over the hole edge, up into the middle of the cloth)."""
    from scipy.interpolate import CubicSpline
    eye = np.array([0, 0, 40.])
    if q <= .3: return m.resample(m.free_loop(lerp(m.SEAT, 3.0, q / .3), eye, 0.0, 230.0), n)
    mid = np.array([(-.35, -.42, -2.4), (-2.3, -1.3, -4.8), (-5.3, -2.6, -8.7), (-6.7, -3.4, -13.2), (-9.2, -3.8, -18.4), (-13.0, -3.6, -20.4), (-16.0, -3.0, -16.8), (-14.6, -2.2, -11.0), (-9.4, -1.1, -6.6), (-3.8, .3, -3.9), (-.5, .45, -2.3)])
    mid[:, 0] += sway * np.clip((-3 - mid[:, 2]) / 12, 0, 1.3); mid[:, 2] += .35 * sway * np.clip((-3 - mid[:, 0]) / 10, 0, 1)
    c = CubicSpline(m.arc(mid), mid)(np.linspace(0, m.arc(mid)[-1], 120))
    P = np.vstack([[(-.2, -.1, m.ZT), (-.2, -.13, .4), (-.15, -.38, m.PLATE_B)], c, [(-.1, .45, m.PLATE_B - .1), (0, .32, .12), (.2, .1, .5), (.2, .1, m.ZT)]])
    return m.clear_parts(lerp(m.resample(m.free_loop(3.0, eye, 0.0, 230.0), n), m.resample(P, n), sm((q - .3) / .7) ** .8))


def s11(P, t, D):
    # needle near its top, the finished loop simply hangs there far too big; one arc of slack lies on the cloth
    th = 374 + 7 * t
    S = m.state(th, "one_stitch"); needle(P, S); hook(P, S); bobbin(P, S, a=.13); head(P, S, lever=False); thread_guides(P, spool=False)
    P.o.pop("bar_lug", None)
    T, i = red(P, th, "one_stitch", r=.29, r_up=.5, seg=12, draw=False)
    Q, rad, L = i["Q"], i["rad"], i["live"]
    drop = 1 + .10 * np.exp(-t * 2.2) * np.sin(7 * t) if t > .55 else lerp(.42, 1.0, sm(t / .55))
    W = slack_above(S["eye"], lerp(.55, 1.0, sm(t / .8)), .7 * np.sin(1.7 * t))
    loop = big_loop(min(drop, 1.0), 1.1 * np.exp(-.5 * t) * np.sin(3.4 * t) + .35 * np.sin(1.4 * t))
    tail = T["top"][-m.NTAIL:]
    Q = np.vstack([Q[:L.start], W, loop, tail]); rad = np.r_[rad[:L.start], np.full(len(Q) - L.start, .29)]
    P.tube("red", Q, rad, "red", seg=12, yarn=1.0)
    blue(P, T, r=.25, seg=12)
    cloth(P, S, dx=0, holes=[[0, .5]], edge=62, depth=60); plate(P)
    P.add("bushing"); P.add("bed")
    u = t / D
    cam(P, (-5.6, 0, -6.6 + .5 * u), 13 + 13 * u, 7 + 5 * u, 37 - 3 * u, fov=26, cy=800)
    return light(20, 9, (-3, 2, -6), 50, ao=3.2, fill=.24)


def s12(P, t, D):
    # one continuous pull: the lever snaps up (whoosh), first takes the slack above, keeps rising while the camera follows the thread down, and draws the big loop into the cloth
    th = curve(t, (0, 306), (.86, 319), (1.2, 353), (1.66, 361), (1.96, 374), (2.33, 399), (D + .1, 412))
    o = dict(nmax=2)
    S = m.state(th, "no_feed", **o); needle(P, S); hook(P, S); bobbin(P, S, a=.13); head(P, S, glow=arrive(t, .5, .75, .9)); thread_guides(P, spool=False)
    P.o.pop("bar_lug", None)
    main_shaft(P, S, wheel=False)
    v = sm((t - .97) / .82)
    r = lerp(.42, .27, v)
    T, i = red(P, th, "no_feed", r=r, r_up=lerp(.8, .5, v), seg=12, draw=False, **o)
    Q, rad, L = i["Q"], i["rad"], i["live"]
    q = curve(t, (0, 1), (1.7, 1), (1.8, .93), (2.1, .45), (2.2, .28), (2.35, .0), (D, 0))
    eye = S["eye"]; hang = m.with_exit(eye, S["needle_z"], big_loop(q, .5 * np.sin(2.2 * t) * q))
    Q = np.vstack([Q[:L.start], hang, T["top"][-m.NTAIL:]])
    Q = clear_needle(Q, np.r_[rad[:L.start], np.full(len(Q) - L.start, r)], S, 1.0, "no_feed")
    P.tube("red", Q, np.r_[rad[:L.start], np.full(len(Q) - L.start, r)], "red", seg=12, yarn=.3 / r)
    blue(P, T, r=lerp(.36, .24, v), seg=12)
    cloth(P, S, dx=0, holes=holes_for(S, th, "no_feed", o), edge=62, depth=60); plate(P)
    for k in ("bushing", "bearing_a", "casing", "bed"): P.add(k)
    z = sm((t - 1.76) / .7)
    cam(P, (lerp(6, lerp(-5.0, -1.2, z), v), 0, lerp(116, lerp(-7.0, -2.6, z), v)), lerp(-26, 14, v) + 3 * t, lerp(-9, 6, v), lerp(98 - 3 * t, lerp(36, 21, z), v) - 1.6 * max(t - 2.3, 0), fov=30, cy=790)
    return light(lerp(-24, 14, v), lerp(-9, 5, v), (0, 4, lerp(112, -4, v)), lerp(88, 40, v), ao=lerp(6, 2.4, v), fill=.22, key=(-.8, .75, lerp(.5, .85, v)), keyC=lerp(1.7, 2.6, v), env=[lerp(a, b, v) for a, b in zip((.85, 1.3, 1.1, .7), (2.6, 2.4, 1.5, 1.2))])


def s13(P, t, D):
    th = 360 * 4 + 20 + 445 * t
    o = dict(nmax=8)
    S = m.state(th, "no_feed", **o); needle(P, S)
    T, i = red(P, th, "no_feed", r=.23, seg=12, **o)
    cloth(P, S, dx=0, holes=[[0, .8]], front=1.0)
    u = t / D
    cam(P, (0, 0, 3.6), 24 + 10 * u, 36 - 4 * u, 13 - 3 * u, fov=24)
    return light(30, 42, (0, 0, 3), 24, ao=1.8, key=(-.9, .55, .55))


def s14(P, t, D):
    th = 360 * 2 + curve(t, (0, 262), (D + .1, 262 + 545))
    o = dict(nmax=6)
    S = m.state(th, "full", **o); needle(P, S)
    dogs(P, S, link=True, glow=arrive(t, .5, .75, 1.2))
    T, i = red(P, th, "full", r=.2, seg=12, **o); blue(P, T, r=.2, seg=12)
    hook(P, S); bobbin(P, S, a=.12)
    cloth(P, S, holes=holes_for(S, th, "full", o)); plate(P, front=.0)
    u = t / D
    cam(P, (3.0, 0, -.2), 30 - 9 * u, -5 + 0 * u, 27.5 - 2 * u, fov=24)
    return light(28, -5, (3, 0, 0), 28, ao=1.8, key=(-.6, .85, .8), sky=1.2, fill=.22)


def s15(P, t, D):
    th = 360 + curve(t, (0, 62), (.4, 104), (.85, 166), (1.5, 236), (2.05, 251), (D + .1, 263)      # the bow is reached on "bends" and held; the needle is still in the cloth at the cut
                     )
    o = dict(nmax=3)
    S = m.state(th, "bad_timing", **o); needle(P, S)
    dogs(P, S, link=True); hook(P, S); bobbin(P, S, a=.12)
    g = sm(abs(S['needle_bend']) / .5)               # where the needle would be if it were straight
    if g > .01: P.add('needle', Mt(p=(0, 0, S['needle_z'])), key='needle_straight', mat='outline', a=.55 * g, order=15)
    T, i = red(P, th, "bad_timing", r=.2, seg=12, **o); blue(P, T, r=.2, seg=12)
    H = holes_for(S, th, "bad_timing", o)
    cloth(P, S, holes=H); plate(P)
    u = t / D
    cam(P, (.6, 0, 5.2 - 1.2 * u), 2 + 7 * u, 7, 14.8 - 3.0 * u, fov=24)
    return light(4, 8, (0, 0, 5), 34, ao=2.2)


def s16(P, t, D):
    # turns once while the camera comes round, then two slow stitches in close-up: cloth steps only with the needle up
    th = 360 * 3 + curve(t, (0, 20), (.8, 60), (1.9, 330), (2.5, 480), (3.1, 640), (3.55, 760), (4.0, 900), (D + .1, 1010))
    o = dict(nmax=9)
    S = m.state(th, "full", **o)
    k = ease_out((t - .05) / .95)
    g = arrive(t, .35, .55, .75)                      # steel again before the shaft leaves the frame
    needle(P, S); head(P, S); thread_guides(P); hook(P, S); bobbin(P, S, a=.12); dogs(P, S, link="full"); lower(P, S); P.add("bed", mat="ghost", a=lerp(.34, .13, sm((t - 1.2) / 1.6)), order=19)
    main_shaft(P, S, glow=g, off=150 * (1 - k))
    for q in ("bearing_a", "bearing_b", "bushing"): P.add(q)
    P.add("casing_full", a=.055, order=20)
    P.add("table", Mt(p=(0, 0, -47.2)))
    plate(P)
    cloth(P, S, holes=holes_for(S, th, "full", o), depth=46, edge=62, len=116)
    v = sm((t - 1.15) / 1.6)
    T, i = red(P, th, "full", r=lerp(.5, .3, v), r_up=lerp(.8, .55, v), seg=9, **o); blue(P, T, r=lerp(.45, .28, v), seg=9)
    u = t / D
    cam(P, (lerp(8, 2, v), lerp(92, 0, v), lerp(56, 1.5, v)), lerp(70, 34, v) - 5 * u, lerp(21, 7, v), lerp(226, 47, v) - 7 * u, fov=32, cy=lerp(850, 800, v))
    return light(50, 15, (8, lerp(80, 5, v), lerp(35, 5, v)), lerp(190, 70, v), ao=lerp(12, 4, v), keyC=2.8, fill=.24, bg=1.15, sky=1.3)


def s17(P, t, D):
    # whole machine first, then in and round to the sewing end, seam side: lever, needle, teeth, hook and bobbin together
    th = payoff_theta(CUTS[16] + t * FPS) + 360 * 2
    full_machine(P, th, dict(nmax=int((RT[-1] - RT[0]) / 360) + 6), r=.45, r_up=.72, seg=10)
    k = sm((t - .25) / 2.55); u = t / D; e = max(t - 2.8, 0) / (D - 2.8)
    fov = lerp(38, 110, k); dist = (lerp(192, 152.8, k) - 3 * e) / np.tan(np.radians(fov / 2))      # picture scale closes in evenly while the lens widens
    cam_at(P, (lerp(6, 0, k), lerp(88, 0, k), lerp(62, 56, k)), lerp(62, -23, k) - 6 * e, lerp(12, -33.2, k) + .4 * e, dist, fov, lerp(840, 727, k), lerp(560, 540, k))
    return light(lerp(40, -14, k), lerp(12, 4, k), (0, lerp(60, 20, k), 35), lerp(210, 150, k), ao=lerp(12, 9, k), keyC=lerp(3.0, 1.9, k), env=(lerp(2.8, .62, k), lerp(2.4, 2.0, k), 1.5, .8), bg=1.2, fill=.24, shR=5)


SHOTS = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18]


def pose(f):
    n, t, D = shot_of(f)
    P = Pose()
    look = SHOTS[n - 1](P, t, D)
    return look, P.out()


def quality(frame):
    """(how many times the normal number of sub-frame passes, shutter) : more where parts move far within one frame"""
    n, t, D = shot_of(frame)
    if n == 17: return (4 if t > 1.7 else 3), .4        # short shutter: the lever stays readable at 5 stitches a second
    if n == 18:
        w = payoff_theta(frame + 1) - payoff_theta(frame)
        return (3 if w > 24 else 2 if w > 14 or t < 1.5 else 1), .5 - .1 * sm((w - 14) / 30)
    if n == 8 and .1 < t < 1.7: return 3, .5
    if n == 12 and .8 < t < 1.9: return 3, .5
    if n == 1 and t < 1.3: return 2, .5
    return 1, .5


def job(frame, passes=8, shutter=None):
    n, _, _ = shot_of(frame)
    b = CUTS[n]
    q, sh = quality(frame); passes *= q; shutter = shutter or sh
    P = []
    for i in range(passes):
        f = frame + (i + .5) / passes * shutter
        look, p = pose(min(f, b - 1e-4)) if n != 18 else pose18(f)
        P.append(p)
    return dict(look=look, poses=P, reuse=max(2, passes // 6))


def pose18(f):                                     # the last frame's blur may run past the end: same clock as frame 0
    P = Pose(); look = opening(P, payoff_theta(f) - RT[-1], (f - FRAMES) / FPS)
    return look, P.out()
