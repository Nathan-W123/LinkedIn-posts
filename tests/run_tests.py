#!/usr/bin/env python3
"""Checks of the C++ core. Usage: python3 tests/run_tests.py [name ...]   (no name = all)
Names: twobody tolerance order scipy radau reverse events samples dispersion
Exit status is nonzero if any check fails. Uses only a synthetic ephemeris, never data/."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, minimize_scalar

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import reference as ref  # noqa: E402
import synthetic  # noqa: E402
from apollo13 import Core  # noqa: E402

# A made-up Apollo-13-like path in the synthetic sky: 60 h after range zero, outbound; passes
# 254 km above the far side of the Moon at 77.5 h; reaches entry altitude near 135.4 h.
T0 = 216000.0
Y0 = np.array([-338185.847, 101848.347, 53479.396, -0.409410878, 0.443753985, 0.245649361])
T_BURN = 286200.0     # 2 h after closest approach
T_NEAR_END = 487000.0  # 5 min before entry altitude

failures = []


def check(label, value, limit):
    ok = bool(value <= limit)
    print(f"  {'ok  ' if ok else 'FAIL'} {label}: {value:.3e} (limit {limit:.1e})")
    if not ok:
        failures.append(label)


def require(label, ok):
    print(f"  {'ok  ' if ok else 'FAIL'} {label}")
    if not ok:
        failures.append(label)


def dist(a, b):
    return float(np.linalg.norm(np.asarray(a)[:3] - np.asarray(b)[:3]))


def rotation():
    q, _ = np.linalg.qr(np.array([[1.0, 2, 3], [-2, 1, 0.5], [0.3, -1, 2]]))
    return q


def t_twobody(core, csv, tmp):
    """Earth only, ellipse 6563 km x 550000 km, 5 days from perigee, against Kepler's equation."""
    rot, rp, ra = rotation(), 6563.0, 550000.0
    r, v = ref.kepler(rp, ra, 0.0)
    y0 = np.concatenate([rot @ r, rot @ v])
    ts = np.linspace(0, 5 * 86400, 2001)
    exact = np.array([rot @ ref.kepler(rp, ra, t)[0] for t in ts])
    for rtol in (1e-12, 1e-13):
        res = core.coast(0, y0, ts[-1], rtol=rtol, moon=False, sun=False, stop_at_entry=False,
                         sample_times=ts)
        s = res.samples
        energy = 0.5 * np.sum(s[:, 3:] ** 2, 1) - ref.GM_E / np.linalg.norm(s[:, :3], axis=1)
        e0 = -ref.GM_E / (rp + ra)
        print(f"  rtol {rtol:.0e}: {res.n_steps} steps")
        check("relative energy drift, end of path", abs(energy[-1] / e0 - 1), 1e-10)
        check("position error, end of path (km)", dist(s[-1], exact[-1]), 1e-4)
        check("position error, worst of 2001 dense samples (km)",
              np.linalg.norm(s[:, :3] - exact, axis=1).max(), 1e-4)


def t_tolerance(core, csv, tmp):
    """Full model, 75 h past the Moon to just before entry: error against rtol 3e-14."""
    best = core.coast(T0, Y0, T_NEAR_END, rtol=3e-14, atol=1e-11)
    print(f"  reference rtol 3e-14: {best.n_steps} steps")
    err = {}
    for k in range(6, 14):
        res = core.coast(T0, Y0, T_NEAR_END, rtol=10.0**-k, atol=10.0 ** (3 - k))
        err[k] = dist(res.y_stop, best.y_stop)
        print(f"  rtol 1e-{k:02d}: {res.n_steps:4d} steps, position difference {err[k]:.3e} km")
    check("difference at rtol 1e-12 (km)", err[12], 1e-5)
    check("difference at rtol 1e-13 (km)", err[13], 1e-6)
    check("error ratio rtol 1e-12 / 1e-06", err[12] / err[6], 1e-4)


