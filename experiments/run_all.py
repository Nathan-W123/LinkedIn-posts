"""make lap: every number in results/. Order: main lap (then results/READY), comparison lines, sensitivity, starts, studies."""
import json, os, shutil, sys, tempfile
import numpy as np
from lapopt import CAR, CONFIG, ROOT, solve, table

RES = os.path.join(ROOT, "results")
POLE = 72.051                                              # reported against, never fitted
TMP = tempfile.mkdtemp(prefix="lapopt_")
KEEP = ("lap_time", "path_length_m", "iterations", "seconds")


def lap(name, **opt):
    out = os.path.join(TMP, name)
    r = solve(out, **opt)
    print(f"{name:28s} {r['lap_time']:.3f} s   {r['iterations']} iterations, {r['seconds']:.0f} s", flush=True)
    return r, table(out)


def smoothness(d):
    dk = np.diff(d["kappa"]); v = d["v"][1:]
    steer_rate = CAR["wheelbase_m"] * np.abs(dk / np.diff(d["s"])) * v          # small-angle road-wheel rate, rad/s
    return dict(curvature_total_variation=float(np.abs(dk).sum()), min_radius_m=float(1 / np.abs(d["kappa"]).max()),
                road_wheel_rate_max_rad_s=float(steer_rate.max()), road_wheel_rate_p99_rad_s=float(np.percentile(steer_rate, 99)))


def time_shares(d, T):
    """Time flat out / on the brakes, and how much electrical energy the lap would ask for."""
    dt = np.diff(np.r_[d["t"], T]); v = d["v"]; q = .5 * CAR["rho_air"] * v**2
    N = CAR["mass_kg"] * CAR["g"] + q * CAR["ClA_m2"]
    fx = CAR["mass_kg"] * d["ax"] + q * CAR["CdA_m2"] + CAR["Crr"] * N          # total tyre force
    p_wheel = CAR["power_unit_W"] * CAR["driveline_efficiency"]
    flat = fx * v > .995 * p_wheel; brake = fx < -100
    # Full drive but limited by rear-tyre grip instead of power (same traction formula as src/car.hpp).
    fz = N / 4; at = lambda k: CAR[f"mu_{k}_at_Fz1"] + (fz - CAR["Fz1_N"]) / (CAR["Fz2_N"] - CAR["Fz1_N"]) * (CAR[f"mu_{k}_at_Fz2"] - CAR[f"mu_{k}_at_Fz1"])
    mx = at("x") * np.sqrt(np.clip(1 - (CAR["mass_kg"] * d["ay"] / (at("y") * N))**2, 0, 1)); L = CAR["wheelbase_m"]
    rear = CAR["mass_kg"] * CAR["g"] * CAR["cg_to_front_axle_m"] / L + q * CAR["ClA_m2"] * CAR["cp_to_front_axle_m"] / L
    grip = ~flat & (fx > 0) & (fx > .98 * mx * rear / (1 - mx * CAR["cg_height_m"] / L))
    pu = np.clip(fx * v, 0, None) / CAR["driveline_efficiency"]                 # power-unit output actually used
    share = 350e3 / CAR["power_unit_W"]
    e_flat, e_all = 350e3 * dt[flat].sum(), (share * pu * dt).sum()
    e_rec = (np.minimum(350e3, np.clip(-fx * v, 0, None)) * dt).sum()
    return dict(share_flat_out_pct=100 * dt[flat].sum() / T, share_braking_pct=100 * dt[brake].sum() / T,
                share_rear_grip_limited_drive_pct=100 * dt[grip].sum() / T,
                share_other_pct=100 * dt[~flat & ~brake & ~grip].sum() / T), dict(
        note="Sanity check only; the lap assumes the full 750 kW is always available.",
        flat_out_MJ=e_flat / 1e6, flat_out_kWh=e_flat / 3.6e6, all_traction_MJ=e_all / 1e6, all_traction_kWh=e_all / 3.6e6,
        battery_window_MJ=4.0, recovery_limit_MJ_per_lap=[8.5, 9.0],
        braking_energy_capped_at_350kW_MJ=e_rec / 1e6)


