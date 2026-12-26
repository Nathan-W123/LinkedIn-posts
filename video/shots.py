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


BANG, THUD, WHOOSH, SWOOSH = sfx("shot.wav"), sfx("thud"), sfx("whoosh"), sfx("swoosh")
LURCH_AT = sfx("one.wav")
SPARK = W(3, "Light it.") + .22

# ---------------------------------------------------------------------- shot table (start times, s)
CUTS = [("hero", 0.0), ("strip", L(2) - LEAD), ("cannon", L(3) - LEAD), ("bang", BANG - .035),
        ("piston", L(5) - LEAD), ("bottom", L(6) - LEAD), ("flywheel", L(7) - LEAD), ("dud", L(8) - LEAD),
        ("wind_down", W(8, "It's full of") - .05), ("doors", L(9) - LEAD), ("breathe", W(9, "Burnt gas out") - .06),
        ("early", L(10) - LEAD), ("weak", W(10, "and the fire") + .12), ("cam", L(11) - LEAD),
        ("lobe", W(11, "each door") - .05), ("strokes", L(12) - .2), ("belt", W(12, "That takes") + .16),
        ("lurch", L(13) - LEAD), ("lurch2", W(13, "It lurches") - .05), ("four", L(14) - LEAD),
        ("turns", W(14, "As one push") - .05), ("heat", L(15) - LEAD), ("water", L(16) - LEAD),
        ("camline", L(17) - LEAD), ("payoff", E(17) - .1), ("loop", L(18) - LEAD)]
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


@lru_cache(maxsize=8)
def _table(key):
    """Speed profiles (deg per frame, by frame) summed to angles."""
    if key == "loop":                      # ends one step short of frame 0
        a, b = frames_of("camline")[0], FRAMES - 1
        f = np.arange(a, b + 1)
        t = f / FPS
        v = np.array([RATE + 3 * ss(x, T0["camline"], T0["payoff"]) + 11 * ss(x, T0["payoff"], T0["loop"] - .35)
                      - 14 * ss(x, T0["loop"] - .1, FRAMES / FPS - .25) for x in t])
        th = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2)])
        return a, th - th[-1] + TH0 - RATE
    raise KeyError(key)


RATE = 12.0                                # deg per film frame at the start and the end
TH0 = 58.0


# ------------------------------------------------------------------- what is on stage
BLOCKS = [f"{n}{i}" for n in ("block", "case") for i in range(4)]
HEADS = [f"{n}{i}" for n in ("head", "trumpet", "stub", "plug") for i in range(4)]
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
ONE_C = [n for n in ONE_B if n not in ("cap", "plug_s")] + ["plug0", "flywheel", "head_s", "trumpet0", "stub0"] + V1


def on(names, **kw):
    return {n: dict(kw) for n in names}


def arrive(parts, names, t, lock, dur, vec, settle=.6, dim=.72, spin=None):
    """Bring names in along vec, orange, landing at `lock`; everything else dims meanwhile."""
    if t < lock - dur:
        for n in names:
            parts.pop(n, None)
        return
    k = np.clip((t - lock + dur) / dur, 0, 1)
    k = 1 - (1 - k) ** 2.4                              # quick in, firm stop
    a = 1 - ss(t, lock + .05, lock + .05 + settle)
    d = dim * ss(t, lock - dur, lock - dur + .2) * (1 - ss(t, lock + .15, lock + settle + .1))
    for n, p in parts.items():
        if n not in names:
            p["dim"] = max(p.get("dim", 0), d)
    for n in names:
        p = parts.setdefault(n, {})
        p["off"] = tuple(np.add(p.get("off", (0, 0, 0)), np.asarray(vec) * (1 - k)))
        p["arrive"] = a
        p["dim"] = 0.0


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
LOOP = cam((.05, 0, 1.36), 33, 13, 6.75, sy=-30 / 1080)      # low in frame: the headline sits above


