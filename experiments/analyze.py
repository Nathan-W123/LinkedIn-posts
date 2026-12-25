#!/usr/bin/env python3
"""Measure what an impact run left in orbit. usage: analyze.py RUN_DIR N_PARTICLES

Reads RUN_DIR/impact (or RUN_DIR itself) and writes results/orbit_history.csv, results/summary.json and plots.
Set OUT=folder to write somewhere else than results/.
"""
import csv, json, os, sys
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from common import BLUE, INK, ORANGE, plotter
from moonio import G, M_EARTH, M_MOON, classify, read_snapshot

M_TARGET, M_TOTAL = 0.8875 * M_EARTH, 1.025 * M_EARTH      # experiments/run_impact.sh
ROCK = 3.5e-3                                             # olivine rho0, code units


def target_radius(run):
    """Radius of the 1D hydrostatic target, which sets the planet's mean density in classify()."""
    for f in (run / "target_profile.csv", run.with_name(run.name + "_settled") / "t.csv"):
        if f.exists():
            return float(f.read_text().split()[-1].split(",")[0]) / 1e3
    raise SystemExit(f"no target profile for {run}")


def strict_canup(s, m, rho=5.5e-3, K=0.335):
    """Second, independent count: Canup 2004 sec. 3.3 to the letter, with a planet density of 5.5 g/cm^3.

    Disk = bound (v^2/2 < GM/r) and a_eq = Lz^2/(G M) beyond the equator. Returns lunar masses.
    """
    x = np.stack([s[k] for k in "xyz"], 1).astype(float); v = np.stack([s[k] for k in ("vx", "vy", "vz")], 1).astype(float)
    inside = np.linalg.norm(x - np.median(x, 0), axis=1) < 8
    for _ in range(200):
        M = m * inside.sum()
        dx, dv = x - x[inside].mean(0), v - v[inside].mean(0)
        j = np.cross(dx, dv); L = m * j[inside].sum(0); axis = L / np.linalg.norm(L)
        R = np.cbrt(3 * M / (4 * np.pi * rho))
        w2 = (L @ axis / (K * M * R**2))**2 * R**3 / (G * M)
        f = min(2.5 * w2 / (1 + (2.5 - 3.75 * K)**2), .5)
        bound = (dv**2).sum(1) / 2 < G * M / np.linalg.norm(dx, axis=1)
        out = (j @ axis)**2 / (G * M) > R / np.cbrt(1 - f)
        new = bound & ~out
        if (new == inside).all():
            break
        inside = new
    return m * (bound & out).sum() / M_MOON


def largest_clump(s, m, disk):
    """Largest friends-of-friends group of condensed orbiting particles, cut down to its self-bound part."""
    k = np.flatnonzero(disk & (s["rho"] > 1e-3))
    if k.size < 2:
        return 0, 0
    x = np.stack([s[q][k] for q in "xyz"], 1).astype(float); v = np.stack([s[q][k] for q in ("vx", "vy", "vz")], 1).astype(float)
    pairs = cKDTree(x).query_pairs(1.5 * np.cbrt(m / ROCK), output_type="ndarray")   # 1.5 rock spacings
    lab = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(k.size,) * 2), directed=False)[1]
    g = np.flatnonzero(lab == np.bincount(lab).argmax())
    linked = g.size
    while g.size > 1:
        d = np.linalg.norm(x[g, None] - x[g], axis=2); np.fill_diagonal(d, np.inf)
        e = 0.5 * ((v[g] - v[g].mean(0))**2).sum(1) - G * m * (1 / d).sum(1)
        if (e < 0).all():
            break
        g = g[e < 0]
    return linked, g.size if g.size > 1 else 0


