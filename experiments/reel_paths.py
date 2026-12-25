"""Extra real paths for the Instagram Reel -> build/reel_paths.npz (rebuildable, not kept in the repo).
All are coasts of documented states; the fan repeats the 256 runs of results/dispersion.csv with finer steps near Earth."""
import csv, json
import numpy as np
from baseline import ROOT, F, M, S, T, END, coast, kick_moon, kick_earth, nominal, core

H = 3600.0
out = {}
N = nominal(); y3, dv = N["y3"], N["dv2"] * F.FT; L = core.lvlh_axes(M.T_SPEED, y3)
def steps(a, b):                       # fine steps close to Earth, coarse elsewhere
    g = np.unique(np.r_[np.arange(a, b, 240.0), np.arange(max(a, 137 * H), min(b, 147 * H), 20.0), b]); return g[(g >= a) & (g <= b)]
def put(name, t0, y0, t1, t=None):     # samples; the exact entry state replaces the first sample after entry
    t = steps(t0, t1) if t is None else t
    q = coast(t0, y0, t1, sample_times=t, stop_at_entry=True); p = q.samples[:, :3]
    if q.entry is not None:
        i = np.searchsorted(t, q.entry.t); t = t.copy(); t[i] = q.entry.t; p[i] = q.entry.state[:3]; p[i + 1:] = np.nan
    out[name + "_t"], out[name + "_p"] = t, p; return q

y1 = coast(T["mcc2_cut"], S["mcc2_cut"], M.T_FREE).y_stop
put("noburn", M.T_FREE, y1, 175 * H, np.arange(M.T_FREE, 175 * H, 60.0))                    # had they not made the free-return burn
put("freeret", M.T_FREE, kick_earth(y1, M.FREE_RETURN_DV), 160 * H, np.arange(M.T_FREE, 160 * H, 60.0))
put("unsped", T["speed_ign"], S["speed_ign"], 110 * H, np.arange(T["speed_ign"], 110 * H, 60.0))  # without the speed-up burn

# as flown -> first correction -> second. In-between members start from states between the coast and the documented row.
t = np.r_[np.arange(T["speed_cut"], 140 * H, 300.0), np.arange(140 * H, 145 * H, 10.0)]
put("flown", T["speed_cut"], S["speed_cut"], 145 * H, t)
a = coast(T["speed_cut"], S["speed_cut"], T["mcc3_cut"]).y_stop; fam = []
t = np.arange(141.5 * H, 144 * H, 10.0)
for lam in np.linspace(0, 1, 41):
    y = a + lam * (S["mcc3_cut"] - a); q = coast(T["mcc3_cut"], y, 145 * H, sample_times=t); fam.append(q.samples[:, :3])   # no stop: vacuum path
out["nudge_t"], out["nudge_p"] = t, np.array(fam)
q = coast(T["mcc4_cut"], S["mcc4_cut"], 145 * H, sample_times=t, stop_at_entry=True); p = q.samples[:, :3]
i = np.searchsorted(t, q.entry.t); p[i] = q.entry.state[:3]; p[i + 1:] = np.nan; out["final_p"], out["final_entry_t"] = p, q.entry.t
q = coast(T["mcc3_cut"], S["mcc3_cut"], 145 * H); out["first_fix_entry_fpa"] = q.entry.fpa_deg

# the flown trip home in three documented legs: burn cutoff -> first correction -> second correction -> entry
rt = np.r_[np.arange(T["speed_cut"], 140 * H, 300.0), np.arange(140 * H, 143 * H, 10.0)]; rp = np.full((len(rt), 3), np.nan)
for k, end in (("speed_cut", T["mcc3_cut"]), ("mcc3_cut", T["mcc4_cut"]), ("mcc4_cut", 143 * H)):
    on = (rt >= T[k]) & (rt < end); q = coast(T[k], S[k], end, sample_times=rt[on], stop_at_entry=True); rp[on] = q.samples[:, :3]
i = np.searchsorted(rt, q.entry.t); rt[i] = q.entry.t; rp[i] = q.entry.state[:3]; out["real_t"], out["real_p"], out["fix1_t"] = rt, rp, T["mcc3_cut"]

# corridor edges, as vacuum paths, from the worst-direction limits in results/analysis.json
w = json.loads((ROOT / "results/analysis.json").read_text())["worst_direction"]; d = np.array(w["direction_lvlh"]) * 1e-3
for n, e in (("edge_shallow", w["to_shallow_ms"] * d), ("edge_steep", -w["to_steep_ms"] * d)):
    out[n + "_p"] = coast(M.T_SPEED, np.r_[y3[:3], y3[3:] + L.T @ (dv + e)], 145 * H, sample_times=t).samples[:, :3]

rows = list(csv.DictReader(open(ROOT / "results/dispersion.csv")))[1:]; t = steps(M.T_SPEED, 175 * H); P = []; E = []
for r in rows:
    e = np.array([float(r[k]) for k in ("dvx_err", "dvy_err", "dvz_err")]) * 1e-3
    q = coast(M.T_SPEED, np.r_[y3[:3], y3[3:] + L.T @ (dv + e)], 175 * H, sample_times=t, stop_at_entry=True); p = q.samples[:, :3]; te = np.nan
    kind = "miss" if q.entry is None else "steep" if q.entry.fpa_deg < M.STEEP else "shallow" if q.entry.fpa_deg > M.SHALLOW else "safe"
    assert kind == r["class"], (r["run"], kind)
    if kind == "shallow": p = coast(M.T_SPEED, np.r_[y3[:3], y3[3:] + L.T @ (dv + e)], 175 * H, sample_times=t).samples[:, :3]
    elif kind != "miss": i = np.searchsorted(t, q.entry.t); p[i] = q.entry.state[:3]; p[i + 1:] = np.nan; te = q.entry.t
    P.append(p); E.append(te)
out.update(fan_t=t, fan_p=np.array(P, np.float32), fan_entry=np.array(E), fan_cls=np.array([r["class"] for r in rows]))
np.savez(ROOT / "build/reel_paths.npz", **out); print({k: np.shape(v) for k, v in out.items()})