def t_order(core, csv, tmp):
    """Equal steps on the coast home (48 h from the burn point): slope of log(error)."""
    y = core.coast(T0, Y0, T_BURN, rtol=1e-13).y_stop
    t1 = T_BURN + 48 * 3600
    best = core.coast(T_BURN, y, t1, rtol=3e-14, atol=1e-11).y_stop
    n = np.array([12, 16, 24, 32, 48, 64, 96, 128, 192])
    err = np.array([dist(core.fixed_steps(T_BURN, y, t1, int(k)), best) for k in n])
    for i, (k, e) in enumerate(zip(n, err)):
        slope = "" if i == 0 else f", local order {np.log(err[i-1]/e) / np.log(k/n[i-1]):.2f}"
        print(f"  {k:4d} steps: {e:.3e} km{slope}")
    # Order is the limit for small steps, and the local order is still climbing for coarse ones
    # (the path starts near the Moon). So fit the four finest runs that stay above the rounding
    # floor, which is near 5e-9 km here.
    use = np.flatnonzero(err > 1e-8)[-4:]
    order = -np.polyfit(np.log(n[use]), np.log(err[use]), 1)[0]
    print(f"  fitted order {order:.2f} over {n[use].tolist()} steps")
    check("|order - 8|", abs(order - 8), 0.75)


def _against(core, csv, method, rtol, atol, limit):
    r = ref.Reference(csv)
    sol = r.solve(T0, Y0, T_NEAR_END, method, rtol, atol)
    ts = np.linspace(T0, T_NEAR_END, 500)
    res = core.coast(T0, Y0, T_NEAR_END, sample_times=ts)
    gap = np.linalg.norm(res.samples[:, :3] - sol.sol(ts).T[:, :3], axis=1)
    print(f"  scipy {method} rtol {rtol:.0e}: {len(sol.t) - 1} steps; C++ rtol 1e-12: {res.n_steps}")
    check("position difference at the end (km)", dist(res.y_stop, sol.y[:, -1]), limit)
    print(f"       largest difference at 500 samples {gap.max():.3e} km (dense output included)")
    return r, sol, res


def t_scipy(core, csv, tmp):
    """Force model and path against a separate Python implementation, DOP853."""
    r = ref.Reference(csv)
    rng = np.random.default_rng(1)
    worst = 0
    for _ in range(300):
        t = rng.uniform(0, 260 * 3600)
        p = rng.normal(size=3) * 10 ** rng.uniform(3.5, 5.5)
        a = r.accel(t, p)
        worst = max(worst, np.linalg.norm(core.acceleration(t, p) - a) / np.linalg.norm(a))
    check("acceleration, worst relative difference at 300 points", worst, 1e-11)

    # J2 against a numerical gradient of the textbook potential.
    def u(p):
        R = np.linalg.norm(p)
        return -ref.GM_E * 1.0826e-3 * 6378.137**2 / R**3 * 0.5 * (3 * (p[2] / R) ** 2 - 1)
    p = np.array([4300.0, -4200.0, 2600.0])
    grad = np.array([(u(p + h) - u(p - h)) / 2.0 for h in np.eye(3)])
    j2 = core.acceleration(0, p, j2=True) - core.acceleration(0, p)
    check("J2 term against numerical gradient, relative", np.linalg.norm(j2 - grad)
          / np.linalg.norm(grad), 1e-6)

    _, sol, _ = _against(core, csv, "DOP853", 1e-12, 1e-9, 1e-5)
    y = sol.y[:, -1]
    end = r.solve(T_NEAR_END, y, T_NEAR_END + 1000)
    t_e = brentq(lambda t: ref.altitude(end.sol(t)[:3]) - 121.92, T_NEAR_END, T_NEAR_END + 400)
    y_e = end.sol(t_e)
    fpa = np.degrees(np.pi / 2 - np.arccos(y_e[:3] @ y_e[3:] / np.linalg.norm(y_e[:3])
                                           / np.linalg.norm(y_e[3:])))
    e = core.coast(T0, Y0, 5e5).entry
    print(f"  entry: t {e.t:.4f} s, angle {e.fpa_deg:.6f} deg, speed {e.speed:.6f} km/s")
    check("entry time difference (s)", abs(e.t - t_e), 1e-5)
    check("entry angle difference (deg)", abs(e.fpa_deg - fpa), 1e-5)
    check("entry speed difference (km/s)", abs(e.speed - np.linalg.norm(y_e[3:])), 1e-6)


