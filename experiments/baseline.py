"""1) Checks with NOTHING fitted: documented state + documented burn -> compare with documented outcome.
2) The nominal path used for the 256 runs, with its one small fitted trim printed and saved.
Writes results/baseline.json, results/nominal_path.npz and results/dispersion*.cfg."""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "data")]
import frames as F, mission as M
from apollo13 import Core

core = Core(str(ROOT / "data/ephemeris.csv"))
S = {k: F.report_state(*r) for k, r in M.ROWS.items()}
T = {k: r[1] for k, r in M.ROWS.items()}
END = 200 * 3600.0


def coast(t0, y, t1, **k):
    k.setdefault("stop_at_entry", False)
    return core.coast(t0, y, t1, rtol=1e-13, **k)


def kick_earth(y, dv_fps):
    r, v = y[:3], y[3:]; Z = -r / np.linalg.norm(r); h = np.cross(r, v); Y = -h / np.linalg.norm(h)
    out = y.copy(); out[3:] += np.array([np.cross(Y, Z), Y, Z]).T @ (np.asarray(dv_fps) * F.FT); return out


def kick_moon(t, y, dv_fps):
    out = y.copy(); out[3:] += core.lvlh_axes(t, y).T @ (np.asarray(dv_fps) * F.FT); return out


def summary(q):
    d = {}
    if q.moon.interior: d.update(perilune_km=q.moon.distance - F.RM, perilune_t=q.moon.t)
    if q.return_perigee: d.update(perigee_nmi=q.return_perigee.altitude / F.NMI, perigee_t=q.return_perigee.t)
    d["entry"] = None if q.entry is None else dict(t=q.entry.t, fpa=q.entry.fpa_deg, speed_fps=q.entry.speed / F.FT)
    return d


def unfitted(**k):
    out = {}
    out["A_before_free_return"] = summary(coast(T["mcc2_cut"], S["mcc2_cut"], END, **k))
    y = coast(T["mcc2_cut"], S["mcc2_cut"], M.T_FREE, **k).y_stop
    out["B_free_return_as_radioed"] = summary(coast(M.T_FREE, kick_earth(y, M.FREE_RETURN_DV), END, **k))
    y = coast(T["speed_ign"], S["speed_ign"], M.T_SPEED, **k).y_stop
    out["C_speed_up_as_radioed"] = summary(coast(M.T_SPEED, kick_moon(M.T_SPEED, y, M.SPEED_UP_DV), END, **k))
    out["D_speed_up_as_flown"] = summary(coast(T["speed_cut"], S["speed_cut"], END, **k))
    out["E_after_last_correction"] = summary(coast(T["mcc4_cut"], S["mcc4_cut"], END, **k))
    y = coast(T["speed_ign"], S["speed_ign"], T["speed_cut"], **k).y_stop
    out["F_speed_up_dv_from_states_fps"] = float(np.linalg.norm(S["speed_cut"][3:] - y[3:]) / F.FT)
    return out


def nominal(**k):
    """Leg 1 (nothing fitted): documented 30:40 state -> radioed free-return burn -> round the Moon.
    Leg 2: documented 79:27:39 state (what tracking said two hours after closest approach) -> radioed speed-up
    burn plus the smallest trim that gives the mission's target entry angle. That trim is the ONLY fitted quantity.
    Leg 2 run backwards stays within ~60 km of leg 1 from hour 61 to 78, so the renderer draws leg 2 backwards."""
    y1 = coast(T["mcc2_cut"], S["mcc2_cut"], M.T_FREE, **k).y_stop
    y2 = kick_earth(y1, M.FREE_RETURN_DV)
    y3 = coast(T["speed_ign"], S["speed_ign"], M.T_SPEED, **k).y_stop
    home = lambda x: coast(M.T_SPEED, kick_moon(M.T_SPEED, y3, M.SPEED_UP_DV + x), END, **k)
    x = np.zeros(3)
    want = None
    for goal in ("perigee", "angle"):          # perigee first: it exists even when the path misses
        for _ in range(8):
            if goal == "perigee": f = lambda x: home(x).return_perigee.altitude; want = 37.0
            else: f = lambda x: home(x).entry.fpa_deg; want = M.TARGET
            f0 = f(x); g = np.array([(f(x + 1e-3 * e) - f0) / 1e-3 for e in np.eye(3)])
            x = x + g * (want - f0) / (g @ g)
    before = summary(home(np.zeros(3)))
    return dict(y1=y1, y2=y2, y3=y3, x2=x, before=before, dv2=M.SPEED_UP_DV + x)