def s_hero(t, f):
    th = TH0 + RATE * f
    st = dict(theta=th, parts=on(FULL), cam=camera(t, LOOP, dict(w=6.35, az=31), 0, T1["hero"] + .6, True))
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
    k1 = ss(t, a + .02, a + .85)
    k2 = np.clip((t - a - 1.0) / .75, 0, 1) ** 2.2
    P = on(FULL)
    first, far = {}, {}
    for n in FULL:
        i = int(n[-1]) if n[-1].isdigit() else None
        side = (0 if i is None else i) * .32
        if n in CAMS:
            v, w = (0, 0, 1.15), (0, 0, 9)
        elif n.startswith(("bucket", "spring", "valve", "guide")):
            v, w = (0, 0, .80), (0, 0, 9)
        elif n.startswith(("head", "trumpet", "stub", "plug")):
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
            v, w = (1.0, 0, -1.6), (10, 0, -1)
        else:
            v, w = (-.8, 0, 0), (-10, 0, 0)
            if n == "cam_pulley":
                v = (-.8, 0, .8)
            if n == "crank_pulley":
                v = (-.8, 0, -.8)
        P[n]["off"] = tuple(np.asarray(v) * k1 + np.asarray(w) * k2)
        if k2 >= 1:
            P.pop(n)
    if t > a + .30:
        P["tube"] = {}
    cl = 1 - np.clip((t - a - 1.5) / .45, 0, 1)           # a plain lid closes the tube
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
    hero_end = camera(t, LOOP, dict(w=6.35, az=31), 0, T1["hero"] + .6, True)
    wide = cam((.1, 0, 1.15), 30, 11, 8.2, sy=-30 / 1080)
    kw = ss(t, a, a + .9)
    c = {q: lerp(hero_end[q], wide[q], kw) for q in wide}
    kt = ss(t, a + .95, T1["strip"])
    close = cam(CANNON_C, 20, 7, 3.3)
    st["cam"] = {q: lerp(c[q], close[q], kt) for q in c}
    tilt = ss(t, a + 1.35, T1["strip"] + .02)
    st["rig"] = _cannon(tilt)
    st["floor"] = 1 - ss(t, a, a + .4)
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


def spark_at(t, times, az=None, power=26):
    """Spark flash at the plug tip: small star of puffs and a light."""
    a = max([pulse(t, q, .034, .10) for q in times] + [0])
    if a < .03:
        return [], None
    p = (X1 + (e.SPARK_PLUG_X + 1.0) * S, e.SPARK_PLUG_Y * S, (e.ROOF_Z - 4) * S)
    s = p
    if az is not None:                                     # thick smoke: draw the star in front of it, on the same sight line
        s = (p[0] - .74 * np.sin(np.radians(az)), p[1] - .74 * np.cos(np.radians(az)), p[2] - .13)
    q = [(s[0], s[1] - .03, s[2], .05, (9, 11, 16), min(1, 1.6 * a)), (s[0], s[1] - .06, s[2] - .01, .19 * (.6 + .4 * a), (1.2, 1.8, 4.0), .6 * a)]
    return q, (p, power * a, (.72, .82, 1.0))


def s_cannon(t, f):
    a = T0["cannon"]
    slide = W(3, "a plug,")
    k = 1 - (1 - np.clip((t - slide + .15) / .62, 0, 1)) ** 2.6
    fuel = W(3, "and some fuel")
    fill = ss(t, fuel + .05, fuel + .65)
    crown = e.ROOF_Z - (lerp(330.0, SHOT_H, k))
    P = on(["tube", "cap", "plug_s", "piston0", "cradle"])
    P["piston0"]["arrive"] = 1 - ss(t, slide + .55, slide + 1.15)
    if t < slide - .15:
        P.pop("piston0")
    st = dict(theta=0.0, parts=P, piston_z={0: crown - PIN}, rig=_cannon(1.0))
    x = np.clip((t - SPARK) / (BANG - SPARK), 0, 1)
    g = dict(z0=crown + .15, z1=e.ROOF_Z - .15, fresh=1.7 * fill, burnt=0, time=t * 1.5, front=.05 + .75 * x, fire=float(x > 0),
             glow=1.0, light=45 * x)
    st["gas"] = {0: g} if t > fuel else {}
    q, fl = spark_at(t, [SPARK])
    # fuel mist blown in at the closed end
    for j in range(16):
        r = np.random.default_rng(j).random(4)
        u = (t - fuel - .03 * j) / .55
        if 0 < u < 1:
            q.append((X1 + (r[0] - .5) * .6 * (.3 + u), (r[1] - .5) * .5, (e.ROOF_Z - 4 - r[2] * 30 * u) * S, .05 + .09 * u, (.05, .36, 1.1),
                      .7 * np.sin(np.pi * u)))
    st["puffs"], st["flash"] = q, fl
    st["cam"] = camera(t, cam((.02, 0, 1.25), 14, 5, 3.05), cam((-.10, 0, 1.18), 9, 7, 2.6), a, T1["cannon"])
    return st


