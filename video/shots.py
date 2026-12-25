"""Camera paths and per-frame render input -> video/build/frames.bin. Car position, speed, forces and lines all come
from results/; only the camera is authored."""
import json, os, struct, sys
import numpy as np
from scipy.interpolate import CubicSpline

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FPS = 30
T = np.genfromtxt(f"{ROOT}/data/processed/track.csv", delimiter=",", names=True)
C, N, Z, S = np.c_[T["x"], T["y"]], np.c_[T["nx"], T["ny"]], T["z"] + .05, T["s"]; LEN = S[-1] + S[1]
b = open(f"{ROOT}/results/iterations.bin", "rb").read(); NI, NN = struct.unpack("<2i", b[:8]); IT = np.frombuffer(b[8:], "<f4").reshape(NI, NN, 2)
CAR = json.load(open(f"{ROOT}/data/car.json"))
FIELDS = 58


class Lap:
    """Replay of one saved iteration: position, heading and tire force as functions of lap time."""
    def __init__(self, k):
        k_ = np.r_[S, LEN]; sp = lambda a: CubicSpline(k_, np.concatenate([a, a[:1]]), bc_type="periodic")
        u = np.linspace(0, LEN, 8 * NN, endpoint=False); nn = sp(N)(u); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        self.s = u; self.P = P = np.c_[sp(C)(u) + nn * sp(IT[k, :, 0].astype(float))(u)[:, None], sp(Z)(u)]; self.v = np.interp(u, k_, np.r_[IT[k, :, 1], IT[k, 0, 1]])
        q = np.roll(P, -1, 0) - P; ds = np.hypot(q[:, 0], q[:, 1]); self.t = np.r_[0, np.cumsum(2 * ds / (self.v + np.roll(self.v, -1)))]; self.T = self.t[-1]; self.d = np.r_[0, np.cumsum(ds)]
        w = 6; t2 = np.roll(P, -w, 0) - np.roll(P, w, 0); h = np.unwrap(np.arctan2(t2[:, 1], t2[:, 0])); self.h = np.r_[h, h[0] + round((h[-1] - h[0]) / (2 * np.pi)) * 2 * np.pi]
        self.grade = np.arctan2(t2[:, 2], np.hypot(t2[:, 0], t2[:, 1]))
        d2 = lambda a: np.r_[a, a, a]; D = np.r_[self.d[:-1] - self.d[-1], self.d[:-1], self.d[:-1] + self.d[-1]]; n = len(u); wr = self.h[-1] - self.h[0]
        H = np.r_[h - wr, h, h + wr]; e = 1.; g = lambda a, x: np.interp(x, D, a); x = self.d[:-1]
        self.k = (g(H, x + e) - g(H, x - e)) / (2 * e); self.ax = (g(d2(self.v), x + e)**2 - g(d2(self.v), x - e)**2) / (4 * e); self.ay = self.v**2 * self.k
    def time_at(self, s):
        return float(np.interp(s, np.r_[self.s, LEN], self.t))
    def pose(self, t):
        t = t % self.T; g = lambda a: float(np.interp(t, self.t, np.r_[a, a[0]])); d = float(np.interp(t, self.t, self.d))
        return dict(p=np.array([g(self.P[:, 0]), g(self.P[:, 1]), g(self.P[:, 2])]), yaw=float(np.interp(t, self.t, self.h)), pitch=g(self.grade), v=g(self.v),
                    spin=d / .36 % (2 * np.pi), steer=float(np.clip(np.arctan(3.4 * g(self.k)), -.45, .45)), ax=g(self.ax), ay=g(self.ay))


def limits(v):
    """Semi-axes of the friction ellipse (longitudinal, lateral) as accelerations, same formula as src/car.hpp."""
    n = CAR["mass_kg"] * CAR["g"] + .5 * CAR["rho_air"] * CAR["ClA_m2"] * v * v; f = (n / 4 - CAR["Fz1_N"]) / (CAR["Fz2_N"] - CAR["Fz1_N"])
    return [(CAR[f"mu_{a}_at_Fz1"] + f * (CAR[f"mu_{a}_at_Fz2"] - CAR[f"mu_{a}_at_Fz1"])) * n / CAR["mass_kg"] for a in "xy"]


