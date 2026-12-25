"""Real simulation output -> the frame that turns with the Moon (Earth at 0, Moon always on +X, orbit normal +Z).
Rigid rotation only, no rescaling. Everything the renderer draws comes from here."""
import csv, json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "data"), str(ROOT / "src")]
import frames as F, mission as M


def axes(t):
    """ICRF -> turning frame, rows X (to Moon), Y (along its motion), Z."""
    m, mv = F.moon(t); x = m / np.linalg.norm(m); z = np.cross(m, mv); z /= np.linalg.norm(z)
    return np.array([x, np.cross(z, x), z])


def turn(t, p):
    """Positions p (N,3) or (runs,N,3) at times t (N) -> turning frame. Axes interpolated from a 600 s table."""
    g = np.arange(min(t[0], t[-1]) - 600, max(t[0], t[-1]) + 1200, 600.0); A = np.array([axes(x) for x in g])
    f = (t - g[0]) / 600; i = f.astype(int); f = (f - i)[:, None, None]
    return np.einsum("nij,...nj->...ni", A[i] * (1 - f) + A[i + 1] * f, p)


class Scene:
    def __init__(s):
        z = np.load(ROOT / "results/nominal_path.npz")
        s.t = np.concatenate([z[k + "_t"] for k in ("out0", "out", "mcc2", "free", "home")]); y = np.concatenate([z[k + "_y"] for k in ("out0", "out", "mcc2", "free", "home")])
        s.p = turn(s.t, y[:, :3])
        meta = json.loads((ROOT / "build/dispersion_tracks.f32.json").read_text())
        trk = np.fromfile(ROOT / "build/dispersion_tracks.f32", "<f4").reshape(meta["shape"]).astype(float)
        s.ft = meta["t0"] + meta["step"] * np.arange(trk.shape[1])
        s.fan = turn(s.ft, trk[1:])
        r = list(csv.DictReader(open(ROOT / "results/dispersion.csv")))[1:]
        s.cls = np.array([x["class"] for x in r]); s.perigee_t = np.array([float(x["perigee_time_s"]) for x in r]); s.entry_t = np.array([float(x["entry_time_s"]) for x in r])

    def ship(s, t):
        return np.array([np.interp(t, s.t, s.p[:, k]) for k in range(3)])

    @staticmethod
    def moon(t): return np.array([np.linalg.norm(F.moon(t)[0]), 0, 0])
    @staticmethod
    def sun(t): v = axes(t) @ F.sun(t)[0]; return v / np.linalg.norm(v)
    @staticmethod
    def earth_M(t): return F.earth_matrix(t) @ axes(t).T
    @staticmethod
    def moon_M(t): return F.moon_matrix(t) @ axes(t).T
