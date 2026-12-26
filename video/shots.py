"""The film as a function: state(frame) -> everything scene.pose() needs. No memory between frames.

All times come from audio/beats.json through L(n) (line start), E(n) (line end) and W(n, "text") (caption start).
"""
import json
import os
import sys
from functools import lru_cache
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from src import engine as e, scenarios as sc  # noqa: E402

B = json.load(open(os.path.join(HERE, "..", "audio", "beats.json")))
FPS, FRAMES = B["fps"], B["frames"]
S = 0.01
X1 = e.CYL_X[0] * S                       # cylinder 1
LEAD = 0.12                               # cut this long before the voice starts
CANNON, CANNON_C = 38.0, (0.0, 0.0, 1.25)
TUBE_MID = (X1, 0.0, (e.BORE_BOTTOM_Z + e.ROOF_Z) / 2 * S)
FLY_HUB = e.FLYWHEEL_X - (e.CYL_X[3] + 62.0)
FLY_X1 = e.CYL_X[0] + 62.0 + FLY_HUB

L = lambda n: B["beats"][n - 1]["start"]
E = lambda n: B["beats"][n - 1]["end"]


def W(n, text):
    """Start of the caption of line n that begins with text."""
    for c in B["captions"]:
        if L(n) - .05 <= c["start"] < E(n) and c["text"].startswith(text):
            return c["start"]
    raise KeyError((n, text))


def sfx(name, k=0):
    return [x["at"] for x in B["sfx"] if x["sound"].endswith(name)][k]


BANG, THUD, POP, WHOOSH, SWOOSH, LURCH_AT = (sfx(n) for n in ("shot.wav", "thud", "pop", "whoosh", "swoosh", "one.wav"))
SPARK = W(3, "Light it.") + .22
HEAD_END = 2.8

# ---------------------------------------------------------------------- shot table (start times, s)
CUTS = [("hero", 0.0), ("strip", HEAD_END - .12), ("cannon", L(3) - LEAD), ("bang", BANG - .035),
        ("piston", L(5) - LEAD), ("bottom", L(6) - LEAD), ("flywheel", E(6) - .10), ("dud", L(8) - LEAD),
        ("wind_down", W(8, "It's full of") - .02), ("doors", L(9) - LEAD), ("breathe", W(9, "Burnt gas out") - .06),
        ("early", L(10) - LEAD), ("weak", W(10, "and the fire") + .12), ("cam", L(11) - LEAD),
        ("lobe", W(11, "each door") - .05), ("strokes", L(12) - .1), ("belt", L(16) - LEAD),
        ("lurch", L(17) - LEAD), ("lurch2", W(17, "It lurches") - .10), ("four", L(18) - LEAD),
        ("turns", W(18, "As one push") - .05), ("heat", L(19) - LEAD), ("water", L(20) - LEAD),
        ("finale", L(21) - LEAD)]
NAMES = [c[0] for c in CUTS]
T0 = dict(CUTS)
T1 = {n: (CUTS[k + 1][1] if k + 1 < len(CUTS) else FRAMES / FPS) for k, n in enumerate(NAMES)}
CONTINUOUS = {"strip"}                    # flows on from the shot before, no cut


def shot_of(f):
    t = f / FPS + 1e-6
    k = max(i for i, c in enumerate(CUTS) if c[1] <= t)
    return NAMES[k]


def frames_of(name):
    a = [f for f in range(int(T0[name] * FPS) - 2, int(T1[name] * FPS) + 3) if 0 <= f < FRAMES and shot_of(f) == name]
    return a[0], a[-1]


# ------------------------------------------------------------------------- easing
def ss(t, a, b):
    """Smooth 0..1 between a and b (zero speed and acceleration at both ends)."""
    x = np.clip((t - a) / (b - a), 0, 1)
    return float(x * x * x * (x * (6 * x - 15) + 10))


def lerp(a, b, k):
    return tuple(np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k) if np.ndim(a) else a + (b - a) * k


def pulse(t, t0, rise, fall):
    return 0.0 if t < t0 else float(min((t - t0) / rise, 1) * np.exp(-max(t - t0 - rise, 0) / fall))


def camera(t, a, b, t0, t1, ease=False):
    """Move between two camera dicts; a steady drift unless ease."""
    k = ss(t, t0, t1) if ease else float(np.clip((t - t0) / (t1 - t0), 0, 1))
    return {q: lerp(a[q], b.get(q, a[q]), k) for q in a}


def cam(target, az, el, w, lens=60, roll=0.0, sy=-160 / 1080):
    return dict(target=target, az=az, el=el, w=w, lens=lens, roll=roll, sy=sy)


FIRE_WORD = E(21) - .34                   # "fire", the last word of line 21
STAR = 1                                  # index of the cylinder the last shot travels down


# first frames of the last shot, fixed: crank angle and camera (target, az, el, w, lens, sy)
OPEN_TH = [-2002.199999999998, -1995.599999999998, -1988.999999999998]
OPEN_CAM = [(-0.6799956395269352, 0.0, 3.2599184136523447, 39.99807391029288, 12.998782170190498, 1.0599711578865827, 60.000029986015655, -0.09999838074089465),
            (-0.6799492020720272, 0.0, 3.2591254388321067, 39.979294892882564, 12.987152496755478, 1.0597014758852104, 60.000305994245274, -0.099983476165235),
            (-0.679842397429458, 0.0, 3.257486970199004, 39.94033663372195, 12.963676771132947, 1.0591728378861673, 60.00083497390783, -0.09995491101189263)]


@lru_cache(maxsize=1)
def _table():
    """Crank angle of the last shot: speeds per frame summed up. STAR lights on the word "fire"; the engine then turns
    slowly enough to follow that one push down to the crank, and picks up to the opening speed, meeting frame 0."""
    a, b = frames_of("finale")[0], FRAMES - 1
    n0 = a + len(OPEN_TH) - 1
    i = int(round(FIRE_WORD * FPS))
    t = np.arange(n0, b + 1) / FPS
    v0 = OPEN_TH[-1] - OPEN_TH[-2]
    v = np.array([v0 + (SLOW - v0) * ss(x, 55.55, 56.55) + (RATE - SLOW) * ss(x, 58.0, FRAMES / FPS) for x in t])
    one = np.array([ss(x, t[0], t[0] + .5) * (1 - ss(x, 55.5, 56.4)) for x in t])
    two = np.array([ss(x, 58.0, 59.4) * (1 - ss(x, 59.6, FRAMES / FPS)) for x in t])
    area = lambda y, p, q: ((y[1:] + y[:-1]) / 2)[p - n0:q - n0].sum()
    near = lambda x: (x + 360) % 720 - 360
    v = v + one * near(e.FIRE_OFFSET[STAR] - 6 - OPEN_TH[-1] - area(v, n0, i)) / area(one, n0, i)
    v = v + two * near(TH0 - RATE - OPEN_TH[-1] - area(v, n0, b)) / area(two, n0, b)
    th = OPEN_TH[-1] + np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2)])
    th = np.where(np.arange(n0, b + 1) >= RELABEL, th + TH0 - RATE - th[-1], th)      # whole cycles only
    return a, np.concatenate([OPEN_TH[:-1], th])


SLOW = 3.7                                 # deg per film frame while one push is followed
RELABEL = int(56.6 * FPS)                  # from here angles count towards frame 0 (belt and puffs are out of view)
RATE = 12.0                                # deg per film frame at the start and the end
TH0 = 58.0


