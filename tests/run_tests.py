"""make test: checks of the C++ core against analytic or independent answers. Numbers go to results/validation.json."""
import json, os, sys, tempfile, time
import numpy as np
from scipy.interpolate import CubicSpline
from reference_car import ROOT, Ref
sys.path.insert(0, os.path.join(ROOT, "experiments"))
from lapopt import CONFIG, run, solve

RES, TMP = os.path.join(ROOT, "results"), tempfile.mkdtemp(prefix="laptest_")
OUT, FAILED = {}, []
NO_AERO = {"ClA_m2": 0., "CdA_m2": 0., "Crr": 0.}


def check(group, name, value, limit, ok=None):
    ok = bool(abs(value) <= limit if ok is None else ok)
    OUT.setdefault(group, {})[name] = dict(value=float(value), limit=limit, passed=ok)
    if not ok: FAILED.append(f"{group}/{name}")
    print(f"{'ok  ' if ok else 'FAIL'} {group:18s} {name:44s} {value:.4g}  (limit {limit:g})", flush=True)


def sets(over): return [f"{k}={v}" for k, v in over.items()]


def profile(k, ds, over={}, **o):
    f = os.path.join(TMP, "path.txt"); np.savetxt(f, k)
    r = run(mode="profile", path=f, ds=ds, set=sets(over), **o)
    return r["lap_time"], np.array(r["v"])


def write_track(name, s, x, y, nx, ny, k, hw):
    f = os.path.join(TMP, name + ".csv")
    np.savetxt(f, np.c_[s, x, y, 0 * s, nx, ny, k, hw + 0 * s], delimiter=",", fmt="%.12g", header="s,x,y,z,nx,ny,kappa,half_width", comments="")
    return f


def circles():
    for name, over in (("grip_only", NO_AERO), ("real_car", {}), ("high_downforce", {"ClA_m2": 4.5, "CdA_m2": 1.35})):
        for R in (15., 100.):
            n = 400; T, v = profile(np.full(n, 1 / R), 2 * np.pi * R / n, over, periodic=1)
            ref = Ref(**over).v_circle(1 / R)
            check("circle", f"{name}_R{R:.0f}_speed_rel_err", np.abs(v / ref - 1).max(), 1e-6)
            check("circle", f"{name}_R{R:.0f}_lap_time_rel_err", T * ref / (2 * np.pi * R) - 1, 1e-6)
    v = profile(np.full(400, .01), 1, NO_AERO, periodic=1)[1][0]                     # closed form: v = sqrt(mu g R)
    c = Ref().c; mu = c["mu_y_at_Fz1"] + (c["mass_kg"] * c["g"] / 4 - 2000) / 4000 * (c["mu_y_at_Fz2"] - c["mu_y_at_Fz1"])
    check("circle", "grip_only_vs_sqrt_mu_g_R", v / np.sqrt(mu * c["g"] * 100) - 1, 1e-9)


def straights():
    s = np.arange(0, 1001.); ref = Ref()
    T, v = profile(0 * s, 1, v0=15)
    f = ref.run(15, 1000); check("straight", "acceleration_max_speed_err_mps", np.abs(v - f(s)).max(), 5e-3)
    x = np.linspace(0, 1000, 200001); check("straight", "acceleration_time_err_s", T - np.trapezoid(1 / f(x), x), 5e-4)
    # Braking: from the speed the car reaches at 700 m, a 15 m/s end point. Compare the part after the switch.
    T, v = profile(0 * s, 1, v0=80, v1=15)
    i = np.argmax(v); b = ref.run(v[i + 1], 1000 - i - 1, brake=True)
    check("straight", "braking_max_speed_err_mps", np.abs(v[i + 1:] - b(s[i + 1:] - s[i + 1])).max(), 1e-2)
    T, v = profile(np.zeros(20001), 2, v0=60)
    from scipy.optimize import brentq
    top = brentq(lambda q: ref.forces(q)[3] * q - ref.c["power_unit_W"] * ref.c["driveline_efficiency"], 50, 200)
    check("straight", "top_speed_rel_err", v[-1] / top - 1, 1e-6); OUT["straight"]["top_speed_no_corners_kmh"] = 3.6 * top


