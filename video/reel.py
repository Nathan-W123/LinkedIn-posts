"""The Instagram Reel: 1080x1920, 60.4 s, timed to reel_beats.json. Every path is simulation output.
    python3 reel.py --still 1 8 13 [--scale .5] --sheet out.png     look at frames
    python3 reel.py --max-seconds 500                               full render, resumable -> reel_silent.mp4"""
import argparse
from pathlib import Path
import engine
engine.H0 = 1920
import cv2
from paint import *
from paint import _cut, _arrows
from scene import turn, ROOT
import reel_text

FPS, HERE, O = 30, Path(__file__).resolve().parent, np.zeros(3)
D = reel_text.BEATS["duration"]; N = int(round(D * FPS))
BURN, IGN, CUT = M.T_SPEED, M.ROWS["speed_ign"][1], M.ROWS["speed_cut"][1]
Z = dict(np.load(ROOT / "build/reel_paths.npz"))
R = {k: (Z[k + "_t"], turn(Z[k + "_t"], Z[k + "_p"])) for k in ("noburn", "freeret", "unsped", "real")}
FT, FP = Z["fan_t"], turn(Z["fan_t"], Z["fan_p"].astype(float)); CLS, TE = Z["fan_cls"], Z["fan_entry"]
NT = Z["nudge_t"]; NUDGE, FINAL, SHAL, STEP = turn(NT, Z["nudge_p"]), turn(NT, Z["final_p"]), turn(NT, Z["edge_shallow_p"]), turn(NT, Z["edge_steep_p"])
SAFE, STEEPS, BLUES = CLS == "safe", CLS == "steep", np.isin(CLS, ("miss", "shallow"))
NEUTRAL, GOLDF = np.array([1.0, .74, .48]), np.array([1.25, .56, .035], np.float32)
PLAN_E = float(S.t[-1])


def keys(x, xs, ys):
    from scipy.interpolate import PchipInterpolator
    v = PchipInterpolator(xs, np.asarray(ys, float), axis=0)(np.clip(x, xs[0], xs[-1])); return v if np.ndim(v) else float(v)


def at(t, T_, P): return np.array([np.interp(t, T_, P[:, k]) for k in range(3)])


def base(cam, t, stars=.11, moon_glow=0, earth=EARTH):
    f = Frame(cam); f.stars(gain=stars, rot=axes(t)); sun, moon = S.sun(t), S.moon(t)
    bodies = [(np.linalg.norm(cam.pos), earth, O, S.earth_M(t), (1, 0, 0)), (np.linalg.norm(cam.pos - moon), MOON, moon, S.moon_M(t), (-1, 0, 0))]
    for _, b, c, m, fill in sorted(bodies, key=lambda q: -q[0]): f.sphere(b, c, m, sun, fill)
    if moon_glow: f.dot(moon - np.array([RM_ * 3, 0, 0]), (.8, .86, 1.0), size=5, power=2.2 * moon_glow, halo=.3)
    return f


def over(f, tracks, color, k, width):
    """Paint lines over the picture without adding light, so the colour stays true where they overlap."""
    keep, f.img = f.img, np.zeros_like(f.img); f.tracks(tracks, (1, 1, 1), 1.0, width, knee=None, pale=0)
    a = np.clip(f.img[..., :1], 0, 1) * k; f.img = np.ascontiguousarray(keep * (1 - a) + np.asarray(color, np.float32) * a, dtype=np.float32)


def fan(f, t0, t, red=1.0, blue=1.0, tint=1.0, gold=0.0, heads=0.0, head_t=None, i=.17, safe_i=4.0, w=.8):
    """All 256 runs from t0 to t. tint 0 = one neutral colour, 1 = coloured by outcome. gold 1 = safe runs painted solid."""
    tr, tb = (tint, tint) if np.isscalar(tint) else tint
    for sel, col, k, kt, ww in ((BLUES, BLUE, blue, tb, w), (STEEPS, RED, red * .9, tr, w), (SAFE, GOLD, (1 + (safe_i - 1) * min(tr, tb)) * (1 - gold), min(tr, tb), w * (1 + .8 * min(tr, tb)))):
        if k <= 0: continue
        c = NEUTRAL * (1 - kt) + np.array(col) * kt; P = [_cut(FT, p, t0, t) for p in FP[sel]]; f.tracks(P, c, i * k, ww)
        if heads: dots(f, sel, t if head_t is None else head_t, c, heads * min(1, k))
    if gold:
        over(f, [_cut(FT, p, t0, t) for p in FP[SAFE]], GOLDF, gold, .6)
        for p, te in zip(FP[SAFE], TE[SAFE]):
            if t >= te: f.dot(p[np.isfinite(p[:, 0])][-1], (1.0, .55, .06), size=4.5, power=1.5 * gold, halo=.12)