# ------------------------------------------------------------------- what is on stage
BLOCKS = [f"{n}{i}" for n in ("block", "case") for i in range(4)]
HEADS = [f"{n}{i}" for n in ("head", "lug", "trumpet", "stub", "plug") for i in range(4)]
VALVE = [f"{n}_{w}{i}" for n in ("valve", "bucket", "spring", "guide") for w in ("intake", "exhaust") for i in range(4)]
MOVERS = [f"{n}{i}" for n in ("piston", "rod", "throw") for i in range(4)]
CAMS = [f"cam{i}" for i in range(4)]
FRONT = ["crank_pulley", "cam_pulley", "belt", "roller", "roller_hub"]
WATER = [f"water{k}" for k in range(5)]
FULL = BLOCKS + HEADS + VALVE + MOVERS + CAMS + FRONT + WATER + ["sump", "feet", "flywheel"]
V1 = [n for n in VALVE if n.endswith("0")]
STAND = ["stand", "shells"]
ONE_A = ["tube", "cap", "plug_s", "piston0"]            # bare
ONE_B = ONE_A + ["rod0", "throw0"] + STAND
ONE_C = [n for n in ONE_B if n not in ("cap", "plug_s")] + ["plug0", "flywheel", "head_s", "lug_s", "trumpet0", "stub0"] + V1


def on(names, **kw):
    return {n: dict(kw) for n in names}


def arrive(parts, names, t, lock, dur, vec, off=None, dim=.62, tint=1.0, fade=False):
    """Bring names in along vec, landing at `lock`; everything else dims meanwhile. They are orange (tint) until
    `off`, the end of the caption with their name. fade: they appear while they slide."""
    off = lock + .6 if off is None else off
    if t < lock - dur:
        for n in names:
            parts.pop(n, None)
        return
    u = np.clip((t - lock + dur) / dur, 0, 1)
    k = 1 - (1 - u) ** 2.4                                 # quick in, firm stop
    a = tint * (1 - ss(t, max(lock, off - .34), off))
    d = dim * ss(t, lock - dur, lock - dur + .2) * (1 - ss(t, lock + .1, max(off, lock + .3)))
    for n, p in parts.items():
        if n not in names:
            p["dim"] = max(p.get("dim", 0), d)
    for n in names:
        p = parts.setdefault(n, {})
        p["off"] = tuple(np.add(p.get("off", (0, 0, 0)), np.asarray(vec) * (1 - k)))
        p["arrive"] = a
        p["dim"] = 0.0
        if fade:
            p["alpha"] = ss(u, 0, .55)


# ---------------------------------------------------------------------------- gas
FRESH_C, BURNT_C = (.03, .30, 1.0), (.17, .13, .095)


def gas(theta, i=0, t=0.0, **kw):
    """Look of the gas in a cylinder of the running engine."""
    a = float(e.local_angle(theta, i))
    z0 = float(e.piston_crown_z(theta, i)) + .15
    s = a - 720 if a > 540 else a
    g = dict(z0=z0, z1=e.ROOF_Z - .15, time=t * 1.5 + 3.7 * i, fresh=0.0, burnt=0.0, fire=0.0, front=0.0, glow=0.0, light=0.0)
    if a >= 360:                                         # intake and squeeze
        st = e.gas_state(theta, i)
        g["fresh"] = float(st["fresh"]) * (1.0 + 1.6 * np.clip((a - 560) / 160, 0, 1))
        g["burnt"] = float(st["burnt"]) * .8 * float(a < 545)
    else:
        g["burnt"] = 1.0
    if -20 < s < 175:
        g["front"] = .05 + 1.55 * np.clip((s + 20) / 48, 0, 1) ** 1.3
        g["fire"] = 1 - ss(s, 85, 165)
        g["glow"] = 1.0 - .75 * ss(s, 45, 150)
        flick = 1 + .10 * np.sin(t * 47 + i) + .07 * np.sin(t * 83 + 2 * i)
        g["light"] = 75 * ss(s, -18, 22) * (1 - ss(s, 35, 140)) * flick
        if s < 40:
            g["fresh"] = max(g["fresh"], 2.4)
            g["burnt"] = 0.0
    g.update(kw)
    return g


def sim_gas(theta, share, T, t, i=0):
    """Gas for the one-push scenes, from the scenario's own burn shares and temperature."""
    x = float(share)
    hot = float(np.clip((T - 1000) / 1100, 0, 1))
    lit = x > 1e-4
    return dict(z0=float(e.piston_crown_z(theta, i)) + .15, z1=e.ROOF_Z - .15, time=t * 1.5,
                fresh=0.0 if x > .97 else 2.2, burnt=1.0 if x > .97 else 0.0,
                front=.05 + 1.5 * x ** .4 if lit else 0.0, fire=min(1.0, 1.6 * hot) if lit else 0.0, glow=.35 + .65 * hot, light=85 * hot * min(1, 3 * x))


# --------------------------------------------------------------------- moving puffs
EX = np.array([(0, 229.5), (0, 240), (-5, 250), (-17, 257.5), (-34, 259), (-52, 254), (-68, 246), (-90, 235), (-122, 226), (-160, 222)]) * S
IN = np.array([(118, 314), (104, 304), (94, 297), (78, 288), (62, 280), (32, 265), (14, 256), (4, 248), (0, 238), (0, 231)]) * S


def on_path(P, u):
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    return np.interp(u * s[-1], s, P[:, 0]), np.interp(u * s[-1], s, P[:, 1])


def stream(which, i, theta, strength, col, n=8, turn=130.0, spread=1.0, alpha=.8, size=1.0):
    """Puffs drifting through a port; position depends only on theta."""
    out = []
    if strength <= .01:
        return out
    P, dx = (EX, e.EXHAUST_DX) if which == "exhaust" else (IN, e.INTAKE_DX)
    for k in range(n):
        q = theta / turn + k / n
        u = q % 1.0
        r = np.random.default_rng(100000 + int(np.floor(q)) * 97 + k * 13 + i * 7 + (which == "intake") * 5).random(3) - .5
        y, z = on_path(P, u)
        free = np.clip((u - .55) / .45, 0, 1) if which == "exhaust" else np.clip((.25 - u) / .25, 0, 1)
        j = .05 + .25 * free * spread
        rad = (.085 + .11 * free) * size
        a = alpha * strength * min(1, u / .08) * min(1, (1 - u) / (.35 if which == "exhaust" else .08))
        out.append((e.CYL_X[i] * S + dx * S + r[0] * j, y + r[1] * j, z + r[2] * j, rad * (.8 + .5 * (r[0] + .5)), col, a))
    return out


def breathing(theta, i, n=7, alpha=.55):
    a = float(e.local_angle(theta, i))
    ex = float(e.valve_lift(theta, i, "exhaust")) / e.EXHAUST_LIFT
    inn = float(e.valve_lift(theta, i, "intake")) / e.INTAKE_LIFT
    return (stream("exhaust", i, theta, min(1, ex * 1.6) * (a < 365), BURNT_C, n, alpha=alpha)
            + stream("intake", i, theta, min(1, inn * 1.6) * (a > 355), FRESH_C, n, alpha=alpha))


def running(theta, t, cyls=range(4), n=5, alpha=.45):
    return dict(gas={i: gas(theta, i, t) for i in cyls}, puffs=sum((breathing(theta, i, n, alpha) for i in cyls), []))


# --------------------------------------------------------------------------- shots
LOOP = cam((.05, 0, 1.36), 33, 13, 5.72, sy=108 / 1080)      # low in frame: the headline sits above


def s_hero(t, f):
    th = TH0 + RATE * f
    st = dict(theta=th, parts=on(FULL), cam=camera(t, LOOP, dict(w=5.35, az=31), 0, T1["hero"] + .6, True))
    return st | running(th, t)


def _strip_theta(t):
    """Runs on from the hero shot and coasts to a stop."""
    f0 = frames_of("strip")[0]
    x = max(0.0, t * FPS - f0)
    n = 30.0
    return TH0 + RATE * f0 + (RATE * (x - x * x / (2 * n)) if x < n else RATE * n / 2)