def mesh():
    f = os.path.join(TMP, "k.txt")                         # a fixed smooth line: minimum curvature with 20 m knots
    line = dict(knot=20, levels=1, taus=0)
    solve(**{**line, "goal": "curvature", "iters": 200, "save_knots": f})
    hs, Ts = [], []
    for ref in (.5, 1, 2, 4, 8, 16):
        r = run(**line, start=f, iters=0, refine=ref); hs.append(r["mesh_m"]); Ts.append(r["lap_time"])
    e = np.abs(np.array(Ts[:-1]) - Ts[-1]); order = np.log2(e[:-1] / e[1:])
    OUT["mesh"] = dict(mesh_m=hs, lap_time_s=Ts, error_vs_finest_s=list(e), observed_order=list(order),
                       fitted_order=float(np.polyfit(np.log(hs[:4]), np.log(e[:4]), 1)[0]))
    check("mesh", "error_at_1m_mesh_s", e[2], .02); check("mesh", "fitted_order_4m_to_0.5m", OUT["mesh"]["fitted_order"], 1.5, OUT["mesh"]["fitted_order"] > 1.5)
    # The final racing line itself, same knots, finer meshes: is the reported time a mesh artefact?
    k = os.path.join(RES, "final_knots.txt"); L = json.load(open(os.path.join(ROOT, "data/processed/track_info.json")))["length_m"]
    K = sum(1 for _ in open(k)); T = {}
    for ref in np.array([1, 2, 4]) * CONFIG["solver"]["refine"]:
        r = run(knot=L / K, levels=1, taus=0, start=k, iters=0, refine=ref); T[f"{r['mesh_m']:.3f}"] = r["lap_time"]; room = r["min_room_m"]
    OUT["mesh"]["final_line_lap_time_by_mesh"] = T; t = list(T.values())
    check("mesh", "final_line_solver_mesh_vs_4x_finer_s", t[0] - t[-1], .1)
    check("limits", "final_line_room_on_4x_finer_mesh_m", room, -1e-3, room >= -1e-3)


def limits():
    d = np.genfromtxt(os.path.join(RES, "lap.csv"), delimiter=",", names=True); t = np.genfromtxt(os.path.join(ROOT, "data/processed/track.csv"), delimiter=",", names=True)
    c = Ref().c; ref = Ref()
    u = ref.usage(d["v"], d["kappa"], d["ax"]); check("limits", "max_ellipse_usage_at_nodes", u.max(), 1 + 1e-6, u.max() <= 1 + 1e-6)
    check("limits", "usage_column_vs_reference_model", np.abs(u - d["usage"]).max(), 1e-5)
    over = np.abs(d["offset"]) - (t["half_width"] - c["car_width_m"] / 2 - c["wall_margin_m"])
    check("limits", "worst_node_outside_limit_m", over.max(), 1e-6, over.max() <= 1e-6)
    p = np.c_[t["x"] + d["offset"] * t["nx"], t["y"] + d["offset"] * t["ny"]]
    check("limits", "xy_equals_center_plus_offset_m", np.abs(p - np.c_[d["x"], d["y"]]).max(), 1e-5)
    # From x, y, v alone: curvature by a spline through the points, acceleration by differences of v^2.
    q = np.vstack([p, p[:1]]); a = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    cs = CubicSpline(a, q, bc_type="periodic"); d1, d2 = cs(a[:-1], 1), cs(a[:-1], 2)
    k = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.hypot(*d1.T)**3
    e = np.abs(k - d["kappa"]); OUT["limits"]["curvature_from_xy_err_p99_and_max_per_m"] = [float(np.percentile(e, 99)), float(e.max())]
    check("limits", "curvature_from_xy_rms_err_per_m", np.sqrt((e**2).mean()), 1e-3)
    ds = np.diff(a); u2 = d["v"]**2; seg = (np.roll(u2, -1) - u2) / (2 * ds); ax = .5 * (seg + np.roll(seg, 1))
    ui = ref.usage(d["v"], k, ax); OUT["limits"]["usage_recomputed_from_xyv_p99_and_max"] = [float(np.percentile(ui, 99)), float(ui.max())]
    check("limits", "usage_recomputed_from_xyv_p99", np.percentile(ui, 99), 1.02, np.percentile(ui, 99) <= 1.02)
    lap = np.sum(2 * ds / (d["v"] + np.roll(d["v"], -1))); T = json.load(open(os.path.join(RES, "summary.json")))["lap_time_final_s"]
    check("limits", "lap_time_from_xyv_rel_err", lap / T - 1, 2e-3)
    b = open(os.path.join(RES, "iterations.bin"), "rb").read(); ni, nn = np.frombuffer(b[:8], "<i4"); z = np.frombuffer(b[8:], "<f4").reshape(ni, nn, 2)
    h = np.genfromtxt(os.path.join(RES, "history.csv"), delimiter=",", names=True)
    check("limits", "iterations_bin_last_equals_lap_csv", np.abs(z[-1] - np.c_[d["offset"], d["v"]]).max(), 1e-4)
    check("limits", "iterations_bin_first_is_center", np.abs(z[0, :, 0]).max(), 0.); check("limits", "history_rows_match", len(h) - ni, 0)