def _bang_sim(t):
    """Film seconds since the bang -> scenario seconds: about 70x slow motion."""
    return .0022 + max(0.0, t - BANG) / 62.0


def s_bang(t, f):
    d = _shot()
    ts = _bang_sim(t)
    dt = t - BANG
    exit_film = BANG + (d["t_exit"] - .0022) * 62.0
    X = np.interp(ts, d["t"], d["z"]) if ts < d["t"][-1] else d["z"][-1] + d["v"][-1] * 1e3 * (ts - d["t"][-1])
    rec = .30 * pulse(t, BANG, .07, .16) - .05 * pulse(t, BANG + .35, .1, .15)
    rig = _cannon(1.0, rec)
    P = on(["tube", "cap", "plug_s", "cradle"])
    out = X - (e.ROOF_Z - e.BORE_BOTTOM_Z)
    if X < 1500:
        P["piston0"] = dict(tilt=(0, 9 * np.clip(out / 100, 0, 9), 0))
    st = dict(theta=0.0, parts=P, piston_z={0: e.ROOF_Z - X - PIN}, rig=rig)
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
    for j in range(20):                                   # muzzle flash
        r = np.random.default_rng(100 + j).random(4) - .5
        u = (u0 - .012 * (j % 4)) / .30
        if 0 < u < 1:
            p = mz + dr * (1.9 * (1 - (1 - u) ** 2) * (.35 + (r[3] + .5))) + r[:3] * np.array([1, .7, 1]) * (.25 + .8 * u)
            q.append((*p, .16 + .34 * u, (2.0 - .9 * u, 1.35 * (1 - u) + .12, .22 * (1 - u) ** 2), 1.0 * (1 - u) ** .8, 1))
    for j in range(56):                                   # smoke: first a fast ball, then a lazy trail
        r = np.random.default_rng(300 + j).random(5) - .5
        late = j >= 26
        born = .03 + .004 * j if not late else .12 + .085 * (j - 26)
        u = u0 - born
        if u < 0:
            continue
        life = 1.5 + 1.0 * (r[4] + .5)
        if u > life:
            continue
        push = (2.3 * (.35 + r[3] + .5) if not late else .42) * (1 - np.exp(-u / .30))
        p = mz + dr * push + r[:3] * np.array([1, .7, 1]) * ((.35 + .75 * u) if not late else (.12 + .42 * u)) + np.array([.02, 0, .34]) * u ** 1.25
        c = tuple(np.array(BURNT_C) * 1.15 + np.array([.9, .22, .01]) * np.exp(-u / .10) * (not late))
        q.append((*p, (.20 + .42 * np.sqrt(u)) if not late else (.12 + .30 * np.sqrt(u)), c, (.62 if not late else .42) * min(1, u / .08) * (1 - u / life) ** 1.3, 1))
    st["puffs"] = q
    fl = pulse(t, exit_film, .03, .12)
    if fl > .02:
        st["flash"] = ((X1, -.2, (e.BORE_BOTTOM_Z - 30) * S), 420 * fl, (1.0, .55, .2))
    st["cam"] = camera(t, cam((.62, 0, 1.62), 14, 4, 5.0), cam((.22, 0, 1.45), 20, 6, 3.9), a := T0["bang"], T1["bang"])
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
    pist, crank = W(5, "a piston") + .42, W(5, "crankshaft") + .22
    ts = S5_END * np.clip((t - FIRE5) / (T1["piston"] - FIRE5), 0, 1) ** .82
    th, x, T = _sim(False, ts)
    P = on(ONE_B)
    up = 1 - (1 - np.clip((t - crank + .75) / .75, 0, 1)) ** 2.4
    for n in STAND:
        P[n]["off"] = (0, 0, -4.6 * (1 - up))
    if t < crank - .75:
        for n in STAND:
            P.pop(n)
    arrive(P, ["piston0", "rod0"], t, pist, .62, (0, 0, -4.2))
    arrive(P, ["throw0"], t, crank, .75, (0, 0, -4.6))
    k = 1 - ss(t, a, a + .72)
    st = dict(theta=th, parts=P, rig=_cannon(k))
    g = sim_gas(th, x, T, t)
    g["fresh"] *= ss(t, crank, crank + .4)
    g["burnt"] *= 1.0
    st["gas"] = {0: g} if t > crank else {}
    q, fl = spark_at(t, [FIRE5 - .06])
    st["puffs"], st["flash"] = q, fl
    c1 = cam((X1 * .6, 0, 1.15), 22, 8, 4.0)
    c2 = cam((X1, 0, .92), 32, 8, 3.9)
    c3 = cam((X1 + .02, 0, .95), 60, 6, 3.6)
    k1, k2 = ss(t, a, a + 1.0), ss(t, crank - .1, FIRE5 + .45)
    c = {q_: lerp(lerp(c1[q_], c2[q_], k1), c3[q_], k2) for q_ in c1}
    c["az"] += 2.0 * (t - a) / (T1["piston"] - a)
    st["cam"] = c
    return st