def main():
    run, n = Path(sys.argv[1]).resolve(), int(sys.argv[2])
    out = Path(os.environ.get("OUT", ROOT / "results")); out.mkdir(parents=True, exist_ok=True)
    d = run / "impact" if (run / "impact").is_dir() else run
    m, r_ref = M_TOTAL / n, target_radius(run)
    rows = []
    for f in sorted(d.glob("snap_*.bin")):
        s = read_snapshot(f)
        cls, info = classify(s, m, r_ref, M_TARGET)
        info["disk_strict_moons"] = strict_canup(s, m)
        rows.append(info)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out / "orbit_history.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=""); w.writeheader()
        w.writerows({k: f"{v:.6g}" for k, v in r.items()} for r in rows)

    log = np.genfromtxt(d / "log.csv", delimiter=",", names=True)
    dE = (log["E_tot"] - log["E_tot"][0]) / abs(log["E_tot"][0])
    L = np.stack([log[k] for k in ("Lx", "Ly", "Lz")], 1)
    dL = np.linalg.norm(L - L[0], axis=1) / np.linalg.norm(L[0])
    end, moon = rows[-1], m / M_MOON
    linked, bound = largest_clump(s, m, cls == 1)
    late = [r["disk_moons"] for r in rows if r["t_hours"] > end["t_hours"] - 2]
    summary = dict(
        run=run.name, particles=int(s["x"].size), particle_mass_moons=moon, hours=end["t_hours"],
        disk_mass_moons=end["disk_moons"], disk_particles=end["n_disk"],
        disk_mass_counting_error_moons=moon * np.sqrt(end["n_disk"]),
        disk_mass_range_last_2h=[min(late), max(late)],
        disk_mass_strict_canup_5500_moons=end["disk_strict_moons"],
        disk_mass_periapsis_moons=end["disk_periapsis_moons"], disk_beyond_roche_moons=end["beyond_roche_moons"],
        disk_impactor_fraction=end.get("disk_impactor_fraction"), disk_iron_fraction=end.get("disk_iron_fraction"),
        escaped_mass_moons=end["escaped_moons"],
        largest_clump_linked_moons=linked * moon, largest_clump_bound_moons=bound * moon, largest_clump_bound_particles=bound,
        energy_error_end=dE[-1], energy_error_max=np.abs(dE).max(), angular_momentum_error_end=dL[-1],
        angular_momentum_error_max=dL.max(), angular_momentum_start_LEM=np.linalg.norm(L[0]) / 35.0,
        peak_internal_energy_J=log["E_int"].max() * 1e30, peak_kinetic_energy_J=log["E_kin"].max() * 1e30)
    summary = {k: (round(float(f"{v:.5g}"), 8) if isinstance(v, (float, np.floating)) else v) for k, v in summary.items()}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=float) + "\n")
    print(json.dumps(summary, indent=2, default=float))

    plt = plotter()
    t = np.array([r["t_hours"] for r in rows]); disk = np.array([r["disk_moons"] for r in rows])
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.axhspan(1.0, 2.1, color=ORANGE, alpha=.18, lw=0)
    ax.text(t[-1], 1.06, "successful impacts in Canup 2004: 1.0 to 2.1", ha="right", va="bottom", color=INK, fontsize=9.5)
    ax.axhline(1, color=INK, lw=1.2, ls="--"); ax.text(t[-1], .95, "the Moon today", ha="right", va="top", color=INK, fontsize=9.5)
    ax.plot(t, disk, color=BLUE)
    ax.set(xlabel="hours since the start (contact at about 1 hour)", ylabel="mass in orbit (Moon masses)", xlim=(0, t[-1]),
           ylim=(0, 1.05 * max(disk.max(), 2.2)), title=f"Mass in orbit, {s['x'].size:,} particles")
    fig.savefig(out / "orbit_mass.png")
    fig, axs = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    h = log["t"] / 3.6
    axs[0].plot(h, 100 * dE, color=BLUE); axs[0].set(ylabel="energy change (%)", title="Quantities that should stay constant")
    axs[1].plot(h, 100 * dL, color=BLUE); axs[1].set(ylabel="angular momentum\nchange (%)", xlabel="hours since the start", xlim=(0, h[-1]))
    fig.savefig(out / "conservation.png")


if __name__ == "__main__":
    main()
