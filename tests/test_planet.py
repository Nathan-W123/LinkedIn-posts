"""Settled planets against their 1D hydrostatic profile. usage: test_planet.py [runs/NAME]"""
import sys
from pathlib import Path
import numpy as np
from common import BLUE, INK, RESULTS, ROOT, WORK, Report, load_state, moonsim, plotter

run = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "runs/sample20k_settled"
new = any(run.glob("settle_*"))
BODIES = {"target": ("settle_target", "target_profile.csv") if new else ("rt", "t.csv"),
          "impactor": ("settle_impactor", "impactor_profile.csv") if new else ("ri", "i.csv")}
MASS = {"target": 0.8875, "impactor": 0.1375}            # Earth masses, as in experiments/run_impact.sh
R = Report("planet")
plt = plotter()
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2))
for ax, (body, (folder, prof)) in zip(axs, BODIES.items()):
    if not (run / folder / "state.chk").exists():
        R.note(f"{body}: not settled yet, skipped")
        continue
    s = load_state(run / folder / "state.chk")
    m, M = s["m"][0], s["m"].sum()
    X = np.stack([s[k] for k in "xyz"], 1); V = np.stack([s[k] for k in ("vx", "vy", "vz")], 1)
    X = X - X.mean(0); V = V - V.mean(0)
    r = np.sort(np.linalg.norm(X, axis=1)); order = np.argsort(np.linalg.norm(X, axis=1))
    rms = np.sqrt((V**2).sum(1).mean())
    vesc = np.sqrt(2 * 66.743 * M / r[int(.99 * r.size)])
    R.check(f"{body}: rms speed left / escape speed (rms {rms * 1e3:.0f} m/s)", 100 * rms / vesc, 1, "%")
    ax.plot(r * 1e3, s["rho"][order] * 1e6, ".", ms=2, color=BLUE, alpha=.3, label="SPH particles")
    ax.set(title=f"{body}, {r.size:,} particles", xlabel="radius (km)", ylabel="density (kg/m³)")
    path = run / prof
    if not path.exists():                                  # the 20k sample kept only the target's profile
        path = WORK / prof
        moonsim("planet", f"mass={MASS[body]}", "mpart=1e-3", f"out={WORK}/tmp.chk", f"profile={path}")
        R.note(f"{body}: 1D profile recomputed, none was stored with the run")
    p = np.genfromtxt(path, delimiter=",", names=True)
    pr, pm, prho = p["r_km"] / 1e3, p["m_earth"] / p["m_earth"][-1], p["rho_kgm3"]
    ax.plot(p["r_km"], prho, color=INK, label="1D hydrostatic solution")
    # Radii holding a fixed share of the mass compare like with like; the outermost particle does not.
    enc = (np.arange(r.size) + .5) / r.size
    for q in (.5, .9):
        a, b = np.interp(q, enc, r), np.interp(q, pm, pr)
        R.check(f"{body}: radius holding {100 * q:.0f}% of mass ({a * 1e3:.0f} vs {b * 1e3:.0f} km)", 100 * (a / b - 1), 2, "%")
    # The outermost particles form one shell that stands for a thick layer. Its place in the 1D solution is
    # the radius that splits that layer's mass in half; the planet's surface is half a spacing further out.
    d = np.cbrt(m / s["rho"][order][int(.8 * r.size)])
    shell = r > r[int(.995 * r.size)] - d / 2
    a, b = r[shell].mean(), np.interp(1 - shell.mean() / 2, pm, pr)
    R.check(f"{body}: outer shell, {100 * shell.mean():.0f}% of mass ({a * 1e3:.0f} vs {b * 1e3:.0f} km)", 100 * (a / b - 1), 2, "%")
    R.check(f"{body}: surface = outer shell + half spacing ({(a + d / 2) * 1e3:.0f} vs {pr[-1] * 1e3:.0f} km)", 100 * ((a + d / 2) / pr[-1] - 1), 2, "%")
    R.note(f"{body}: raw radius holding 99% of particles {np.interp(.99, enc, r) * 1e3:.0f} km, 1D {np.interp(.99, pm, pr) * 1e3:.0f} km (spacing {d * 1e3:.0f} km)")
    # Density away from the core boundary and the surface, where SPH must smooth a jump.
    rc = pr[np.argmax(np.diff(prho) < -1000)]
    h = s["h"][order]
    use = (np.abs(r - rc) > 2 * h) & (r < pr[-1] - 2 * h)
    R.check(f"{body}: median |density error| in the smooth parts", 100 * np.median(np.abs(s["rho"][order][use] * 1e6 / np.interp(r[use], pr, prho) - 1)), 2, "%")
if len(R.rows) > 8:                                        # both bodies present
    axs[0].legend(loc="lower left", markerscale=5)
    fig.savefig(RESULTS / f"planet_profile{'' if new else '_sample20k'}.png")
if not R.rows:
    sys.exit(f"no settled planets in {run}")
R.finish()