def dots(f, sel, h, c, k, size=2.0):
    j = min(max(np.searchsorted(FT, h), 1), len(FT) - 1); x = (h - FT[j - 1]) / (FT[j] - FT[j - 1])
    for q in FP[sel][:, j - 1] * (1 - x) + FP[sel][:, j] * x:
        if np.isfinite(q).all(): f.dot(q, c, size=size, power=k, halo=.05)


def outbound(f, k, t0=2.7 * H, t1=BURN, w=1.8): f.tracks(_cut(S.t, S.p, t0, t1), WARM, k, w)
def earth_view(az, el, d, a, b, t, sc): return look_two(orbit(O, d, az, el), O, S.moon(t), a, b, scale=sc)


# ------------------------------------------------------------------ shots
A0, B0 = (-.12, .12), (.05, .52)
def opener(s, sc, clock=None):
    u = smoothstep(s, -2.5, 9.0); u0 = smoothstep(0, -2.5, 9.0); u = (u - u0) / (1 - u0)
    t = keys(s, [0, 2.6, 5.4, 7], np.array([138.6, 142.2, 146.5, 149]) * H) if clock is None else clock
    f = base(earth_view(188 + 12 * u, 15 + 5 * u, 52000 - 5000 * u, A0, B0, 77.35 * H, sc), t, moon_glow=1)
    fan(f, BURN, 160 * H, heads=.8, head_t=t); outbound(f, .75); return f.finish(bloom=.22)


def lifeboat(s, sc):
    """Coasting away from Earth after the explosion (hour 55:55). Camera rides ahead of the ship, looking back."""
    t = keys(s, [5.8, 11.6], np.array([55.92, 61.3]) * H); p = S.ship(t); u = float(np.clip((s - 5.8) / 5.7, 0, 1)); u = .7 * u + .3 * float(smoothstep(u))
    back = unit(p); R_ = unit(np.cross(-back, (0, 0, 1))); U_ = np.cross(R_, -back); d = 30000 - 16000 * u; T_ = np.tan(np.radians(6.4 - 1.0 * u) / 2)
    e, q = np.array([-.10 + .03 * u, .27]), np.array([-.02 + .22 * u, .20 - .27 * u])     # screen places of Earth and ship; the camera moves to get them
    cam = p + back * d - ((q - e)[0] * R_ + (q - e)[1] * U_) * T_ * d
    f = base(look_two(cam, p, O, tuple(q), tuple(e), scale=sc), t)
    w = _cut(S.t, S.p, t - 5 * H, t); f.tracks(w, WARM, np.linspace(0, 1.3, len(w)), 3.2); f.dot(p, size=10 + 4 * u, power=3.8, halo=.22); return f.finish(bloom=.22)


def way_home(s, sc):
    """With the free-return burn (warm) and without it (blue): both real coasts from hour 30."""
    t = keys(s, [11.0, 12.6, 13.4, 14.6, 15.8], np.array([75.0, 81, 104, 149, 158]) * H); u = smoothstep(s, 10.8, 15.8)
    f = base(look_two(orbit(S.moon(77.35 * H), keys(s, [10.9, 12.4, 15.6], [21000, 28000, 62000]), -5 - 3 * u, 8.5 + 2.5 * u), S.moon(77.35 * H), O, (.03, -.03), (.13, .37), scale=sc), 77.35 * H)
    outbound(f, .8, t1=M.T_FREE)
    for (T_, P), c, i, w in ((R["noburn"], BLUE, .6, 2.0), (R["freeret"], WARM, 1.5, 2.6)):
        f.tracks(_cut(T_, P, T_[0], t), c, i, w); q = at(t, T_, P)
        if np.isfinite(q).all(): f.dot(q, c, size=4, power=2.4, halo=.12)
        else: f.dot(P[np.isfinite(P[:, 0])][-1], WARM, size=5, power=2, halo=.15)
    return f.finish(bloom=.22)