def s_strip(t, f):
    a = T0["strip"]
    th = _strip_theta(t)
    k1 = ss(t, a + .02, a + .68)
    k2 = np.clip((t - a - .74) / .55, 0, 1) ** 2.0
    P = on(FULL)
    first, far = {}, {}
    for n in FULL:
        i = int(n[-1]) if n[-1].isdigit() else None
        side = (0 if i is None else i) * .20
        if n in CAMS:
            v, w = (0, 0, 1.15), (0, 0, 9)
        elif n.startswith(("bucket", "spring", "valve", "guide")):
            v, w = (0, 0, .80), (0, 0, 9)
        elif n.startswith(("head", "lug", "trumpet", "stub", "plug")):
            v, w = (0, 0, .42), (0, 0, 8)
        elif n.startswith(("block", "water")):
            v, w = (side, .0, 0), (9, 0, 1.0)
            if n in ("block0", "water0", "water1"):
                v, w = (0, .55, .0), (0, 5.0, 9.5)
        elif n.startswith("piston"):
            v, w = (0, 0, -1.05), (0, 0, -9)
        elif n.startswith("rod"):
            v, w = (0, 0, -1.25), (0, 0, -9)
        elif n.startswith("throw"):
            v, w = (0, 0, -1.6), (0, 0, -9)
        elif n.startswith("case"):
            v, w = (0, .7, -.7), (0, 3, -9)
        elif n in ("sump", "feet"):
            v, w = (0, 0, -2.2), (0, 0, -9)
        elif n == "flywheel":
            v, w = (.35, 0, -1.3), (10, 0, -1)
        else:
            v, w = (-.45, 0, 0), (-10, 0, 0)
            if n == "cam_pulley":
                v = (-.45, 0, .55)
            if n == "crank_pulley":
                v = (-.45, 0, -.55)
        P[n]["off"] = tuple(np.asarray(v) * k1 + np.asarray(w) * k2)
        if k2 >= 1:
            P.pop(n)
    if t > a + .26:
        P["tube"] = {}
    cl = 1 - np.clip((t - a - 1.12) / .38, 0, 1)           # a plain lid closes the tube
    if cl < 1:
        P["cap"], P["plug_s"] = {"off": (0, 0, 4.5 * cl ** 2)}, {"off": (0, 0, 4.5 * cl ** 2)}
    st = dict(theta=th, parts=P)
    st["gas"] = {i: g | dict(off=P[f"block{i}"]["off"] if i else (0, 0, 0)) for i, g in
                 ((i, gas(th, i, t)) for i in range(4)) if t < a + .12}
    for i, g in st["gas"].items():                        # the gas goes out as the engine opens
        q = 1 - ss(t, a, a + .12)
        g["fresh"] *= q
        g["burnt"] *= q
        g["fire"] *= q
        g["light"] *= q
    st["puffs"] = []
    hero_end = camera(t, LOOP, dict(w=5.35, az=31), 0, T1["hero"] + .6, True)
    wide = cam((.05, 0, 1.0), 30, 11, 7.0, sy=20 / 1080)
    kw = ss(t, a, a + .66)
    c = {q: lerp(hero_end[q], wide[q], kw) for q in wide}
    kt = ss(t, a + .72, T1["strip"])
    close = cam(CANNON_C, 20, 7, 3.3)
    st["cam"] = {q: lerp(c[q], close[q], kt) for q in c}
    tilt = ss(t, a + 1.0, T1["strip"] + .02)
    st["rig"] = _cannon(tilt)
    st["floor"] = 1 - ss(t, a, a + .3)
    return st


def _cannon(k, recoil=0.0):
    """Machine turned so the tube's open end points up and to the right. k = 0 upright, 1 aimed."""
    d = np.radians(CANNON)
    loc = np.subtract(CANNON_C, TUBE_MID) * k - np.array([np.cos(d), 0, np.sin(d)]) * recoil
    return dict(pivot=TUBE_MID, rot=(0, -(90 + CANNON) * k, 0), loc=tuple(loc))


def to_world(rig, p):
    """Machine point to world, for a turn about Y."""
    a = np.radians(rig["rot"][1])
    v = np.subtract(p, rig["pivot"])
    r = np.array([v[0] * np.cos(a) + v[2] * np.sin(a), v[1], -v[0] * np.sin(a) + v[2] * np.cos(a)])
    return r + rig["pivot"] + rig["loc"]


@lru_cache(maxsize=1)
def _shot():
    return sc.shot(upside_down=True)


SHOT_H = 40.0                              # mm of charge behind the plug
PIN = e.PISTON_COMP_H


PLUG = (X1 + 1.5 * S, -17.0 * S, (e.ROOF_Z - 4.5) * S)       # electrode tip of cylinder 1 (see parts.PLUG)


def spark_at(t, times, size=.17, power=26, hold=.13, out=.30):
    """Electric arc at the plug tip for a few frames after each time: (extra puffs, light, arc)."""
    for k, q in enumerate(times):
        a = pulse(t, q, .01, .09)
        if q <= t + 1e-6 < q + hold:
            f = int(round(t * FPS))
            return [], ((PLUG[0], PLUG[1] - .1, PLUG[2]), power * a, (.72, .82, 1.0)), dict(p=PLUG, size=size, width=.0052 * size / .17, seed=f * 7 + k, out=out, halo=.6 * a)
    return [], None, None


def s_cannon(t, f):
    a = T0["cannon"]
    slide = W(3, "a plug,")
    k = 1 - (1 - np.clip((t - slide + .15) / .62, 0, 1)) ** 2.6
    fuel = W(3, "and some fuel")
    fill = ss(t, fuel + .05, fuel + .65)
    crown = e.ROOF_Z - (lerp(330.0, SHOT_H, k))
    P = on(["tube", "cap", "plug_s", "piston0", "cradle"])
    if t < slide - .15:
        P.pop("piston0")
    st = dict(theta=0.0, parts=P, piston_z={0: crown - PIN}, rig=_cannon(1.0), shadow=(0.0, .8, .6))
    x = np.clip((t - SPARK) / (BANG - SPARK), 0, 1)
    g = dict(z0=crown + .15, z1=e.ROOF_Z - .15, fresh=1.7 * fill, burnt=0, time=t * 1.5, front=.05 + .75 * x, fire=float(x > 0),
             glow=1.0, light=45 * x)
    st["gas"] = {0: g} if t > fuel else {}
    q, fl, ar = spark_at(t, [SPARK], size=.26)
    # fuel mist blown in at the closed end
    for j in range(16):
        r = np.random.default_rng(j).random(4)
        u = (t - fuel - .03 * j) / .55
        if 0 < u < 1:
            q.append((X1 + (r[0] - .5) * .6 * (.3 + u), (r[1] - .5) * .5, (e.ROOF_Z - 4 - r[2] * 30 * u) * S, .05 + .09 * u, (.05, .36, 1.1),
                      .7 * np.sin(np.pi * u)))
    st["puffs"], st["flash"], st["arc"] = q, fl, ar
    st["cam"] = camera(t, cam((.02, 0, 1.25), 14, 5, 2.85), cam((-.06, 0, 1.2), 9, 7, 2.5), a, T1["cannon"])
    return st


def _bang_sim(t):
    """Film time -> scenario seconds: 42x slow motion inside the tube, easing to 125x once the plug is out."""
    dt = max(0.0, t - BANG)
    free = dt - BANG_OUT
    return .0022 + min(dt, BANG_OUT) / 42.0 + (0.0 if free <= 0 else free / 125.0 + (1 / 42.0 - 1 / 125.0) * .12 * (1 - np.exp(-free / .12)))


BANG_OUT = (_shot()["t_exit"] - .0022) * 42.0             # film seconds from the bang to the plug leaving