@lru_cache(maxsize=1)
def _even_swing():
    """(share of film time, scenario time): slow motion that is stronger where the crank swings fast."""
    ts = np.linspace(S5_END, .185, 4000)
    d = _push(False)
    th = np.interp(ts, d["t"], d["theta"])
    cost = np.concatenate([[0], np.cumsum(np.diff(ts) / .185 * 1.0 + np.abs(np.diff(th)) / 760)])
    return cost / cost[-1], ts


def s_bottom(t, f):
    a, b = T0["bottom"], W(6, "out.") + .2
    u = np.clip((t - a) / (b - a), 0, 1)
    ts = float(np.interp(u, *_even_swing()))
    th, x, T = _sim(False, ts)
    st = dict(theta=th, parts=on(ONE_B), gas={0: sim_gas(th, x, T - 500 * u, t)}, puffs=[])
    st["cam"] = camera(t, cam((X1 + .05, 0, .55), 38, 4, 3.5), cam((X1 + .02, 0, .48), 44, 8, 3.0), a, T1["bottom"])
    return st


FIRE7 = THUD + .22


def s_flywheel(t, f):
    a, b = T0["flywheel"], T1["flywheel"]
    ts = .215 * np.clip((t - FIRE7) / (b - FIRE7), 0, 1) ** 1.0
    th, x, T = _sim(True, ts)
    P = on(ONE_B)
    arrive(P, ["flywheel"], t, THUD, .72, (5.2, 0, 0))
    st = dict(theta=th, fly_x=FLY_X1, parts=P, gas={0: sim_gas(th, x, T, t)})
    q, fl = spark_at(t, [FIRE7 - .05])
    st["puffs"], st["flash"] = q, fl
    shake = pulse(t, THUD, .02, .07)
    st["rig"] = dict(loc=(-.035 * shake, 0, .02 * shake * np.sin(t * 90)))
    st["cam"] = camera(t, cam((X1 + .32, 0, .72), 22, 20, 4.9), cam((X1 + .30, 0, .76), 33, 17, 4.5), a, b)
    return st


def burnt_gas(th, t, amount=1.25):
    return dict(z0=float(e.piston_crown_z(th)) + .15, z1=e.ROOF_Z - .15, time=t * 1.4, burnt=amount)


def _wind(t):
    """Crank running down through the two dud-spark shots."""
    a, b = T0["dud"], T1["wind_down"] - .35
    u = np.clip((t - a) / (b - a), 0, 1)
    return 210 + 330 * (1 - (1 - u) ** 2.0)


def s_dud(t, f):
    a, b = T0["dud"], T1["dud"]
    th = 210 + 60 * (t - a) / (b - a)                    # slow rise so the smoke is squeezed
    w = W(8, "But spark")
    q, fl = spark_at(t, [w + .22, W(8, "and nothing") - .02, W(8, "and nothing") + .32], az=15, power=34)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_B + ["flywheel"]), gas={0: burnt_gas(th, t)}, puffs=q, flash=fl)
    st["cam"] = camera(t, cam((X1, 0, 1.92), 12, 3, 1.95), cam((X1, 0, 1.96), 18, 5, 1.72), a, b)
    return st