TUG = (-95, 38, 26000, (-.10, .06), (.12, .43))      # azimuth, elevation, distance, screen places of Moon and ship
def tug(s, sc):
    """The three pulls on the ship as it nears the Moon."""
    t = keys(s, [15.0, 17.6, 20.4], np.array([71.6, 74.6, 76.6]) * H); m = S.moon(t); u = smoothstep(s, 14.8, 20.6); p = S.ship(t)
    az, el, dd, pm, pp = TUG; v0 = orbit(O, 1, az + 6 * u, el)      # an angle that spreads the three arrows apart
    cam = look_two(m + v0 * (dd * (1 - .36 * u)), m, p, pm, pp, scale=sc)
    e, mn, sn = (float(np.clip((s - x) / .2, 0, 1)) for x in (17.41, 17.68, 17.98)); f = base(cam, t)
    f.tracks(_cut(S.t, S.p, 40 * H, t), WARM, 1.0, 2.6); d = np.linalg.norm(p - cam.pos)
    for gm, q, col, k in ((398600.436233, O, (.2, .55, 1.0), e), (4902.800076, m, (.85, .9, 1.0), mn), (132712440040.944, axes(t) @ F.sun(t)[0], (1.0, .62, .1), sn)):
        v = q - p; Rq = np.linalg.norm(v); L = min(.17 * d * np.sqrt(gm / Rq ** 2 / 6e-6), .62 * (Rq - RM_ if gm < 5e3 else Rq), .34 * d) * (.25 + .75 * k); a = v / Rq; tip = p + a * L
        sd = unit(np.cross(a, tip - cam.pos)); h = .022 * d; g = np.linspace(0, 1, 24)[:, None]; w = .35 + 1.5 * k
        f.tracks([p + g * (tip - p), np.array([tip - a * h * 1.4 + sd * h * .8, tip, tip - a * h * 1.4 - sd * h * .8])], col, w, 4.5)
    f.dot(p, size=8, power=3.2, halo=.18); return f.finish(bloom=.22)


def farside(s, sc):
    """Round the far side; Earth sets behind the Moon."""
    t = keys(s, [20.31, 22.6, 25.0], np.array([77.19, 77.47, 77.80]) * H); m = S.moon(t); p = S.ship(t); u = smoothstep(s, 19.6, 24.9)
    f = base(look_two(orbit(m, 7600 + 900 * smoothstep(s, 22, 25), -2 - 17 * smoothstep(s, 21.0, 25.4), 15.9 - 6.5 * smoothstep(s, 19.9, 23)), m, O, (0, .03), (0, .6), scale=sc, fov=50), t)
    f.tracks(_cut(S.t, S.p, 70 * H, t), WARM, 1.3, 3.2); f.dot(p, size=9, power=3.6, halo=.2); return f.finish(bloom=.22)


def burn(s, sc):
    """The speed-up burn. Clock slows to the real 264 s burn, then shows the path with (warm) and without (blue)."""
    t = keys(s, [24.2, 25.4, 27.2, 29.0, 31.6], [78.3 * H, IGN, CUT, 82.0 * H, 92 * H]); m = S.moon(t); p = S.ship(t); u = smoothstep(s, 27.0, 31.4)
    d0 = p - m; away = unit(np.array([d0[1], -d0[0], 0])); w = (s - 24.1) / 7; cam = p + unit(d0) * (5000 - 2400 * w + 26500 * u) - away * (400 + 3000 * w + 7000 * u) + np.array([0, 0, 3000 - 900 * w + 17500 * u])
    f = base(look_two(cam, p, m, (.10 - .08 * u, -.03 + .03 * u), (-.12 + .02 * u, .44), scale=sc), t)
    if t > IGN: g = _cut(*R["unsped"], IGN, t); f.tracks(g, BLUE, 1.3, 2.2); f.dot(at(t, *R["unsped"]), BLUE, size=4, power=1.6 * u, halo=.08)
    f.tracks(_cut(S.t, S.p, 70 * H, t), WARM, 1.2, 3.0); k = float(np.clip((s - 25.35) / .25, 0, 1) * np.clip((27.5 - s) / .35, 0, 1))
    if k > 0:                                       # direction of the real burn; the glow only marks when it is on
        y = S.ship(BURN); a = turn(np.array([BURN]), (DV_ICRF)[None])[0]; e = np.linspace(0, 1, 20)[:, None]; L = 900 * k; tip = p + a * L
        f.tracks(p + e * (tip - p), GOLD, 2.4 * k, 4.0); sd = unit(np.cross(a, tip - cam)); f.tracks(np.array([tip - a * 170 + sd * 95, tip, tip - a * 170 - sd * 95]), GOLD, 2.4 * k, 4.0)
    f.dot(p, (1, .84, .62), size=8 + 7 * k, power=3.4 + 5 * k, halo=.2 + .15 * k); return f.finish(bloom=.22)