def t_radau(core, csv, tmp):
    """Same path with an implicit method from another family (Radau IIA, order 5)."""
    _against(core, csv, "Radau", 1e-10, 1e-7, 1e-4)


def t_reverse(core, csv, tmp):
    """Out and back again."""
    for label, t0, y0, t1 in (("past the Moon to near entry", T0, Y0, T_NEAR_END),
                              ("burn point to near entry", T_BURN, None, T_NEAR_END)):
        if y0 is None:
            y0 = core.coast(T0, Y0, t0).y_stop
        out = core.coast(t0, y0, t1)
        back = core.coast(t1, out.y_stop, t0)
        check(f"{label}: position gap (km)", dist(back.y_stop, y0), 1e-4)
        check(f"{label}: velocity gap (km/s)", float(np.linalg.norm(back.y_stop[3:] - y0[3:])),
              1e-8)


def t_events(core, csv, tmp):
    """Event times and values against independent root-finding."""
    # Kepler: from 2 days before perigee; perigee is at t = 0 of the ellipse.
    rot, rp, ra = rotation(), 6420.0, 550000.0
    r, v = ref.kepler(rp, ra, -2 * 86400.0)
    res = core.coast(0, np.concatenate([rot @ r, rot @ v]), 3 * 86400, moon=False, sun=False,
                     stop_at_entry=False)
    require("one perigee on the ellipse", len(res.perigees) == 1)
    check("perigee time (s)", abs(res.perigees[0].t - 2 * 86400), 1e-2)
    check("perigee radius (km)", abs(np.linalg.norm(res.perigees[0].state[:3]) - rp), 1e-4)
    t_e = brentq(lambda t: ref.altitude(rot @ ref.kepler(rp, ra, t)[0]) - 121.92, -1000, -1)
    check("entry time on the ellipse (s)", abs(res.entry.t - 2 * 86400 - t_e), 1e-2)

    # Full model: closest approach.
    rr = ref.Reference(csv)
    sol = rr.solve(T0, Y0, T_BURN)
    m = minimize_scalar(lambda t: np.linalg.norm(sol.sol(t)[:3] - rr.moon(t)),
                        bounds=(278000, 280000), method="bounded", options={"xatol": 1e-6})
    full = core.coast(T0, Y0, 900000.0, stop_at_entry=False)
    print(f"  closest approach {full.moon.distance:.4f} km from centre at {full.moon.t:.3f} s")
    require("closest approach is a true minimum", full.moon.interior)
    check("closest approach distance (km)", abs(full.moon.distance - m.fun), 1e-4)
    check("closest approach time (s)", abs(full.moon.t - m.x), 1e-2)
    check("altitude at entry minus 121.92 km, independent formula",
          abs(ref.altitude(full.entry.state[:3]) - 121.92), 1e-8)
    require("return perigee follows entry", full.return_perigee.t > full.entry.t)
    j2 = core.coast(T0, Y0, 900000.0, stop_at_entry=False, j2=True)
    print(f"  info: Earth J2 changes the entry angle by "
          f"{j2.entry.fpa_deg - full.entry.fpa_deg:+.5f} deg, vacuum perigee by "
          f"{j2.return_perigee.altitude - full.return_perigee.altitude:+.3f} km")

    # Grazes: perigee just under / just over 121.92 km must give / not give an entry.
    for dip, expect in ((1e-4, True), (-1e-4, False)):
        # Equatorial ellipse: height is radius minus 6378.137 there.
        r, v = ref.kepler(6378.137 + 121.92 - dip, ra, -86400.0)
        g = core.coast(0, np.concatenate([r, v]), 2 * 86400, moon=False, sun=False,
                       stop_at_entry=False)
        require(f"graze {'under' if dip > 0 else 'over'} the line by 0.1 m: entry {expect}",
                (g.entry is not None) == expect)

    # Aim at the Moon's centre.
    m = core.moon_state(T_BURN)
    off = 5000 * m[:3] / np.linalg.norm(m[:3])
    hit = core.coast(T_BURN, m + np.r_[off, -off / 5000], T_BURN + 86400)
    require("Moon impact is flagged and stops the path", hit.status == "hit_moon")
    check("distance at impact minus 1737.4 km",
          abs(dist(hit.y_stop, core.moon_state(hit.t_stop)) - 1737.4), 1e-6)