def tire_accel(ps):
    """Tire force / mass: path acceleration plus what drag and rolling resistance take."""
    v = ps["v"]; n = CAR["mass_kg"] * CAR["g"] + .5 * CAR["rho_air"] * CAR["ClA_m2"] * v * v
    return ps["ax"] + (.5 * CAR["rho_air"] * CAR["CdA_m2"] * v * v + CAR["Crr"] * n) / CAR["mass_kg"], ps["ay"]


def pack(cam, tgt, fov, pcam, ptgt, pfov, shutter=.5, car=None, it=NI - 1, width=.55, minpx=1.6, glow=1., alpha=1., ghosts=(), ell=None, dim=1., shade=0., pulse=-1., reveal=None, lamps=0., ref=None):
    p = car or dict(p=[0, 0, 0], yaw=0, pitch=0, spin=0, steer=0); g = (list(ghosts) + [(0, 0)] * 8)[:8]
    a = [*cam, *tgt, fov, *pcam, *ptgt, pfov, shutter, car is not None, *p["p"], p["yaw"], p["pitch"], p["spin"], p["steer"],
         it, width, minpx, glow, alpha, *[q for h in g for q in h], *(ell or [0, 1, 1, 0, 0]), dim, shade, pulse, *(reveal or (0, 9e9)), lamps, *((1, *ref) if ref else (0, 1, 1))]
    assert len(a) == FIELDS + 0, (len(a), FIELDS); return struct.pack(f"<{len(a)}f", *[float(x) for x in a])


def still(path, W=540, H=675, spp=4, **k):
    import subprocess; from PIL import Image
    f = f"{HERE}/build/still.bin"; open(f, "wb").write(pack(pcam=k["cam"], ptgt=k["tgt"], pfov=k["fov"], shutter=0, **k))
    r = subprocess.run([f"{HERE}/build/render", f"{HERE}/build/scene.bin", f"{ROOT}/results/iterations.bin", f, str(W), str(H), "0", "1", str(spp)], capture_output=True)
    assert r.returncode == 0, r.stderr.decode(); Image.frombytes("RGB", (W, H), r.stdout).save(path)


def rel(ps, f, l, u):
    """Point given in the car's frame: forward, left, up."""
    c, s = np.cos(ps["yaw"]), np.sin(ps["yaw"]); return ps["p"] + np.array([f * c - l * s, f * s + l * c, u])


def ease(x):
    x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)


def smooth_pose(L, t, w=.35):
    """Chase rig: heading averaged over a short window so the camera swings gently."""
    q = [L.pose(t + d) for d in np.linspace(-w, w, 9)]; y = np.unwrap([p["yaw"] for p in q]); r = L.pose(t); return dict(r, yaw=float(y.mean()))


SCALE = .29                                               # metres drawn per m/s^2 in the friction beat
CUTS = [0, 126, 276, 441, 537, 606, 705]                  # opener, grip, search, hairpin chase, harbor chase, end card


def morph_schedule(n, lo=1190, hi=1440, step=.04):
    """Spread the saved iterations over n frames so the line moves at an even pace: a new key each time it has
    moved by `step` metres (rms) since the last key, equal time per key."""
    m = (S > lo) & (S < hi); keys = [0]
    for i in range(1, NI):
        if np.sqrt(((IT[i, m, 0] - IT[keys[-1], m, 0])**2).mean()) > step: keys.append(i)
    if keys[-1] != NI - 1: keys.append(NI - 1)
    return np.interp(np.linspace(0, len(keys) - 1, n), np.arange(len(keys)), keys)