def swarm(s, sc):
    """The same burn 256 times: the runs drift apart. Camera follows the planned path, looking home."""
    t = keys(s, [30.6, 33.0, 37.9], np.array([80.6, 95, 136.0]) * H); p = S.ship(t); u = smoothstep(s, 30.4, 38.0); m = S.moon(t)
    ah = unit(S.ship(t + 600) - S.ship(t - 600)); d = 4300 + (t - BURN) / (55 * H) * 1100; side = unit(np.cross(ah, (0, 0, 1)))
    cam = p + ah * d + side * d * (.28 - .1 * u) + np.array([0, 0, d * .42])
    f = base(look_two(cam, p, m, (0, .06), (.02, .50), scale=sc), t)
    fan(f, BURN, t, tint=0, i=.22, w=.9); dots(f, np.ones(256, bool), t, NEUTRAL, .9, 3.4); return f.finish(bloom=.18)


def sorting(s, sc):
    """The fan arrives. Outcomes colour in, then everything but the safe runs fades. Beats 8 and 9."""
    t = keys(s, [37.2, 38.6, 40.0, 42.6, 46.0], np.array([134.0, 141.6, 143.3, 147, 160]) * H)
    k = lambda *v: keys(s, [37.0, 39.0, 41.0, 43.0, 46.4], v)
    cam = earth_view(k(196, 184, 177, 174, 170), k(20, 18, 17, 19, 23), k(52000, 38000, 33000, 31000, 27500), (k(-.13, -.12, -.10, -.07, -.05), k(.06, .07, .07, .07, .06)), (k(.10, .06, .04, .03, .02), k(.46, .47, .48, .48, .49)), t, sc)
    f = base(cam, t, moon_glow=1); g = float(np.clip((s - 42.78) / .12, 0, 1)); flash = g * float(np.exp(-max(0, s - 42.84) / .35))
    tr, tb = smoothstep(s, 37.9, 38.6), smoothstep(s, 39.4, 40.1)
    fan(f, BURN, t, red=1 - .82 * g, blue=1 - .9 * g, tint=(tr, tb), gold=g, heads=.7 * (1 - g)); outbound(f, .4 - .2 * g, w=1.5); return f.finish(bloom=.22 + .10 * flash, exposure=1 + .22 * flash)


def nudge(s, sc):
    """Close on the top of the atmosphere. Blue = as flown after the burn; it slides into the corridor as corrections are applied."""
    lam = float(smoothstep(s, 48.4, 49.05)); x = lam * 40; j = min(int(x), 39); P = NUDGE[j] * (1 - x + j) + NUDGE[j + 1] * (x - j)
    t = keys(s, [45.4, 52], np.array([142.62, 142.70]) * H); u = .5 * smoothstep(s, 45.2, 52) + .5 * float(np.clip((s - 45.4) / 6.5, 0, 1))
    i = np.argmin(np.linalg.norm(NUDGE[0], axis=1)); c = NUDGE[0][i]; v = unit(NUDGE[0][i + 1] - NUDGE[0][i - 1]); side = unit(np.cross(unit(c), v))
    c = c - v * 900; n = unit(c); cam = c + side * (5200 - 3700 * u) + n * (900 - 580 * u) - v * (700 - 300 * u)
    f = base(Camera(cam, c + v * 150 - n * 60, up=n, fov=40, scale=sc, shift=(0, .24)), t, earth=EARTH.but(ambient=EARTH.ambient * 5))
    ang = lambda q: np.arctan2(q @ side0, q @ n)    # angle along the orbit, so the band is filled straight up and down
    side0 = unit(v - n * (v @ n)); g = np.linspace(-.42, .42, 220)
    on = lambda q: np.stack([np.interp(g, ang(q), q[:, k]) for k in range(3)], 1)
    a, b = on(SHAL), on(STEP); f.tracks([a + (b - a) * w for w in np.linspace(0, 1, 26)], GOLD, .09, 3.0, smooth=False); f.tracks([a, b], GOLD, .8, 1.8)
    col = np.array(BLUE) * (1 - lam) + GOLDF * lam; over(f, on(P), col * 1.2, 1.0, 5.0); f.tracks(on(P), col, .5, 5.0)
    td = NT[i] + keys(s, [45.4, 52.0], [-185, -62]); q = at(td, NT, P); pulse = sum(float(np.exp(-((s - x) / .16) ** 2)) for x in (48.55, 49.2))
    f.dot(q, (1, .86, .66), size=10 + 7 * pulse, power=3.6 + 4 * pulse, halo=.2 + .12 * pulse); return f.finish(bloom=.24)