def s_bang(t, f):
    d = _shot()
    ts = _bang_sim(t)
    dt = t - BANG
    exit_film = BANG + BANG_OUT
    X = np.interp(ts, d["t"], d["z"]) if ts < d["t"][-1] else d["z"][-1] + d["v"][-1] * 1e3 * (ts - d["t"][-1])
    rec = .30 * pulse(t, BANG, .07, .16) - .05 * pulse(t, BANG + .35, .1, .15)
    rig = _cannon(1.0, rec)
    P = on(["tube", "cap", "plug_s", "cradle"])
    out = X - (e.ROOF_Z - e.BORE_BOTTOM_Z)
    if X < 1500:
        P["piston0"] = dict(tilt=(0, 6 * np.clip(out / 100, 0, 20), 0))
    st = dict(theta=0.0, parts=P, piston_z={0: e.ROOF_Z - X - PIN}, rig=rig, shadow=(0.0, .8, .6))
    # inside the tube
    tube_end = e.ROOF_Z - e.BORE_BOTTOM_Z
    hot = float(np.exp(-max(0, t - exit_film) / .16))
    smoke = 1.15 * (1 - ss(t, exit_film + .3, T1["bang"] + .2) * .72)
    xb = float(np.interp(ts, d["t"], d["x_burnt"]))
    st["gas"] = {0: dict(z0=e.ROOF_Z - min(X, tube_end) + .15, z1=e.ROOF_Z - .15, fresh=0.0 if xb > .95 else 1.7, burnt=smoke if xb > .95 else 0.0,
                         time=t * 1.3, front=.8 + 5 * xb, fire=hot, glow=.3 + .7 * hot, light=95 * hot)}
    q = []
    mz = to_world(rig, (X1, 0, e.BORE_BOTTOM_Z * S))
    dr = np.array([np.cos(np.radians(CANNON)), 0, np.sin(np.radians(CANNON))])
    u0 = t - exit_film
    bl = ss(t, exit_film - .02, exit_film + .05) * (1 - ss(t, exit_film + .26, exit_film + .56))
    if bl > .01:
        P["blast"] = {}
        st["blast"] = (1.5 * bl, t, float(np.clip((out - 6) / 232, .04, 1.1)))   # its tip stays behind the plug
    for j in range(56):                                   # smoke: first a fast ball, then a lazy trail
        r = np.random.default_rng(300 + j).random(5) - .5
        late = j >= 26
        born = .03 + .004 * j if not late else .12 + .085 * (j - 26)
        u = u0 - born
        if u < 0:
            continue
        life = 1.6 + 1.0 * (r[4] + .5)
        if u > life:
            continue
        push = (2.3 * (.35 + r[3] + .5) if not late else .42) * (1 - np.exp(-u / .30))
        if not late:
            push = min(push, max(0.0, out * S - .55))
        p = mz + dr * push + r[:3] * np.array([1, .7, 1]) * ((.35 + .75 * u) if not late else (.12 + .42 * u)) + np.array([.02, 0, .34]) * u ** 1.25
        c = tuple(np.array(BURNT_C) * 1.15 + np.array([.9, .22, .01]) * np.exp(-u / .10) * (not late))
        q.append((*p, (.20 + .42 * np.sqrt(u)) if not late else (.12 + .30 * np.sqrt(u)), c, (.62 if not late else .42) * min(1, u / .08) * (1 - u / life) ** 1.3, 1))
    st["puffs"] = q
    fl = pulse(t, exit_film, .03, .12)
    if fl > .02:
        st["flash"] = ((X1, -.2, (e.BORE_BOTTOM_Z - 30) * S), 420 * fl, (1.0, .55, .2))
    st["cam"] = camera(t, cam((.42, 0, 1.62), 14, 4, 3.55), cam((.16, 0, 1.42), 20, 6, 3.0), a := T0["bang"], T1["bang"])
    kick = .035 * pulse(t, BANG, .03, .12)
    st["cam"]["roll"] = float(kick * 14 * np.sin(dt * 60))
    return st


@lru_cache(maxsize=2)
def _push(fly):
    return sc.crank_with_flywheel() if fly else sc.crank_no_flywheel()


def _sim(fly, ts):
    d = _push(fly)
    g = lambda k: float(np.interp(ts, d["t"], d[k]))
    return g("theta"), g("x_burnt"), g("T")


FIRE5 = W(5, "Like a leg") + .10
S5_END = .0112                              # scenario time reached when shot "bottom" begins


def s_piston(t, f):
    a = T0["piston"]
    named, turn = W(5, "called a piston"), W(5, "push a crankshaft")
    pist, crank = named + .38, turn + .50
    ts = S5_END * np.clip((t - FIRE5) / (T1["piston"] - FIRE5), 0, 1) ** .82
    th, x, T = _sim(False, ts)
    P = on(ONE_B)
    up = 1 - (1 - np.clip((t - crank + .52) / .52, 0, 1)) ** 2.4
    for n in STAND:
        P[n]["off"] = (0, 0, -4.6 * (1 - up))
    if t < crank - .52:
        for n in STAND:
            P.pop(n)
    arrive(P, ["piston0", "rod0"], t, pist, .50, (0, 0, -4.2), off=turn - .02)
    arrive(P, ["throw0"], t, crank, .52, (0, 0, -4.6), off=W(5, "Like a leg"))
    k = 1 - ss(t, a, a + .72)
    st = dict(theta=th, parts=P, rig=_cannon(k))
    g = sim_gas(th, x, T, t)
    if "piston0" in P:                                     # it traps and squeezes the fuel mix as it comes up the tube
        g["z0"] += 100 * P["piston0"]["off"][2]
        g["fresh"] *= ss(g["z0"], e.BORE_BOTTOM_Z, 185)
        if g["z0"] > e.BORE_BOTTOM_Z:
            st["gas"] = {0: g}
    st.setdefault("gas", {})
    st["puffs"], st["flash"], st["arc"] = spark_at(t, [FIRE5 - .07])
    st["shadow"] = (X1, .55 + .45 * up, .5 + .45 * up)
    c1 = cam((-.10, 0, 1.12), 22, 8, 3.2)
    c2 = cam((X1, 0, .78), 32, 10, 3.05)
    c3 = cam((X1 + .02, 0, .80), 58, 6, 2.85)
    k1, k2 = ss(t, a, a + 1.0), ss(t, crank - .1, FIRE5 + .45)
    c = {q_: lerp(lerp(c1[q_], c2[q_], k1), c3[q_], k2) for q_ in c1}
    c["az"] += 2.0 * (t - a) / (T1["piston"] - a)
    st["cam"] = c
    return st


@lru_cache(maxsize=1)
def _swing():
    """Turning points of the crank in the no-flywheel scenario: carried past the bottom, back, over, still."""
    d = _push(False)
    th = d["theta"]
    k = np.flatnonzero(np.diff(np.sign(np.diff(th[th.argmax() - 1:]))) != 0) + th.argmax()
    ext = [float(th.max())]
    for i in k:
        if abs(th[i] - ext[-1]) > 3:
            ext.append(float(th[i]))
    return ext[:3] + [float(d["end_theta"])]


def _bottom_theta(t):
    """The scenario's turning points with a film-speed clock: each swing eases out and in, so it is seen to slow."""
    a, b = T0["bottom"], T1["bottom"]
    ext = _swing()
    th0 = _sim(False, S5_END)[0]
    v0 = 2 * (ext[0] - th0) / .62                          # comes in fast and runs out of push
    u = (t - a) / .62
    if u < 1:
        return th0 + (ext[0] - th0) * (1 - (1 - max(u, 0)) ** 2)
    knots = [a + .62, a + 1.18, a + 1.56, b + .02]
    for (x0, x1), (p, q) in zip(zip(knots, knots[1:]), zip(ext, ext[1:])):
        if t < x1:
            w = (t - x0) / (x1 - x0)
            return p + (q - p) * (1 - np.cos(np.pi * w)) / 2
    return ext[-1]


def s_bottom(t, f):
    a = T0["bottom"]
    th = _bottom_theta(t)
    st = dict(theta=th, parts=on(ONE_B), gas={0: burnt_gas(th, t)}, puffs=[], shadow=ONE_SHADOW)
    k = 1 - ss(t, a, a + .55)
    st["gas"][0].update(fire=.8 * k, front=9.0, glow=.25 + .35 * k, light=22 * k)
    st["cam"] = camera(t, cam((X1 + .05, 0, .66), 34, 3, 2.95), cam((X1 + .03, 0, .58), 40, 4, 2.6), a, T1["bottom"])
    return st