def s_wind_down(t, f):
    a, b = T0["wind_down"], T1["wind_down"]
    u = np.clip((t - a) / (b - a - .35), 0, 1)
    th = 270 + 300 * (1 - (1 - u) ** 2.1)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_B + ["flywheel"]), gas={0: burnt_gas(th, t, 1.35)}, puffs=[])
    st["cam"] = camera(t, cam((X1 + .28, 0, .78), 40, 4, 4.3), cam((X1 + .28, 0, .78), 46, 5, 4.6), a, b)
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
    for n in ("head_s", "trumpet0", "stub0", "plug0"):
        P[n]["off"] = (0, 0, 3.6 * (1 - k))
        if t < hl - .5:
            P.pop(n)
    lock = W(9, "doors") + .62
    arrive(P, V1, t, lock, .60, (0, 0, 2.4))
    st = dict(theta=th, cam_theta=80.0, fly_x=FLY_X1, parts=P, gas={0: burnt_gas(th, t)}, puffs=[])
    st["cam"] = camera(t, cam((X1, -.1, 2.35), 36, 38, 3.9), cam((X1, -.05, 2.45), 27, 26, 2.9), a, b, True)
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
    st["cam"] = camera(t, cam((X1 + .12, -.1, 2.10), 24, 15, 3.35), cam((X1 + .02, 0, 2.05), 14, 12, 3.1), a, b)
    return st


EARLY = 30.0                                # deg after the top where the valve wrongly opens


def _early_lift(th):
    return float(e.valve_lift(th - EARLY + e.EVO, 0, "exhaust"))


def _early_theta(t):
    return _track(t, [(T0["early"], 2), (WHOOSH, EARLY), (T1["early"], 52), (T1["weak"] - .55, 122), (T1["weak"], 128)])


def fire_jet(t, th, strength, n=46):
    """Flame through the exhaust pipe and out in front of it."""
    out = []
    for j in range(n):
        q = t / .34 + j / n
        u = q % 1.0
        r = np.random.default_rng(int(np.floor(q)) * 31 + j).random(3) - .5
        y, z = on_path(EX, min(1.0, u ** .8 * 1.05))
        free = np.clip((u - .45) / .55, 0, 1)
        jj = .05 + .42 * free
        heat = 1 - u
        c = (.75 * heat + .85, .62 * heat ** 1.2 + .13, .07 * heat ** 2 + .004)
        out.append(((e.CYL_X[0] + e.EXHAUST_DX) * S + r[0] * jj, y + r[1] * jj, z + r[2] * jj + .10 * free, .10 + .27 * free, c,
                    strength * min(1, u / .05) * (1 - free) ** .5))
    return out


def _early_common(t, th):
    P = on(ONE_C)
    lift = _early_lift(th)
    k = min(1.0, lift / 2.5)
    g = gas(th, 0, t)
    leak = ss(t, WHOOSH, T1["weak"] - .5)
    g["front"] = max(g["front"], .2)
    g["fire"] = 1 - ss(leak, .45, .95)
    g["glow"] = 1 - .7 * leak
    g["light"] = 70 * (1 - ss(leak, .1, .8))
    g["burnt"] = 1.0 - .4 * leak if th > 40 else 0.0
    st = dict(theta=th, fly_x=FLY_X1, parts=P, lift={(0, "exhaust"): lift, (0, "intake"): 0.0}, gas={0: g})
    s = k * (1 - ss(leak, .62, 1.0))
    st["puffs"] = fire_jet(t, th, s) + stream("exhaust", 0, th * 2.2, k * ss(leak, .4, .8) * (1 - .6 * ss(leak, .9, 1)), BURNT_C, 14, 95, alpha=.7, size=1.3)
    if s > .02:
        st["flash"] = (((e.CYL_X[0] + e.EXHAUST_DX) * S, -.95, 2.45), 60 * s * (1 + .15 * np.sin(t * 55)), (1.0, .5, .16))
    return st


def s_early(t, f):
    st = _early_common(t, _early_theta(t))
    st["cam"] = camera(t, cam((X1 + .10, -.15, 2.42), 40, 14, 1.75), cam((X1 + .16, -.22, 2.42), 33, 11, 1.95), T0["early"], T1["early"])
    return st