def landed(s, sc):
    """The corrected path ends at Earth; the camera pulls back."""
    t = keys(s, [51.4, 53.6, 57.0], np.array([140.2, Z["final_entry_t"] / H, 143.6]) * H); u = smoothstep(s, 51.2, 57.2)
    f = base(earth_view(163 + 18 * u, 24 - 7 * u, 24000 + 30000 * u, (-.05 - .05 * u, .06), (.03 + .02 * u, .49 - .02 * u), t, sc), t, moon_glow=1)
    outbound(f, .35, w=1.5); T_, P = R["real"]; t1 = float(Z["fix1_t"])
    f.tracks(_cut(T_, P, T_[0], min(t, t1)), WARM, .8, 2.6); over(f, _cut(T_, P, t1, t), GOLDF, 1.0, 3.4); q = at(t, T_, P)
    f.dot(q if np.isfinite(q).all() else P[np.isfinite(P[:, 0])][-1], (1.0, .62, .15), size=8, power=3, halo=.2); return f.finish(bloom=.22)


def closing(s, sc):
    """Back to the opening frame, exactly, so it loops."""
    return opener(-(D - s) * .9, sc, clock=keys(s, [55.8, D], np.array([131.5, 138.6]) * H))


CUTS = ((opener, 6.25), (lifeboat, 11.25), (way_home, 15.35), (tug, 20.31), (farside, 24.45), (burn, 31.0), (swarm, 37.5), (sorting, 45.75), (nudge, 51.6), (landed, 56.2), (closing, 99))
HARD, XF = {20.31}, .6                              # the swoosh cue is a straight cut; the rest dissolve in the pauses
DV_ICRF = None


def _dv():
    from apollo13 import Core
    r = np.loadtxt(ROOT / "results/dispersion.cfg", dtype=str, delimiter="=", comments="#"); c = {a.strip(): b.strip() for a, b in r}
    y = np.array(c["state"].split(), float); d = np.array(c["dv_lvlh"].split(), float); v = Core(str(ROOT / "data/ephemeris.csv")).lvlh_axes(BURN, y).T @ d; return v / np.linalg.norm(v)
DV_ICRF = _dv()


def picture_at(s, sc=1.0):
    for (g, c), nxt in zip(CUTS, CUTS[1:] + (None,)):
        h = 0 if c in HARD else XF / 2
        if s < c - h: return g(s, sc)
        if s < c + h: a = float(smoothstep(s, c - h, c + h)); return cv2.addWeighted(g(s, sc), 1 - a, nxt[0](s, sc), a, 0)


def final(i, sc=1.0):
    s = i / FPS; im = picture_at(s, sc)
    if sc != 1: im = cv2.resize(im, (1080, 1920), interpolation=cv2.INTER_LINEAR)
    return reel_text.apply(im, s)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--still", nargs="*", type=float); ap.add_argument("--scale", type=float, default=1.0); ap.add_argument("--sheet"); ap.add_argument("--guides", action="store_true"); ap.add_argument("--max-seconds", type=float); a = ap.parse_args()
    if a.still:
        L = []
        for s in a.still:
            im = final(min(round(s * FPS), N - 1), a.scale)[..., ::-1].copy()
            if a.guides: cv2.rectangle(im, (0, 285), (1079, 1635), (90, 90, 90), 2); cv2.rectangle(im, (930, 1000), (1079, 1635), (60, 60, 160), 2)
            L.append(cv2.resize(im, (540, 960), interpolation=cv2.INTER_AREA) if a.sheet else im)
        if a.sheet: cv2.imwrite(a.sheet, np.hstack(L))
        else: [cv2.imwrite(str(HERE / f"stills/reel_{s:05.2f}.png"), im) for s, im in zip(a.still, L)]
    else:
        tag = file_tag(*[HERE / x for x in ("reel.py", "reel_text.py", "reel_text.json", "reel_beats.json", "paint.py", "scene.py", "engine.py")], ROOT / "build/reel_paths.npz")
        print("done" if render_video(final, N, str(HERE / "reel_silent.mp4"), tag, fps=FPS, max_seconds=a.max_seconds) else "run again to resume")