ONE_SHADOW = (X1 + .1, 1.0, .95)


FLY_GO, FLY_RUN = THUD + .06, THUD + .56               # turned by hand; from here on the scenario carries it
SIM0, SIM_RATE = .024, .157                           # scenario seconds at FLY_RUN, and per film second


def _fly_theta(t):
    """Rest, then over the top with the flywheel, then the scenario's own slowing run."""
    d = _push(True)
    p0, p1 = _swing()[-1], 360 + float(np.interp(SIM0, d["t"], d["theta"]))
    if t < FLY_RUN:
        T = FLY_RUN - FLY_GO
        u = np.clip((t - FLY_GO) / T, 0, 1)
        v1 = float(np.interp(SIM0, d["t"], d["rpm"])) * 6 * SIM_RATE * T
        return p0 + (p1 - p0) * (3 * u**2 - 2 * u**3) + v1 * (u**3 - u**2)
    return 360 + float(np.interp(SIM0 + (t - FLY_RUN) * SIM_RATE, d["t"], d["theta"]))


def s_flywheel(t, f):
    a, b = T0["flywheel"], T1["flywheel"]
    th = _fly_theta(t)
    P = on(ONE_B)
    arrive(P, ["flywheel"], t, THUD, .46, (4.6, 0, 0), off=W(7, "It's heavy"))
    shut = L(7) - .02                                      # all done before "So add a"
    open_ = ss(t, a - .02, a + .17) * (1 - ss(t, shut - .22, shut))      # the lid is lifted by hand
    for n in ("cap", "plug_s"):
        P[n]["off"] = (.04 * open_, .10 * open_, .52 * open_)
    swap = ss(t, a + .16, shut - .12)
    if th < 540:
        g = gas(th + 360, 0, t)
        if t < FLY_GO:
            g.update(fresh=1.0 * swap, burnt=1.25 * (1 - swap))
    else:
        g = burnt_gas(th, t)
    st = dict(theta=th, fly_x=FLY_X1, parts=P, gas={0: g}, shadow=ONE_SHADOW)
    q = []
    for j in range(34):                                    # grey rolls out to the right, blue is drawn in from the left
        r = np.random.default_rng(500 + j).random(5)
        grey = j < 17
        born = a + (.08 + .016 * j if grey else .16 + .015 * (j - 17))
        life = .55 if grey else .30
        u = (t - born) / life
        if not 0 < u < 1:
            continue
        x = (.25 + 1.75 * u ** .75) if grey else (-1.75 + 1.65 * u ** 1.1)
        z = 2.50 + ((.75 * u ** 1.4) if grey else (.30 * (1 - u) ** 1.5 - .05)) + (r[1] - .5) * (.10 + .30 * abs(x) * .6)
        q.append((X1 + x, -.35 + (r[0] - .5) * .5, z, (.20 + .34 * u) if grey else (.34 - .16 * u),
                  tuple(np.array(BURNT_C) * 1.35) if grey else (.045, .40, 1.15), .72 * np.sin(np.pi * u) ** .8))
    st["puffs"] = q
    shake = pulse(t, THUD, .02, .07)
    st["rig"] = dict(loc=(-.035 * shake, 0, .02 * shake * np.sin(t * 90)))
    c1, c2, c3 = cam((X1 + .05, 0, 1.45), 14, 13, 3.2), cam((X1 + .36, 0, .70), 24, 17, 3.65), cam((X1 + .32, 0, .66), 34, 12, 3.3)
    k1, k2 = ss(t, a + .5, THUD - .1), ss(t, THUD, b + .4)
    st["cam"] = {q_: lerp(lerp(c1[q_], c2[q_], k1), c3[q_], k2) for q_ in c1}
    return st


def burnt_gas(th, t, amount=1.25):
    return dict(z0=float(e.piston_crown_z(th)) + .15, z1=e.ROOF_Z - .15, time=t * 1.4, burnt=amount)


DUDS = [L(8) + .40 + .29 * k for k in range(3)]


def _dud_theta(t):
    """Carried up to just before the top, where a real spark comes, then creeping; and on until it dies."""
    a, m, b = T0["dud"], T1["dud"], T1["wind_down"]
    if t < m:
        return _track(t, [(a, 232), (a + .16, 268), (DUDS[0] - .03, 338), (m, 344)])
    u = np.clip((t - m) / (b - m - .15), 0, 1)
    return 344 + 224 * (1 - (1 - u) ** 2.0) - 20 * u * (1 - u) ** 3


def s_dud(t, f):
    a, b = T0["dud"], T1["dud"]
    th = _dud_theta(t)
    q, fl, ar = spark_at(t, DUDS, size=.115, power=40, hold=.14, out=.34)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_B + ["flywheel"]), gas={0: burnt_gas(th, t, 1.25 + 1.6 * ss(th, 260, 338))}, puffs=q, flash=fl, arc=ar, shadow=ONE_SHADOW)
    st["cam"] = camera(t, cam((X1 + .02, 0, 2.12), 9, 3, 1.35), cam((X1 + .02, 0, 2.20), 12, 4, .94), a, b)
    return st


def s_wind_down(t, f):
    a, b = T0["wind_down"], T1["wind_down"]
    th = _dud_theta(t)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_B + ["flywheel"]), gas={0: burnt_gas(th, t, 1.35)}, puffs=[], shadow=ONE_SHADOW)
    st["cam"] = camera(t, cam((X1 + .30, 0, .72), 42, 0, 3.3, lens=36), cam((X1 + .30, 0, .72), 47, 1, 3.5, lens=36), a, b)
    return st


def s_doors(t, f):
    a, b = T0["doors"], T1["doors"]
    th = 212.0 + 6 * (t - a)                             # nearly at rest, bottom of the travel
    P = on(ONE_C + ["cap", "plug_s"])
    lift = np.clip((t - a - .05) / .5, 0, 1) ** 2          # the plain lid goes
    for n in ("cap", "plug_s"):
        P[n]["off"] = (0, .8 * lift, 4.5 * lift)
        if lift >= 1:
            P.pop(n)
    hl = a + .74                                           # a lid with two doors comes
    k = 1 - (1 - np.clip((t - hl + .5) / .5, 0, 1)) ** 2.4
    for n in ("head_s", "lug_s", "trumpet0", "stub0", "plug0"):
        P[n]["off"] = (0, 0, 3.6 * (1 - k))
        if t < hl - .5:
            P.pop(n)
    arrive(P, V1, t, POP, .56, (0, 0, 2.2), off=W(9, "Burnt gas out") - .04)
    st = dict(theta=th, cam_theta=80.0, fly_x=FLY_X1, parts=P, gas={0: burnt_gas(th, t)}, puffs=[])
    st["cam"] = camera(t, cam((X1 + .05, -.1, 2.30), 36, 36, 3.6), cam((X1 + .05, -.05, 2.45), 27, 24, 2.6), a, b, True)
    return st


def _track(t, knots):
    """Monotone smooth curve through (time, angle)."""
    from scipy.interpolate import PchipInterpolator
    k = np.array(knots, float)
    return float(PchipInterpolator(k[:, 0], k[:, 1])(np.clip(t, k[0, 0], k[-1, 0])))


