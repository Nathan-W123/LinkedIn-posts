"""Numbers quoted in the post: class counts, smallest harmful burn error, error growth, input-rounding spread,
model sensitivity (Moon/Sun/J2/tolerance). Reads results/baseline.json + dispersion csv; writes results/analysis.json."""
import csv, json, sys
from collections import Counter
import numpy as np
from scipy.optimize import brentq, minimize
from baseline import ROOT, F, M, S, T, END, coast, kick_moon, kick_earth, nominal, core

N = nominal(); y3, dv = N["y3"], N["dv2"] * F.FT          # km/s
L = core.lvlh_axes(M.T_SPEED, y3)
home = lambda e, **k: coast(M.T_SPEED, np.r_[y3[:3], y3[3:] + L.T @ (dv + np.asarray(e) * 1e-3)], END, **k)   # e in m/s
peri = lambda e, **k: home(e, **k).return_perigee.altitude
out = {}

# --- counts
for name in ("dispersion", "dispersion_tight"):
    r = list(csv.DictReader(open(ROOT / f"results/{name}.csv")))[1:]
    pa = np.array([float(x["perigee_alt_km"]) for x in r])
    out[name] = dict(Counter(x["class"] for x in r), n=len(r), perigee_km_min=pa.min(), perigee_km_max=pa.max())

# --- perigee altitude at the class edges, found on the worst-direction line
g = np.array([(peri(e) - peri(-e)) / 2e-2 for e in np.eye(3) * 1e-2])         # km per m/s
w = g / np.linalg.norm(g); u = dv / np.linalg.norm(dv); out["perigee_km_per_ms"] = dict(lvlh=g.tolist(), worst=float(np.linalg.norm(g)))
def fpa(s, d): q = home(s * d); return q.entry.fpa_deg if q.entry else 0.0
def edge(d):                                    # signed sizes (m/s) along unit direction d where the class changes
    sg = 1 if g @ d > 0 else -1
    top = 60 if abs(g @ d) < 40 else 4
    miss = brentq(lambda s: peri(s * sg * d) - 121.92, 0, top, xtol=1e-5)
    sh = brentq(lambda s: fpa(s, sg * d) - M.SHALLOW, 0, miss * 0.99, xtol=1e-5)
    st = brentq(lambda s: fpa(s, -sg * d) - M.STEEP, 0, 20, xtol=1e-5)
    return dict(to_shallow_ms=sh, to_miss_ms=miss, to_steep_ms=st)
V = float(np.linalg.norm(dv) * 1e3)
out["burn_ms"] = V
out["worst_direction"] = edge(w) | dict(direction_lvlh=w.tolist())
r = minimize(lambda e: e @ e, w * out["worst_direction"]["to_miss_ms"], constraints=dict(type="eq", fun=lambda e: (peri(e) - 121.92) / 100), method="SLSQP")
out["worst_direction"]["to_miss_ms_optimised"] = float(np.sqrt(r.fun))
out["size_only"] = edge(u); out["size_only"]["percent"] = {k: v / V * 100 for k, v in out["size_only"].items()}
p = w - (w @ u) * u; p /= np.linalg.norm(p)
out["pointing_only_worst_plane"] = edge(p); out["pointing_only_worst_plane"]["degrees"] = {k: float(np.degrees(np.arctan(v / V))) for k, v in out["pointing_only_worst_plane"].items() if k.endswith("_ms")}
out["worst_direction"]["percent"] = {k: v / V * 100 for k, v in out["worst_direction"].items() if k in ("to_shallow_ms", "to_miss_ms", "to_steep_ms")}

# --- error growth: position block of the state-transition matrix, dr(t) = Phi_rv(t, t_burn) dv
ts = np.arange(M.T_SPEED, home([0, 0, 0], stop_at_entry=True).entry.t, 600.0)
base = home([0, 0, 0], sample_times=ts).samples[:, :3]
Phi = np.stack([(home(1e-2 * e, sample_times=ts).samples[:, :3] - home(-1e-2 * e, sample_times=ts).samples[:, :3]) / 2e-2 for e in np.eye(3)], -1)
e = 0.5 * w; lin = Phi @ e; true = home(e, sample_times=ts).samples[:, :3] - base
i = len(ts) - 7                                 # one hour before entry
out["growth"] = {"km_per_ms_at_h": {str(h): float(np.linalg.norm(Phi[int(h * 6)], 2)) for h in (1, 12, 24, 48, 60)},
                 "one_hour_before_entry": dict(linear_km=float(np.linalg.norm(lin[i])), full_km=float(np.linalg.norm(true[i])))}

# --- how much of the unfitted match is luck? redraw the last printed digit of the 30:40 row and of the radioed burn
rng = np.random.default_rng(1); row = M.ROWS["mcc2_cut"]; half = np.array([.005, .005, .005, .05, .0005, .0005]); P = []; A = []
for _ in range(300):
    y = F.report_state(row[0], row[1], *(np.array(row[2:]) + rng.uniform(-half, half)))
    y = coast(row[1], y, M.T_FREE).y_stop
    q = coast(M.T_FREE, kick_earth(y, M.FREE_RETURN_DV + rng.uniform(-.05, .05, 3)), END)
    P.append(q.moon.distance - F.RM)
out["perilune_rounding_spread_km"] = dict(mean=float(np.mean(P)), sd=float(np.std(P)), p2_5=float(np.percentile(P, 2.5)), p97_5=float(np.percentile(P, 97.5)))

# --- model sensitivity of the nominal
q0 = home([0, 0, 0]); d = {}
for name, k in dict(earth_J2=dict(j2=True), no_sun=dict(sun=False)).items():
    q = home([0, 0, 0], **k); d[name] = dict(perigee_km=q.return_perigee.altitude, fpa=q.entry.fpa_deg if q.entry else None)
d["nominal"] = dict(perigee_km=q0.return_perigee.altitude, fpa=q0.entry.fpa_deg)
d["rtol_convergence_perigee_m"] = {f"{r:g}": abs(core.coast(M.T_SPEED, np.r_[y3[:3], y3[3:] + L.T @ dv], END, rtol=r, stop_at_entry=False).return_perigee.altitude - core.coast(M.T_SPEED, np.r_[y3[:3], y3[3:] + L.T @ dv], END, rtol=3e-14, stop_at_entry=False).return_perigee.altitude) * 1e3 for r in (1e-7, 1e-8, 1e-9, 1e-10, 1e-11, 1e-12, 1e-13)}
out["sensitivity"] = d
(ROOT / "results/analysis.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