def main():
    r, d = lap("main", save_knots=os.path.join(RES, "final_knots.txt"))
    for f in ("iterations.bin", "history.csv", "lap.csv"):
        shutil.copy(os.path.join(TMP, "main", f), RES)
    open(os.path.join(RES, "READY"), "w").write(f"iterations.bin, history.csv, lap.csv written; lap {r['lap_time']:.3f} s\n")
    if "--main-only" in sys.argv:
        return
    T = r["lap_time"]; lo, hi = np.argmin(d["v"]), np.argmax(d["v"])
    shares, energy = time_shares(d, T)
    S = dict(lap_time_start_center_s=r["start_lap_time"], lap_time_final_s=T, pole_time_s=POLE, gap_to_pole_s=T - POLE,
             gap_to_pole_pct=100 * (T / POLE - 1), path_length_m=r["path_length_m"], iterations=r["iterations"], solve_seconds=r["seconds"],
             top_speed=dict(kmh=3.6 * d["v"][hi], s_m=d["s"][hi]), min_speed=dict(kmh=3.6 * d["v"][lo], s_m=d["s"][lo]),
             max_ellipse_usage=r["max_usage"], min_room_to_limit_m=r["min_room_m"], **shares, smoothness=smoothness(d), energy_check=energy)

    # The same line on a 4x finer mesh: how much of the lap time is discretisation.
    knots = os.path.join(RES, "final_knots.txt"); K = sum(1 for _ in open(knots)); ref = 4 * CONFIG["solver"]["refine"]
    L = json.load(open(os.path.join(ROOT, "data/processed/track_info.json")))["length_m"]
    f = solve(knot=L / K, levels=1, taus=0, iters=0, start=knots, refine=ref)
    S["mesh_check"] = dict(solver_mesh_m=r["mesh_m"], fine_mesh_m=f["mesh_m"], lap_time_fine_mesh_s=f["lap_time"], difference_s=f["lap_time"] - T)

    S["comparison_lines"] = {}
    for name, o in CONFIG["comparison_lines"].items():
        q, e = lap(name, **o)
        S["comparison_lines"][name] = dict(min_radius_m=float(1 / np.abs(e["kappa"]).max()), lap_time_s=q["lap_time"], loss_s=q["lap_time"] - T, path_length_m=q["path_length_m"],
            mean_distance_from_fastest_m=float(np.abs(e["offset"] - d["offset"]).mean()),
            max_distance_from_fastest_m=float(np.abs(e["offset"] - d["offset"]).max()))
        shutil.copy(os.path.join(TMP, name, "lap.csv"), os.path.join(RES, f"lap_{name}.csv"))

    S["sensitivity_reoptimised"] = {}
    for name, o in CONFIG["sensitivity"].items():
        q, e = lap(name, **o)
        S["sensitivity_reoptimised"][name] = dict(lap_time_s=q["lap_time"], change_s=q["lap_time"] - T, gap_to_pole_s=q["lap_time"] - POLE,
            top_speed_kmh=float(3.6 * e["v"].max()), min_speed_kmh=float(3.6 * e["v"].min()))

    laps, lines = {"center": T}, [d["offset"]]
    for st in CONFIG["starts"]:
        q, e = lap("start_" + st.replace(":", "_"), start=st); laps[st] = q["lap_time"]; lines.append(e["offset"])
    long_, e = lap("long_run", **CONFIG["studies"]["long_run"]); lines_c = np.ptp(np.array(lines), axis=0)
    corner = np.abs(d["kappa"]) > .01; i = int(np.argmax(lines_c))
    S["multi_start"] = dict(lap_times_s=laps, lap_time_spread_s=max(laps.values()) - min(laps.values()),
        line_spread_max_m=float(lines_c.max()), line_spread_max_at_s_m=float(d["s"][i]), line_spread_median_m=float(np.median(lines_c)),
        line_spread_max_in_corners_m=float(lines_c[corner].max()), line_spread_max_in_corners_at_s_m=float(d["s"][corner][np.argmax(lines_c[corner])]),
        line_spread_median_in_corners_m=float(np.median(lines_c[corner])), corner_definition="path radius below 100 m",
        long_run_from_center=dict(lap_time_s=long_["lap_time"], iterations=long_["iterations"]))

    S["studies"] = {}
    for key in ("knot", "smooth", "refine"):
        rows = [dict(value=CONFIG["solver"][key], lap_time_s=T, **smoothness(d))]
        for v in CONFIG["studies"][key]:
            q, e = lap(f"{key}_{v}", **{key: v}); rows.append(dict(value=v, lap_time_s=q["lap_time"], **smoothness(e)))
        S["studies"][key] = sorted(rows, key=lambda a: a["value"])
    json.dump(S, open(os.path.join(RES, "summary.json"), "w"), indent=1, default=float)
    shutil.rmtree(TMP)


if __name__ == "__main__":
    main()