def s_breathe(t, f):
    a, b = T0["breathe"], T1["breathe"]
    m = W(9, "fresh air")
    th = _track(t, [(a, 196), (a + .12, 205), (m + .02, 362), (b - .18, 530), (b, 545)])
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_C))
    g = gas(th, 0, t)
    st["gas"] = {0: g}
    ex = float(e.valve_lift(th, 0, "exhaust")) / e.EXHAUST_LIFT * (th < 368)
    inn = float(e.valve_lift(th, 0, "intake")) / e.INTAKE_LIFT * (th > 356)
    st["puffs"] = (stream("exhaust", 0, th, min(1, 2 * ex), tuple(np.array(BURNT_C) * 1.25), 22, 95, alpha=.95, size=1.25)
                   + stream("intake", 0, th, min(1, 2 * inn), (.04, .33, 1.05), 22, 95, alpha=.95, size=1.1))
    if inn > .05:                                         # spray fanning out under the open valve
        for j in range(18):
            r = np.random.default_rng(j).random(4)
            u = (th / 80 + j / 18) % 1
            z1 = e.ROOF_Z - 12 - u * (e.ROOF_Z - g["z0"] - 16)
            st["puffs"].append(((e.CYL_X[0] + e.INTAKE_DX * (1 - u) + (r[0] - .5) * (24 + 44 * u)) * S, (r[1] - .6) * 60 * S, z1 * S, .06 + .07 * u,
                                (.05, .38, 1.15), .55 * min(1, 2 * inn) * np.sin(np.pi * u)))
    st["cam"] = camera(t, cam((X1 + .16, -.1, 2.12), 24, 14, 2.75), cam((X1 + .04, 0, 2.12), 14, 11, 2.6), a, b)
    return st


EARLY = 30.0                                # deg after the top where the valve wrongly opens


def _early_lift(th):
    return EARLY_LIFT * ss(th, EARLY, EARLY + 19)


EARLY_LIFT = 9.5                            # mm; the crown is already lower than this (check_parts.py)


def _early_theta(t):
    return _track(t, [(T0["early"], 3), (WHOOSH - .02, EARLY), (T1["early"], 55), (T1["weak"] - .55, 122), (T1["weak"], 129)])


def _early_common(t, th):
    P = on(ONE_C + ["jet"])
    lift = _early_lift(th)
    k = ss(lift, .2, 5.0)
    g = gas(th, 0, t)
    leak = ss(t, WHOOSH, T1["weak"] - .15)
    g["front"] = max(g["front"], .2)
    g["fire"] = 1 - ss(leak, .55, 1.0)
    g["glow"] = 1 - .6 * leak
    g["light"] = 70 * (1 - ss(leak, .1, .9))
    g["burnt"] = 1.0 - .4 * leak if th > 40 else 0.0
    P["valve_exhaust0"]["heat"] = ss(t, WHOOSH - .6, WHOOSH - .1) * (1 - .8 * ss(leak, .4, 1))      # an orange rim only
    st = dict(theta=th, fly_x=FLY_X1, parts=P, lift={(0, "exhaust"): lift, (0, "intake"): 0.0}, gas={0: g}, shadow=ONE_SHADOW)
    s = k * (1 - ss(leak, .66, 1.0))
    st["jet"] = (1.55 * s, t, (.14 + .19 * ss(t, WHOOSH, WHOOSH + .30)) if t < T0["weak"] else 1.15 - .45 * ss(leak, .55, 1))
    if s < .01:
        P.pop("jet")
    st["puffs"] = []
    for j in range(16):                                    # smoke rolling off the end of the flame
        q = t / .95 + j / 16
        u = q % 1.0
        r = np.random.default_rng(int(np.floor(q)) * 31 + j).random(3) - .5
        if t - u * .95 > WHOOSH + .10:
            st["puffs"].append(((e.CYL_X[0] + e.EXHAUST_DX) * S + r[0] * (.2 + .4 * u), -1.35 - 1.1 * u + r[1] * .3, 2.33 + .75 * u ** 1.3 + r[2] * .3,
                                .14 + .30 * u, BURNT_C, .42 * np.sin(np.pi * u) ** .8 * (1 - .5 * ss(leak, .9, 1))))
    if s > .02:
        st["flash"] = (((e.CYL_X[0] + e.EXHAUST_DX) * S, -.95, 2.45), 60 * s * (1 + .12 * np.sin(t * 55)), (1.0, .5, .16))
    return st


def s_early(t, f):
    st = _early_common(t, _early_theta(t))
    st["gas"][0]["thin"] = .27                             # look through the fire at the valve
    st.pop("flash", None)
    x = X1 + e.EXHAUST_DX * S
    a, b = cam((x - .16, 0, 2.42), 9, 7, 1.35), cam((x - .05, 0, 2.38), 0, 4, .92)
    c = cam((x - .03, -.10, 2.38), 1, 5, 1.02)
    k1, k2 = ss(t, T0["early"] - .1, WHOOSH - .02), ss(t, WHOOSH, T1["early"] + .15)
    st["cam"] = {q: lerp(lerp(a[q], b[q], k1), c[q], k2) for q in a}
    return st


def s_weak(t, f):
    st = _early_common(t, _early_theta(t))
    st["cam"] = camera(t, cam((X1 + .55, -.35, 1.98), 47, 8, 2.65), cam((X1 + .40, -.20, 1.50), 40, 8, 3.2), T0["weak"], T1["weak"])
    return st


def s_cam(t, f):
    a, b = T0["cam"], T1["cam"]
    lock = W(11, "a camshaft") + .50
    th = 124 + 4 * ss(t, lock + .1, b + .1)
    P = on(ONE_C)
    arrive(P, ["cam0"], t, lock, .56, (0, 0, 2.6), off=W(11, "each door") - .06)
    st = dict(theta=th, fly_x=FLY_X1, parts=P, gas={0: gas(120.0, 0, t, z0=float(e.piston_crown_z(th)) + .15, fire=0, light=0, burnt=1.0)}, puffs=[])
    st["cam"] = camera(t, cam((X1, 0, 2.62), 40, 22, 3.7), cam((X1, 0, 2.85), 34, 26, 2.8), a, b)
    return st


def s_lobe(t, f):
    a, b = T0["lobe"], T1["lobe"]
    th = 128 + (392 - 128) * (t - a) / (b - a)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_C + ["cam0"]), gas={0: gas(th, 0, t)}, puffs=breathing(th, 0, 12, .8))
    if th < 340:
        st["gas"][0].update(fire=0, light=0, burnt=1.0)       # the same burnt gas as before the cut
    x = (e.CYL_X[0] + e.EXHAUST_DX) * S
    st["cam"] = camera(t, cam((x - .06, 0, 3.02), 52, 12, 1.75), cam((x - .10, 0, 3.0), 44, 9, 1.62), a, b)
    return st


ONE_D = ONE_C + ["cam0"] + FRONT


def _strokes_theta(t):
    """One full stroke inside each spoken word, all but standing still between them."""
    k = [(T0["strokes"], 352.0)]
    for n in (12, 13, 14, 15):
        base = 360 + 180 * (n - 12)
        hold = 154 if n == 13 else 176                     # the squeeze waits below the top: the spark belongs to "Burn."
        if n == 14:                                        # a long push: still burning when "Out." begins
            k += [(L(14) - .02, base - 22), (L(15) - .04, base + 126)]
            continue
        if n == 15:
            k += [(L(15) + .02, base - 46), (E(15) + .11, base + 176)]
            continue
        k += [(L(n) - .02, base + 3), (min(E(n) + .10, L(n) + .62), base + hold)]
    return _track(t, k + [(T1["strokes"], 1080.0)])


def s_strokes(t, f):
    th = _strokes_theta(t)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_C + ["cam0"]), gas={0: gas(th, 0, t)}, puffs=breathing(th, 0, 22, .95), shadow=ONE_SHADOW)
    if 740 < th < 1000:                                    # bright until "Out.", brown from there
        g, s = st["gas"][0], th - 720
        k = ss(t, L(15) - .01, L(15) + .20)
        g.update(fire=1 - k, front=9.0 if s > 60 else g["front"], glow=(1 - .22 * ss(s, 45, 130)) * (1 - .5 * k), light=max(g["light"], 45 * (1 - k)))
    st["cam"] = camera(t, cam((X1 + .08, 0, 2.12), 21, 9, 2.75), cam((X1 + .05, 0, 2.12), 15, 8, 2.55), T0["strokes"], T1["strokes"])
    return st


BELT_ON = W(16, "so a belt") + .20          # locked as the word "belt" is said