def s_weak(t, f):
    st = _early_common(t, _early_theta(t))
    st["cam"] = camera(t, cam((X1 + .25, 0, 1.30), 22, 9, 4.5), cam((X1 + .20, 0, 1.28), 16, 8, 4.1), T0["weak"], T1["weak"])
    return st


def s_cam(t, f):
    a, b = T0["cam"], T1["cam"]
    lock = W(11, "a camshaft") + .22
    th = 88 + 26 * ss(t, lock + .1, b + .3)
    P = on(ONE_C)
    arrive(P, ["cam0"], t, lock, .80, (0, 0, 2.6))
    st = dict(theta=th, fly_x=FLY_X1, parts=P, gas={0: gas(120.0, 0, t, z0=float(e.piston_crown_z(th)) + .15, fire=0, light=0, burnt=1.0)}, puffs=[])
    st["cam"] = camera(t, cam((X1, 0, 2.75), 40, 24, 4.0), cam((X1, 0, 2.95), 34, 28, 3.2), a, b)
    return st


def s_lobe(t, f):
    a, b = T0["lobe"], T1["lobe"]
    th = 118 + (392 - 118) * (t - a) / (b - a)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_C + ["cam0"]), gas={0: gas(th, 0, t)}, puffs=breathing(th, 0, 12, .8))
    x = (e.CYL_X[0] + e.EXHAUST_DX) * S
    st["cam"] = camera(t, cam((x - .06, 0, 3.02), 52, 12, 1.75), cam((x - .10, 0, 3.0), 44, 9, 1.62), a, b)
    return st


ONE_D = ONE_C + ["cam0"] + FRONT


def _strokes_theta(t):
    q = W(12, "In,")
    r = W(12, "burn,")
    h = W(12, "That takes")
    return _track(t, [(T0["strokes"], 338), (q + .02, 362), (q + .42, 540), (r + .02, 716), (r + .36, 900), (h + .12, 1072), (h + .4, 1096)])


def s_strokes(t, f):
    th = _strokes_theta(t)
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_C + ["cam0"]), gas={0: gas(th, 0, t)}, puffs=breathing(th, 0, 16, .85))
    st["cam"] = camera(t, cam((X1 + .08, 0, 1.92), 22, 10, 4.2), cam((X1 + .05, 0, 1.92), 17, 9, 3.95), T0["strokes"], T1["strokes"])
    return st


TURN0 = W(12, "so a belt") + .16


def _belt_theta(t):
    """Marks at the top, then exactly two crank turns (one cam turn)."""
    a, b = TURN0, T1["belt"] - .06
    u = np.clip((t - a) / (b - a), 0, 1)
    r = .10                                                # soft start and stop
    v = (u * u / (2 * r) if u < r else u - r / 2 if u < 1 - r else 1 - r - (1 - u) ** 2 / (2 * r)) / (1 - r)
    return 720.0 * v


def s_belt(t, f):
    a, b = T0["belt"], T1["belt"]
    th = _belt_theta(t)
    P = on(ONE_D)
    arrive(P, ["crank_pulley", "cam_pulley"], t, a + .42, .42, (-2.6, 0, 0))
    lock = TURN0 - .06
    dims = {n: P[n].get("dim", 0) for n in P}
    arrive(P, ["belt", "roller", "roller_hub"], t, lock, .46, (-2.2, 0, 0))
    for n in ("crank_pulley", "cam_pulley"):
        P[n]["dim"] = dims.get(n, 0) if t < lock - .46 else 0.0
    for n in P:                                            # keep the eye on the wheels
        if n not in FRONT:
            P[n]["dim"] = max(P[n].get("dim", 0), .55 * ss(t, a, a + .3))
    st = dict(theta=th, fly_x=FLY_X1, parts=P, gas={0: gas(th, 0, t)}, puffs=breathing(th, 0, 10, .5))
    st["gas"][0]["light"] *= .6
    st["cam"] = camera(t, cam((-2.1, 0, 1.55), 66, 7, 4.7), cam((-2.15, 0, 1.70), 76, 5, 4.2), a, b)
    return st