def t_samples(core, csv, tmp):
    """Sample order, NaN after a stop, input errors."""
    ts = np.linspace(T0 - 1000, 500000, 777)
    up = core.coast(T0, Y0, 500000, sample_times=ts)
    down = core.coast(T0, Y0, 500000, sample_times=ts[::-1])
    require("falling sample times give the same samples",
            np.array_equal(up.samples, down.samples[::-1], equal_nan=True))
    flown = (ts >= T0) & (ts <= up.entry.t)
    require("NaN exactly where not flown",
            np.array_equal(np.isfinite(up.samples).all(1), flown)
            and np.array_equal(np.isnan(up.samples).all(1), ~flown))
    back = core.coast(T_NEAR_END, core.coast(T0, Y0, T_NEAR_END).y_stop, T0, sample_times=ts)
    ok = (ts >= T0) & (ts <= T_NEAR_END)
    check("backward samples against forward samples (km)",
          float(np.linalg.norm((back.samples - up.samples)[ok, :3], axis=1).max()), 1e-4)
    for label, call in (("time outside ephemeris", lambda: core.coast(T0, Y0, 1e7)),
                        ("samples not monotone",
                         lambda: core.coast(T0, Y0, 3e5, sample_times=[T0, 3e5, 2.5e5])),
                        ("NaN state", lambda: core.coast(T0, Y0 * np.nan, 3e5))):
        try:
            call()
            require(f"rejected: {label}", False)
        except RuntimeError as e:
            require(f"rejected: {label} ({e})", True)