def s_belt(t, f):
    """The crank never stops. The cam wheel waits, mark up, until the belt is on; then two turns make one."""
    a, b = T0["belt"], T1["belt"]
    th = 1080 + 720 * (t - BELT_ON) / (b - .03 - BELT_ON)
    held = max(th, 1080.0)                                 # cam and belt angle: still until the belt locks
    P = on(ONE_D)
    arrive(P, ["belt", "roller", "roller_hub"], t, BELT_ON, .34, (-1.5, 0, 0), off=W(16, "runs the"), dim=0, fade=True)
    for n in ("roller", "roller_hub"):
        if n in P:
            P[n]["arrive"] = 0.0
    for n in P:                                            # keep the eye on the wheels
        if n not in FRONT:
            P[n]["dim"] = .45 * ss(t, a - .2, a + .2)
    g = gas(th if th >= 1080 else th + 360, 0, t)
    g["light"] *= .6
    st = dict(theta=th, cam_theta=held, belt_theta=held, belt_plain=True, fly_x=FLY_X1, parts=P, gas={0: g}, front=1.0,
              puffs=breathing(th, 0, 10, .5) if th >= 1080 else [])
    st["cam"] = camera(t, cam((-2.05, .46, 1.75), 63, 8, 4.3, sy=-185 / 1080), cam((-2.15, .56, 1.87), 71, 4, 4.1, sy=-185 / 1080), a, b)
    return st


# ------------------------------------------------------------------ one-cylinder lurch
LURCH_CYCLE = 1.86                          # film seconds from one fire to the next


@lru_cache(maxsize=1)
def _lurch_curve():
    """Share of the cycle -> crank angle. Leaps on the burn, then sags to all but a standstill: the shape of
    scenarios.one_cylinder_run at very low speed, drawn stronger so that it reads on a phone."""
    u = np.linspace(0, 1, 2001)
    v = (1 - np.exp(-u / .016)) * np.exp(-u / .36) + .02
    v = v * (1 - .97 * np.array([ss(x, .60, .86) for x in u]))
    v[:20] = np.maximum(v[:20], v[-1])
    c = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2)])
    return u, 720 * c / c[-1]


BASE = np.array([(x, y) for x in (-.84, 1.16) for y in (-.92, 1.04)])      # corners of the stand's foot, from X1


def _lurch_state(t):
    q = (t - LURCH_AT) / LURCH_CYCLE
    n = np.floor(q)
    th = 720 * n + float(np.interp(q - n, *_lurch_curve())) - 14 + 1440
    kick = hop = 0.0
    for k in (n - 1, n):                                   # each fire kicks the whole stand
        d = t - LURCH_AT - k * LURCH_CYCLE - .04
        if d > 0:
            kick += np.exp(-d / .36) * np.sin(2 * np.pi * d / .50) * (1 - np.exp(-d / .02))
            hop += max(0.0, np.sin(np.pi * d / .26)) * (d < .26) + .35 * max(0.0, np.sin(np.pi * (d - .26) / .18)) * (.26 < d < .44)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_D), gas={0: gas(th, 0, t)}, puffs=breathing(th, 0, 14, .85), shadow=ONE_SHADOW)
    rx, ry = 6.5 * kick, 8.5 * kick                        # tips on the edge of its foot, then on the other
    low = min(-x * np.sin(np.radians(ry)) + y * np.sin(np.radians(rx)) for x, y in BASE)
    st["rig"] = dict(pivot=(X1, 0, -1.64), rot=(rx, ry, 0), loc=(.10 * kick, 0, -low + .17 * hop))
    return st


def s_lurch(t, f):
    st = _lurch_state(t)
    st["cam"] = camera(t, cam((X1 + .16, 0, 1.20), 42, 2, 3.75, sy=0.0), cam((X1 + .16, 0, 1.20), 43, 2, 3.7, sy=0.0), T0["lurch"], T1["lurch"])
    return st


def s_lurch2(t, f):
    st = _lurch_state(t)
    st["cam"] = camera(t, cam((X1 + .16, 0, 1.30), 24, 25, 3.25, sy=-60 / 1080), cam((X1 + .16, 0, 1.30), 23, 25, 3.2, sy=-60 / 1080), T0["lurch2"], T1["lurch2"])
    return st


# ---------------------------------------------------------------------- four cylinders
NOWATER = [n for n in FULL if n not in WATER]


def _four_theta(t):
    """Slow while the cylinders join, then steady."""
    a, m = T0["four"], T0["turns"] - .25
    v0, v1 = 60.0, RATE * FPS
    u = np.clip(t - a, 0, m - a)
    return 300 + v0 * (t - a) + (v1 - v0) * ((u - (m - a) * .45) ** 2 / (2 * (m - a) * .55) if u > (m - a) * .45 else 0) \
        + (v1 - v0) * max(0, t - m)


GAP4 = .50                                # seconds from one cylinder to the next
FOUR0 = W(18, "So use four") + .40        # the word "four"


def s_four(t, f):
    a, b = T0["four"], T1["four"]
    th = _four_theta(t)
    P = on(NOWATER)
    for k, i in enumerate((1, 2, 3)):                      # one at a time: in, lock, turn to metal, next
        lock, dur = FOUR0 + GAP4 * k, .34
        names = [n for n in NOWATER if n[-1] == str(i) and n[-2].isalpha()]
        arrive(P, names + (["flywheel"] if i == 3 else []), t, lock, dur, (1.3, 0, 6.6), off=lock + .22, dim=.35)
        if "flywheel" in P and i == 3:
            P["flywheel"]["arrive"] = 0.0
    live = [0] + [i for k, i in enumerate((1, 2, 3)) if t > FOUR0 + GAP4 * k + .04]
    st = dict(theta=th, parts=P) | running(th, t, live)
    for k, i in enumerate((1, 2, 3)):
        if i in live:
            fade = ss(t, FOUR0 + GAP4 * k + .04, FOUR0 + GAP4 * k + .30)
            for q_ in ("fresh", "burnt", "fire", "light"):
                st["gas"][i][q_] *= fade
    st["cam"] = camera(t, cam((-.45, 0, 1.45), 44, 28, 5.0), cam((-.02, 0, 1.30), 34, 22, 5.35), a, b, True)
    return st


def s_turns(t, f):
    th = _four_theta(t)
    st = dict(theta=th, parts=on(NOWATER)) | running(th, t)
    st["cam"] = camera(t, cam((-.22, 0, 1.40), 8, 3, 4.95), cam((-.16, 0, 1.42), 16, 5, 4.7), T0["turns"], T1["turns"])
    return st


# ------------------------------------------------------------------------ heat, water
def s_heat(t, f):
    a, b = T0["heat"], T1["heat"]
    h = ss(t, a + .15, b - .35)
    u = (t - a) / (b - a)
    th = 535 + 330 * (1 - (1 - u) ** 1.8) * .62           # slows as things get hot
    st = dict(theta=th, parts=on(NOWATER, heat=h)) | running(th, t)
    for n in MOVERS + CAMS + VALVE + FRONT:
        st["parts"][n]["heat"] = h * .9 if n.startswith("piston") else 0.0
    for g in st["gas"].values():
        g["light"] *= .8
        g["fresh"], g["burnt"] = g["fresh"] * 5.0, g["burnt"] * 2.6
    st["cam"] = camera(t, cam((-.42, -.1, 1.88), 24, 10, 2.75), cam((-.46, -.1, 1.80), 17, 8, 2.35), a, b)
    return st