# ------------------------------------------------------------------ one-cylinder lurch
@lru_cache(maxsize=1)
def _lurch():
    """theta and rock angle per film frame, from the one-cylinder scenario slowed down."""
    d = sc.one_cylinder_run(rpm=620, cycles=12)
    a, b = frames_of("lurch")[0], frames_of("lurch2")[1]
    slow = 1.28 / (120 / 620)                             # 1.28 film seconds a cycle
    lead = 3.0                                            # s of rocking already under way at the cut
    n = int((b - a + 1 + lead * FPS) * 10)
    t = np.arange(n) / (FPS * 10)
    film = a / FPS - lead + t
    fire = np.interp(720 * 5 - 5, d["theta"], d["t"])      # a burn starts with the engine sound
    th = np.interp(fire + (film - LURCH_AT) / slow, d["t"], d["theta"])
    # rock: spring and damper pushed by the turning force
    tq = np.interp(np.mod(th, 720), np.arange(0, 720.1, 2), e.gas_torque(np.arange(0, 720.1, 2)))
    w0, z = 2 * np.pi * 2.3, .22
    r, v, out = 0.0, 0.0, np.empty(n)
    h = t[1]
    for i in range(n):
        v += (w0 * w0 * (tq[i] / 420.0 - r) - 2 * z * w0 * v) * h
        r += v * h
        out[i] = r
    k = np.arange(b - a + 1) * 10 + int(lead * FPS * 10)
    return a, th[k], out[k]


def _lurch_state(f):
    a, th, r = _lurch()
    th, r = float(th[f - a]), float(r[f - a])
    st = dict(theta=th, fly_x=FLY_X1, parts=on(ONE_D), gas={0: gas(th, 0, f / FPS)}, puffs=breathing(th, 0, 12, .8))
    st["rig"] = dict(pivot=(X1, 0, -1.6), rot=(2.0 * r, -.8 * r, 0), loc=(0, 0, .035 * abs(r)))
    return st


def s_lurch(t, f):
    st = _lurch_state(f)
    st["cam"] = camera(t, cam((X1 + .10, 0, 1.20), 38, 3, 5.4), cam((X1 + .10, 0, 1.20), 45, 4, 5.1), T0["lurch"], T1["lurch"])
    return st


def s_lurch2(t, f):
    st = _lurch_state(f)
    st["cam"] = camera(t, cam((X1 + .15, 0, 1.30), 58, 12, 4.75), cam((X1 + .12, 0, 1.30), 49, 14, 4.45), T0["lurch2"], T1["lurch2"])
    return st


# ---------------------------------------------------------------------- four cylinders
NOWATER = [n for n in FULL if n not in WATER]


def _four_theta(t):
    """Slow while the cylinders join, then steady."""
    a, m = T0["four"], T0["turns"] - .35
    v0, v1 = 60.0, RATE * FPS
    u = np.clip(t - a, 0, m - a)
    return 300 + v0 * (t - a) + (v1 - v0) * ((u - (m - a) * .45) ** 2 / (2 * (m - a) * .55) if u > (m - a) * .45 else 0) \
        + (v1 - v0) * max(0, t - m)


def s_four(t, f):
    a, b = T0["four"], T1["four"]
    th = _four_theta(t)
    P = on(NOWATER)
    base = a + .62
    for k, i in enumerate((1, 2, 3)):
        lock = base + .24 * k
        names = [n for n in NOWATER if n[-1] == str(i) and n[-2].isalpha()]
        q = np.clip((t - lock + .62) / .62, 0, 1)
        q = 1 - (1 - q) ** 2.4
        for n in names:
            if t < lock - .62:
                P.pop(n)
            else:
                P[n]["off"] = (0, 0, 5.2 * (1 - q))
                P[n]["arrive"] = 1 - ss(t, lock + .1, lock + .7)
    d = .6 * ss(t, a + .1, a + .4) * (1 - ss(t, base + .5, base + 1.1))
    for n, p in P.items():
        p.setdefault("arrive", 0.0)
        p["dim"] = d * (1 - p["arrive"])
    lf = base + .72
    q = 1 - (1 - np.clip((t - lf + .7) / .7, 0, 1)) ** 2.4
    if t < lf - .7:
        P.pop("flywheel")
    else:
        P["flywheel"]["off"] = (4.5 * (1 - q), 0, 0)
    live = [0] + [i for k, i in enumerate((1, 2, 3)) if t > base + .24 * k + .15]
    st = dict(theta=th, parts=P) | running(th, t, live)
    for k, i in enumerate((1, 2, 3)):
        if i in live:
            fade = ss(t, base + .24 * k + .15, base + .24 * k + .5)
            for q_ in ("fresh", "burnt", "fire", "light"):
                st["gas"][i][q_] *= fade
    st["cam"] = camera(t, cam((-.15, 0, 1.45), 44, 21, 6.6), cam((.05, 0, 1.40), 35, 17, 6.0), a, b)
    return st