def t_dispersion(core, csv, tmp):
    """The Monte Carlo program, against the same runs flown through the Python wrapper."""
    n, start, step, t_end = 200, T_BURN + 600, 1800.0, 700000.0
    dv = np.array([0.262, 0.0, -0.008])  # speed-up burn; the state before it is Y(T_BURN) - dv
    y = core.coast(T0, Y0, T_BURN).y_stop
    before = y.copy()
    # Any velocity will do as the pre-burn state. Fix the axes by iterating once or twice.
    for _ in range(50):
        before[3:] = y[3:] - core.lvlh_axes(T_BURN, before).T @ dv
    base = dict(ephemeris=csv, t0=T_BURN, t_burn=T_BURN,
                state=" ".join(repr(float(x)) for x in before), dv_lvlh=" ".join(map(str, dv)),
                n_runs=n, sigma_mag=0.003, sigma_dir_deg=0.3, seed=13, rtol=1e-12, t_end=t_end,
                corridor_shallow_deg=-5.5, corridor_steep_deg=-7.5, sample_start=start,
                sample_step=step)

    def run(tag, **more):
        out = Path(tmp) / f"{tag}.csv", Path(tmp) / f"{tag}.f32"
        cfg = Path(tmp) / f"{tag}.cfg"
        cfg.write_text("# test\n" + "\n".join(f"{k} = {v}" for k, v in {
            **base, **more, "out_summary": out[0], "out_tracks": out[1]}.items()))
        p = subprocess.run([ROOT / "build" / "apollo13_dispersion", cfg], capture_output=True,
                           text=True)
        assert p.returncode == 0, p.stderr
        return p.stdout, out

    text, (summary, tracks) = run("a")
    print("  " + text.strip().replace("\n", "\n  "))
    _, again = run("b")
    require("same seed gives identical files", summary.read_bytes() == again[0].read_bytes()
            and tracks.read_bytes() == again[1].read_bytes())
    _, other = run("c", seed=14)
    require("another seed gives other results", summary.read_bytes() != other[0].read_bytes())

    d = np.genfromtxt(summary, delimiter=",", names=True, dtype=None, encoding=None)
    side = json.loads(Path(str(tracks) + ".json").read_text())
    x = np.fromfile(tracks, "<f4").reshape(side["shape"])
    ts = side["t0"] + side["step"] * np.arange(side["shape"][1])
    require("track shape", x.shape == (n + 1, int((t_end - start) // step) + 1, 3))
    require("run 0 has no error", all(d[0][k] == 0 for k in
            ("err_mag_frac", "err_dir1_deg", "err_dir2_deg", "dvx_err", "dvy_err", "dvz_err")))
    require("run 0 is safe, as built", d["class"][0] == "safe")
    require("all four classes occur", set(d["class"]) == {"safe", "steep", "shallow", "miss"})
    check("sample 1-sigma of size error / asked, minus 1",
          abs(d["err_mag_frac"][1:].std() / 0.003 - 1), 0.15)
    angles = np.r_[d["err_dir1_deg"][1:], d["err_dir2_deg"][1:]]
    check("sample 1-sigma of direction error / asked, minus 1", abs(angles.std() / 0.3 - 1), 0.15)

    # Rebuild each burn from the summary; the LVLH axes are rebuilt here in numpy.
    m = core.moon_state(T_BURN)
    r, v = before[:3] - m[:3], before[3:] - m[3:]
    Z = -r / np.linalg.norm(r)
    Y = -np.cross(r, v) / np.linalg.norm(np.cross(r, v))
    axes = np.array([np.cross(Y, Z), Y, Z])
    u = dv / np.linalg.norm(dv)
    worst = dict(size=0.0, turn=0.0, fpa=0.0, perigee=0.0, track=0.0)
    logic = True
    for i, row in enumerate(d):
        burn = dv + 1e-3 * np.array([row["dvx_err"], row["dvy_err"], row["dvz_err"]])
        size = np.linalg.norm(burn)
        worst["size"] = max(worst["size"],
                            abs(size / np.linalg.norm(dv) - 1 - row["err_mag_frac"]))
        turn = np.degrees(np.arcsin(np.linalg.norm(np.cross(u, burn / size))))
        worst["turn"] = max(worst["turn"], abs(turn - np.hypot(row["err_dir1_deg"],
                                                               row["err_dir2_deg"])))
        y1 = before.copy()
        y1[3:] += axes.T @ burn
        c = core.coast(T_BURN, y1, t_end, stop_at_entry=False, sample_times=ts)
        worst["perigee"] = max(worst["perigee"],
                               abs(c.return_perigee.altitude - row["perigee_alt_km"]))
        lands = c.entry is not None and c.entry.t < c.return_perigee.t
        want = "miss"
        if lands:
            f = c.entry.fpa_deg
            want = "steep" if f < -7.5 else "shallow" if f > -5.5 else "safe"
            worst["fpa"] = max(worst["fpa"], abs(f - row["entry_fpa_deg"]))
        else:
            logic &= bool(np.isnan(row["entry_fpa_deg"]) and np.isnan(row["entry_time_s"]))
        logic &= want == row["class"]
        cut = np.isnan(x[i]).any(1)
        logic &= np.array_equal(cut, ts > c.entry.t if want in ("safe", "steep")
                                else np.zeros(len(ts), bool))
        worst["track"] = max(worst["track"], np.abs(x[i] - c.samples[:, :3])[~cut].max())
    require("classes and track cut-offs match a separate check of every run", logic)
    check("burn size matches err_mag_frac", worst["size"], 1e-9)
    check("burn turn angle matches err_dir (deg)", worst["turn"], 1e-6)
    check("entry angle, program vs wrapper (deg)", worst["fpa"], 1e-6)
    check("vacuum perigee, program vs wrapper (km)", worst["perigee"], 1e-2)
    check("track, program vs wrapper (km, float32)", worst["track"], 0.05)


TESTS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}


def main():
    names = sys.argv[1:] or list(TESTS)
    unknown = [n for n in names if n not in TESTS]
    if unknown:
        sys.exit(f"unknown test {unknown}; choose from {' '.join(TESTS)}")
    with tempfile.TemporaryDirectory() as tmp:
        csv = str(Path(tmp) / "synthetic.csv")
        synthetic.write(csv)
        core = Core(csv)
        for n in names:
            print(f"[{n}] {TESTS[n].__doc__.strip().splitlines()[0]}")
            TESTS[n](core, csv, tmp)
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