if __name__ == "__main__":
    U = unfitted(); N = nominal()
    pre = coast(M.T_FREE, N["y2"], END); back = coast(T["speed_ign"], S["speed_ign"], M.T_FREE)
    gap = {}
    for h in (61.6, 65, 70, 75, 77, 77.35, 78, T["speed_ign"] / 3600):
        a = coast(M.T_FREE, N["y2"], h * 3600).y_stop
        b = S["speed_ign"] if h * 3600 == T["speed_ign"] else coast(T["speed_ign"], S["speed_ign"], h * 3600).y_stop
        gap[f"{h:.2f}"] = [float(np.linalg.norm((a - b)[:3])), float(np.linalg.norm((a - b)[3:]) * 1e3)]
    post = coast(M.T_SPEED, kick_moon(M.T_SPEED, N["y3"], N["dv2"]), END)
    ms = 0.3048
    J = dict(unfitted=U, unfitted_with_J2=unfitted(j2=True), documented=M.DOC,
             nominal=dict(speed_up_trim_ms=(N["x2"] * ms).tolist(), speed_up_trim_norm_ms=float(np.linalg.norm(N["x2"]) * ms),
                          before_trim=N["before"],
                          speed_up_dv_ms=float(np.linalg.norm(N["dv2"]) * ms),
                          free_return_only=summary(pre), leg2_backwards=summary(back), leg1_minus_leg2_km_ms_by_hour=gap, after_speed_up=summary(post)))
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/baseline.json").write_text(json.dumps(J, indent=1))
    # nominal path at 60 s for the renderer; the legs before hour 30 (documented S-IVB
    # separation state, run back to the end of the translunar burn and on to hour 30) are context only
    legs = {}
    def leg(n, t0, y, t1):
        t = np.append(np.arange(t0, t1, 60.0), t1); legs[n + "_t"] = t; legs[n + "_y"] = coast(t0, y, t1, sample_times=t).samples
    t0 = F.get(2, 41, 47.2)                  # end of the translunar burn; run the separation state back to it
    leg("out0", t0, coast(T["sivb_sep"], S["sivb_sep"], t0).y_stop, T["sivb_sep"])
    leg("out", T["sivb_sep"], S["sivb_sep"], T["mcc2_ign"])
    leg("mcc2", T["mcc2_cut"], S["mcc2_cut"], M.T_FREE)
    t = np.append(np.arange(M.T_FREE, M.T_SPEED, 60.0), M.T_SPEED); back_y = np.empty((len(t), 6)); pre_burn = t < T["speed_ign"]
    back_y[pre_burn] = coast(T["speed_ign"], S["speed_ign"], M.T_FREE, sample_times=t[pre_burn][::-1]).samples[::-1]
    back_y[~pre_burn] = coast(T["speed_ign"], S["speed_ign"], M.T_SPEED, sample_times=t[~pre_burn]).samples
    legs["free_t"], legs["free_y"] = t, back_y
    leg("home", M.T_SPEED, kick_moon(M.T_SPEED, N["y3"], N["dv2"]), post.entry.t)
    np.savez_compressed(ROOT / "results/nominal_path.npz", **legs)
    for name, mag, ang in (("dispersion", 0.01, 1.0), ("dispersion_tight", 0.001, 0.1)):
        (ROOT / f"results/{name}.cfg").write_text(f"""ephemeris = data/ephemeris.csv
t0 = {M.T_SPEED!r}
t_burn = {M.T_SPEED!r}
state = {' '.join(repr(float(v)) for v in N['y3'])}
dv_lvlh = {' '.join(repr(float(v)) for v in N['dv2'] * F.FT)}
n_runs = 256
sigma_mag = {mag}
sigma_dir_deg = {ang}
seed = 13
rtol = 1e-13
t_end = 720000
corridor_shallow_deg = {M.SHALLOW}
corridor_steep_deg = {M.STEEP}
sample_start = {M.T_SPEED!r}
sample_step = 120
out_summary = results/{name}.csv
out_tracks = build/{name}_tracks.f32
""")
    print(json.dumps({k: v for k, v in J.items() if k != "unfitted_with_J2"}, indent=1))