def s_turns(t, f):
    th = _four_theta(t)
    st = dict(theta=th, parts=on(NOWATER)) | running(th, t)
    st["cam"] = camera(t, cam((-.02, 0, 1.28), 6, 5, 6.1), cam((-.02, 0, 1.32), 14, 8, 5.8), T0["turns"], T1["turns"])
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
    level = lerp(1.15, 2.2, ss(t, s0 - .02, s0 + .95))
    h = 1 - ss(t, s0 + .35, b - .45)
    th = 700 + 11.0 * FPS * (t - a) * .62 + 70 * ss(t, s0 + .8, b) * (t - a)
    st = dict(theta=th, parts=on(FULL, heat=h)) | running(th, t)
    for n in MOVERS + CAMS + VALVE + FRONT + WATER:
        st["parts"][n]["heat"] = h * .9 if n.startswith("piston") else 0.0
    for g in st["gas"].values():                           # thicker, or the red wall shines through
        g["fresh"], g["burnt"] = g["fresh"] * (1 + 4 * h), g["burnt"] * (1 + 1.6 * h)
    if t < s0 - .02:
        for n in WATER:
            st["parts"].pop(n)
    st["water_level"] = level if level < 2.19 else 9.0
    st["cam"] = camera(t, cam((-.25, 0, 1.75), 36, 20, 4.5), cam((-.05, 0, 1.68), 28, 15, 4.9), a, b)
    return st


# ----------------------------------------------------------------------------- payoff
def _loop_theta(f):
    a, th = _table("loop")
    return float(th[f - a])


def s_camline(t, f):
    th = _loop_theta(f)
    st = dict(theta=th, parts=on(FULL), time=t - B["duration"]) | running(th, t - B["duration"])   # clock meets frame 0
    u = ss(t, T0["camline"] - .5, T1["camline"] + .5)
    st["cam"] = cam((lerp(-1.75, 1.05, u), 0, lerp(2.95, 2.75, u)), lerp(50, 24, u), lerp(24, 20, u), lerp(2.9, 3.3, u), lens=45)
    return st


def s_payoff(t, f):
    th = _loop_theta(f)
    st = dict(theta=th, parts=on(FULL), time=t - B["duration"]) | running(th, t - B["duration"])   # clock meets frame 0
    st["cam"] = camera(t, cam((.02, 0, 1.36), 55, 1, 6.0, lens=38), cam((.04, 0, 1.38), 40, 5, 5.6, lens=38), T0["payoff"], T1["payoff"] + .3, True)
    return st


def s_loop(t, f):
    th = _loop_theta(f)
    st = dict(theta=th, parts=on(FULL), time=t - B["duration"]) | running(th, t - B["duration"])   # clock meets frame 0
    st["cam"] = camera(t, cam((.05, 0, 1.42), 18, 22, 7.4, sy=-90 / 1080), LOOP, T0["loop"] - .4, FRAMES / FPS, True)
    return st


def state(f):
    """Everything about film frame f."""
    f = int(f)
    t = f / FPS
    name = shot_of(f)
    st = globals()["s_" + name](t, f)
    st.setdefault("puffs", [])
    st["shot"] = name
    if "belt" in st["parts"]:                              # fast teeth blur, as they would on film
        g = f - 1 if f and shot_of(f - 1) == name else f + 1
        step = abs(float(e.belt_travel(st["theta"] - globals()["s_" + name](g / FPS, g)["theta"])))
        st["tooth"] = 1 - .5 * ss(step, 2.5, 5.5)
    st.setdefault("time", t)
    return st