def gradient():
    for tau in (0, .03):                                   # on a half-finished line; central differences, every variable
        r = solve(knot=4, levels=1, iters=80, taus=.03, gradcheck=1, eps=1e-6, check_tau=tau, smooth=20 if tau else 0)
        check("gradient", f"max_rel_err_tau_{tau}", r["gradcheck_max_abs_err"] / r["gradcheck_grad_max"], 1e-2)


def known_lines():
    # 1. Ring road: the best circle is found by scanning the radius with the reference model (inner edge wins).
    R, hw, n = 60., 3., 200; s = np.arange(n) * 2 * np.pi * R / n; th = s / R; b = hw - .95 - .10
    f = write_track("ring", s, R * np.cos(th), R * np.sin(th), -np.cos(th), -np.sin(th), 0 * s + 1 / R, hw)
    for name, over in (("grip_only", NO_AERO), ("real_car", {})):
        ref = Ref(**over); radii = np.linspace(R - b, R + b, 41); T = [2 * np.pi * q / ref.v_circle(1 / q) for q in radii]
        r = solve(os.path.join(TMP, "ring"), track=f, set=sets(over), knot=6, levels=1, smooth=0)
        check("known_line", f"ring_{name}_lap_vs_best_circle_rel_err", r["lap_time"] / min(T) - 1, 1e-4)
        o = np.genfromtxt(os.path.join(TMP, "ring/lap.csv"), delimiter=",", names=True)["offset"]
        check("known_line", f"ring_{name}_max_offset_err_m", np.abs(R - o - radii[np.argmin(T)]).max(), .02)
    # 2. Two 180-degree corners, a car with almost no drive or brake grip: speed is constant, set by the tightest
    #    radius, so the widest arc is optimal: radius R + b (outer edge - inner edge at the apex - outer edge).
    R, S, hw = 25., 120., 4.; b = hw - 1.05; L = 2 * S + 2 * np.pi * R; n = 400; s = np.arange(n) * L / n
    soft = lambda q: .5 * (1 + np.tanh(q / 1.0))           # road curvature switched on over about 2 m
    k = (soft(s - S / 2) - soft(s - S / 2 - np.pi * R) + soft(s - 1.5 * S - np.pi * R) - soft(s - 1.5 * S - 2 * np.pi * R)) / R
    g = np.linspace(0, L, 40 * n + 1); kg = np.interp(g, np.r_[s, L], np.r_[k, k[0]]); th = np.r_[0, np.cumsum(.5 * (kg[1:] + kg[:-1]) * np.diff(g))]; th *= 2 * np.pi / th[-1]
    cum = lambda q: np.r_[0, np.cumsum(.5 * (q[1:] + q[:-1]) * np.diff(g))][:-1:40]
    f = write_track("stadium", s, cum(np.cos(th)), cum(np.sin(th)), -np.sin(th[:-1:40]), np.cos(th[:-1:40]), k, hw)
    over = {**NO_AERO, "mu_x_at_Fz1": .01, "mu_x_at_Fz2": .01, "mu_y_at_Fz1": 1.8, "mu_y_at_Fz2": 1.8}
    r = solve(os.path.join(TMP, "stadium"), track=f, set=sets(over), knot=4, levels=4, refine=2, taus=0, smooth=0, iters=2000, ftol=1e-8)
    d = np.genfromtxt(os.path.join(TMP, "stadium/lap.csv"), delimiter=",", names=True)
    T = (2 * (S - 4 * b) + 2 * np.pi * (R + b)) / np.sqrt(1.8 * 9.80665 * (R + b))
    OUT["known_line"]["corner_180"] = dict(road_radius_m=R, widest_arc_radius_m=R + b, analytic_lap_s=T, found_lap_s=r["lap_time"], center_line_lap_s=r["start_lap_time"])
    check("known_line", "corner_180_lap_vs_widest_arc_rel_err", r["lap_time"] / T - 1, 5e-3)
    check("known_line", "corner_180_min_radius_rel_err", 1 / np.abs(d["kappa"]).max() / (R + b) - 1, .03)


if __name__ == "__main__":
    t0 = time.time()
    for g in (circles, straights, mesh, limits, gradient, known_lines): g()
    OUT["all_passed"] = not FAILED; OUT["seconds"] = round(time.time() - t0, 1)
    json.dump(OUT, open(os.path.join(RES, "validation.json"), "w"), indent=1, default=float)
    print("FAILED: " + ", ".join(FAILED) if FAILED else f"all passed in {OUT['seconds']} s")
    sys.exit(bool(FAILED))