def s_water(t, f):
    a, b = T0["water"], T1["water"]
    s0 = SWOOSH
    level = lerp(1.17, 2.20, 1 - (1 - np.clip((t - s0) / 1.15, 0, 1)) ** 1.35)
    h = 1 - .9 * ss(t, s0 + .85, b - .35)
    th = 700 + 6.5 * FPS * (t - a) + 5.5 * FPS * max(0, t - s0 - .7) ** 2 / 3.2
    P = on(FULL, heat=h)
    st = dict(theta=th, parts=P) | running(th, t)
    for n in MOVERS + CAMS + VALVE + FRONT + WATER:
        P[n]["heat"] = h * .9 if n.startswith("piston") else 0.0
    for n in P:
        if n.startswith(("block", "case", "head")):        # the wall cools where the water has passed
            P[n]["cool"] = level if t > s0 else 0.0
    for g in st["gas"].values():                           # thicker, or the red wall shines through
        g["fresh"], g["burnt"] = g["fresh"] * (1 + 4 * h), g["burnt"] * (1 + 1.6 * h)
    if t < s0:
        for n in WATER:
            P.pop(n)
    st["water_level"] = level if level < 2.19 else 9.0
    near, wide = cam((-.22, -.1, 1.72), 14, 6, 1.95), cam((-.10, 0, 1.55), 29, 13, 5.0)
    near2 = cam((-.16, -.1, 1.74), 17, 7, 2.1)
    k = ss(t, s0 + .85, b + .10)
    drift = np.clip((t - a) / (b - a), 0, 1)
    st["cam"] = {q: lerp(lerp(near[q], near2[q], drift), wide[q], k) for q in near}
    return st


# ----------------------------------------------------------------------------- the last shot
def _loop_theta(f):
    a, th = _table()
    return float(th[f - a])


@lru_cache(maxsize=1)
def _finale_path():
    """Camera of the last shot after its fixed opening: valves, plug and fire, piston and crank, then out to frame 0."""
    from scipy.interpolate import CubicSpline
    x = e.CYL_X[STAR] * S
    a = (frames_of("finale")[0] + len(OPEN_CAM) - 1) / FPS
    log = lambda c: np.array([*c[:5], np.log(c[5]), *c[6:]], float)
    #        time   target                az  el   w     lens  sy
    knots = [(a, *OPEN_CAM[-1]),
             (55.30, x - .10, 0, 2.80, 29, 9.5, 1.10, 60, -.10),
             (56.25, x + .00, 0, 2.24, 17, 6, 1.24, 60, -.10),
             (56.80, x + .02, 0, 1.98, 15, 5, 1.38, 60, -.10),
             (57.35, x + .03, 0, 1.10, 16, 4.5, 1.86, 58, -.10),
             (58.30, x + .06, 0, .56, 20, 5, 2.12, 57, -.09),
             (59.30, -.14, 0, .98, 31, 8, 3.55, 57, -.01),
             (60.30, .03, 0, 1.31, 34, 11.5, 5.15, 59, .075),
             (FRAMES / FPS, *LOOP["target"], LOOP["az"], LOOP["el"], LOOP["w"], LOOP["lens"], LOOP["sy"])]
    Y = np.array([log(k[1:]) for k in knots])
    v0 = (log(OPEN_CAM[-1]) - log(OPEN_CAM[-2])) * FPS
    return CubicSpline([k[0] for k in knots], Y, bc_type=((1, v0), (1, np.zeros(8))))


def _finale_cam(t):
    k = int(round(t * FPS)) - frames_of("finale")[0]
    if k < len(OPEN_CAM):
        v = np.array(OPEN_CAM[k])
    else:
        v = _finale_path()(t)
        v[5] = np.exp(v[5])
    return cam(tuple(v[:3]), float(v[3]), float(v[4]), float(v[5]), lens=float(v[6]), sy=float(v[7]))


def s_finale(t, f):
    th = _loop_theta(f)
    st = dict(theta=th, parts=on(FULL), time=t - B["duration"]) | running(th, t - B["duration"])   # clock meets frame 0
    st["cam"] = _finale_cam(t)
    k = ss(t, E(21), E(21) + 1.2) * (1 - ss(t, L(22), FRAMES / FPS))
    for g in st["gas"].values():
        g["light"] *= 1 + .8 * k
    if f >= frames_of("finale")[0] + len(OPEN_CAM):
        q = 1 - ss(t, 54.85, 55.6) * (1 - ss(t, 58.2, 59.2))       # no puffs in the close part
        st["puffs"] = [(*p[:5], p[5] * q, *p[6:]) for p in st["puffs"]]
        low = ss(t, 56.6, 57.4) * (1 - ss(t, 59.2, FRAMES / FPS))
        if low > 0:
            st["low"] = low                                # extra light on crank and pan
    return st


# --------------------------------------------------------------- light by act: background tint, light level, warmth of the key
ENGINE, PLAIN, FAIL = ((.86, 1.24, 1.16), 1.10, 0.0), ((1.0, 1.0, 1.0), 1.0, 0.0), ((.60, .64, .74), .84, -.35)
TONES = dict(hero=ENGINE, cannon=((1.06, .98, .92), 1.0, .25), bang=((1.12, .90, .78), .95, .45), bottom=FAIL, dud=FAIL, wind_down=FAIL,
             early=((1.0, .82, .74), .92, .3), weak=((.82, .72, .72), .88, .1), belt=((.95, 1.08, 1.08), 1.1, 0.0), lurch=FAIL, lurch2=FAIL,
             turns=((.92, 1.12, 1.08), 1.05, .1), heat=((1.35, .66, .52), .85, .5), water=((.80, 1.22, 1.22), 1.05, -.2), finale=ENGINE)


def tone(name, t):
    a = TONES.get(name, PLAIN)
    if name == "strip":                                    # from the finished engine's light to plain
        k = ss(t, T0[name], T1[name])
        return tuple(lerp(ENGINE[0], PLAIN[0], k)), lerp(ENGINE[1], PLAIN[1], k), 0.0
    return a


def state(f):
    """Everything about film frame f."""
    f = int(f)
    t = f / FPS
    name = shot_of(f)
    st = globals()["s_" + name](t, f)
    st.setdefault("puffs", [])
    st["shot"] = name
    if "stand" in st["parts"]:
        st.setdefault("shadow", ONE_SHADOW)
    if "arc" not in st and name != "strip":
        for i in st["gas"]:
            a = float(e.local_angle(st["theta"], i))
            if 693 < a < 708 and (i == 0 or "block1" in st["parts"]):
                p = (PLUG[0] + (e.CYL_X[i] - e.CYL_X[0]) * S, *PLUG[1:])
                st["arc"] = dict(p=p, size=.12, width=.004, seed=f, out=.3, halo=.7)
    if st.get("arc"):                                      # soft light round the arc, on the same sight line
        a, d = st["arc"], np.radians([st["cam"]["az"], st["cam"]["el"]])
        w = to_world(st.get("rig", {}) | {"pivot": st.get("rig", {}).get("pivot", (0, 0, 0)), "rot": st.get("rig", {}).get("rot", (0, 0, 0)),
                                          "loc": st.get("rig", {}).get("loc", (0, 0, 0))}, a["p"])
        w = w + a["out"] * 1.06 * np.array([-np.sin(d[0]) * np.cos(d[1]), -np.cos(d[0]) * np.cos(d[1]), np.sin(d[1])])
        st["puffs"] = st["puffs"] + [(*w, .85 * a["size"], (.8, 1.3, 3.4), a["halo"], 1)]
    g = f - 1 if f and shot_of(f - 1) == name else f + 1   # teeth that move too far per frame are blurred, as on film
    o = globals()["s_" + name](g / FPS, g)
    turn = abs(st["theta"] - o["theta"])
    if turn > 360:                                         # RELABEL: whole cycles are not motion
        turn = abs(turn - 720 * round(turn / 720))
    cam_turn = abs(st.get("cam_theta", st["theta"]) - o.get("cam_theta", o["theta"])) / 2
    if cam_turn > 180:
        cam_turn = turn / 2
    soft = lambda step, pitch: ss(step / pitch, .45, .72)
    st["soft"] = dict(crank_pulley=soft(turn, 360 / e.CRANK_TEETH), cam_pulley=soft(cam_turn, 360 / e.CAM_TEETH), flywheel=soft(turn, 3.0),
                      belt=soft(cam_turn * 2, 360 / e.CRANK_TEETH))
    st.setdefault("time", t)
    st["tone"] = tone(name, t)
    return st