def camera(f):
    """Returns the render arguments of frame f (without the previous camera)."""
    A, B, D = LAPS; i = int(np.searchsorted(CUTS, f, "right")) - 1; x = (f - CUTS[i]) / (CUTS[i + 1] - CUTS[i]); t = (f - CUTS[i]) / FPS
    if i == 0:
        tt = A.time_at(2392) + t; r = smooth_pose(A, tt); e = ease(x * 1.05)
        return dict(car=A.pose(tt), cam=rel(r, -7.2 - 6 * e, -2.3 + 3.0 * e, 3.3 + 5.5 * e), tgt=rel(r, 9 + 8 * e, 1.6 - 1.2 * e, 1.0 - .8 * e), fov=62, width=.40, shade=.35)
    if i in (1, 2):
        g = (f - CUTS[1]) / (CUTS[3] - CUTS[1]); u = ease((g - .40) / .30)
        tt = B.time_at(1262) + (f - CUTS[1]) / FPS; r = B.pose(min(tt, B.time_at(1262) + 5.0)); q = smooth_pose(B, tt, 1.2)["p"]; q = q if i == 1 else smooth_pose(B, B.time_at(1262) + 5.0, 1.2)["p"]
        c0, t0 = q * [.6, .6, 1] + np.array([410, 418, 0]) * [.4, .4, 0] + [16 - 6 * g, -26 + 4 * g, 25], q * [.6, .6, 1] + np.array([410, 418, 0]) * [.4, .4, 0] + [0, 8.5, 2]
        h = np.clip((g - .45) / .55, 0, 1); a = np.radians(-84 - 42 * h); t1 = np.array([404, 459, 16.]); c1 = t1 + [88 * np.cos(a), 88 * np.sin(a), 124 - 8 * h]
        k = dict(cam=c0 * (1 - u) + c1 * u, tgt=t0 * (1 - u) + t1 * u + 15 * u * np.array([-np.cos(a), -np.sin(a), 0]), fov=50, shade=.80)
        if i == 1:
            v = tire_accel(r); lim = limits(r["v"]); on = min(1, t * 3)
            return dict(k, car=r, it=0, width=.40, ell=[on, lim[0] * SCALE, lim[1] * SCALE, v[0] * SCALE, v[1] * SCALE])
        j = f - CUTS[2]; it = MORPH[min(j, len(MORPH) - 1)]; gh = [(h, .20 * min(1, max(0, (it - h) / (4 + .25 * h)))) for h in GHOSTS if it > h]
        return dict(k, it=it, width=.40 + .35 * u, ghosts=gh, glow=1.5)
    if i == 3:
        tt = D.time_at(1247) + t; r = smooth_pose(D, tt, .45); return dict(car=D.pose(tt), cam=rel(r, -7.0, 1.2, 3.4), tgt=rel(r, 7, 0, .1), fov=64, width=.40, shade=.35)
    if i == 4:
        tt = D.time_at(2050) + t; r = smooth_pose(D, tt, .30); return dict(car=D.pose(tt), cam=rel(r, -8.0 - 2 * x, -2.2 + .8 * x, 3.2 + 1.2 * x), tgt=rel(r, 9, .8, .5), fov=64, width=.40, shade=.35)
    e = ease(.25 + .75 * x) ; a = np.radians(-84 + 8 * x); d = 1330 - 90 * e; o = np.array([110, 95, 0.])
    return dict(cam=o + [d * np.cos(a) * .80, d * np.sin(a) * .80, d * .80], tgt=o + [0, 0, 0], fov=54, width=3.0, minpx=4.6, shade=.55, pulse=float(np.interp(((.62 + t * 23 / LAPS[0].T) % 1) * LAPS[0].T, LAPS[0].t, np.r_[LAPS[0].s, LEN])))


GHOSTS = [0, 3, 12, 60, 130, 260, 480]
LAPS = (Lap(NI - 1), Lap(0), Lap(NI - 1)); MORPH = morph_schedule(CUTS[3] - CUTS[2] - 24)


def frame(f):
    k = camera(f); i = int(np.searchsorted(CUTS, f, "right")) - 1; pf = f - 1 if f - 1 >= CUTS[i] else f; p = camera(pf); return dict(k, pcam=p["cam"], ptgt=p["tgt"], pfov=p["fov"], shutter=.5 if pf != f else 0)


if __name__ == "__main__":
    with open(f"{HERE}/build/frames.bin", "wb") as fh:
        for f in range(CUTS[-1]): fh.write(pack(**frame(f)))
    print("frames", CUTS[-1], "seconds", CUTS[-1] / FPS)
