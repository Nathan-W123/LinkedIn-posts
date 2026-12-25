"""Point explosion against the exact Sedov-Taylor solution (gamma = 5/3)."""
import numpy as np
from scipy.integrate import cumulative_trapezoid
from common import BLUE, INK, ORANGE, RESULTS, WORK, Report, fresh_run, load_state, plotter, write_checkpoint

g = 5 / 3


def sedov():
    """Similarity profiles (Landau & Lifshitz, Fluid Mechanics, sec. 106): x = r/R, density G, V = 5vt/2r, Z = (5ct/2r)^2.

    With Z(V) from the energy integral, continuity and entropy give d ln x/dV and d ln G/dV.
    """
    V = 1 / g + (2 / (g + 1) - 1 / g) * np.logspace(-13, 0, 200001)      # centre -> shock
    Z = g * (g - 1) * (1 - V) * V**2 / (2 * (g * V - 1))
    dlnZ = -1 / (1 - V) + 2 / V - g / (g * V - 1)
    dlnx = (1 - (1 - V) / (g - 1) * dlnZ) / ((5 - 2 * V) / (g - 1) - 3 * V)
    dlnG = (dlnZ + (5 - 2 * V) / (1 - V) * dlnx) / (g - 1)
    lx, lG = (cumulative_trapezoid(f * (V - 1 / g), np.log(V - 1 / g), initial=0) for f in (dlnx, dlnG))
    x, G = np.exp(lx - lx[-1]), (g + 1) / (g - 1) * np.exp(lG - lG[-1])
    energy = 16 * np.pi / 25 * np.trapezoid(G * (V**2 / 2 + Z / (g * (g - 1))) * x**4, x)
    return x, G, V, energy ** -0.2, 3 * np.trapezoid(G * x**2, x)


R = Report("sedov")
x, G, V, xi0, mass = sedov()
R.check("reference: swept-up mass integral - 1", mass - 1, 1e-3)
R.note(f"xi0 = {xi0:.4f} from the energy integral")
s, log = fresh_run("sedov", 0.0118, kind="sedov", n=48)
t = log["t"][-1]
Rex = xi0 * t**0.4                                                       # E = rho = 1
r = np.sqrt(s["x"]**2 + s["y"]**2 + s["z"]**2)
edges = np.linspace(0, .46, 70); mid = (edges[1:] + edges[:-1]) / 2


def profile(r, rho):
    """Mean density in shells, its peak, and the outer radius where it has risen half way from 1 to the peak."""
    p = np.histogram(r, edges, weights=rho)[0] / np.maximum(np.histogram(r, edges)[0], 1)
    k = p.argmax(); half = 1 + (p[k] - 1) / 2
    j = k + np.argmax(p[k:] < half)
    return p, p[k], np.interp(-half, -p[j - 1:j + 1], mid[j - 1:j + 1])


# SPH smooths the thin dense shell, which shifts any edge measured on it. So the exact solution gets the same
# treatment: move the starting lattice to the exact positions (same enclosed mass) and take its SPH density.
s0 = load_state(WORK / "sedov/start.chk")
r0 = np.sqrt(s0["x"]**2 + s0["y"]**2 + s0["z"]**2)
enc = np.concatenate([[0], cumulative_trapezoid(3 * G * x**2, x)])       # mass inside x, in units of that inside R
rnew = np.where(r0 < Rex, Rex * np.interp((r0 / Rex)**3, enc, x), r0)
for q in "xyz":
    s0[q] = s0[q] * rnew / r0
s0["h"] *= (rnew / r0)                                                   # starting guess only
write_checkpoint(WORK / "sedov/exact.chk", s0)
e = load_state(WORK / "sedov/exact.chk")
rho, peak, Rsph = profile(r, s["rho"])
_, epeak, Rref = profile(np.sqrt(e["x"]**2 + e["y"]**2 + e["z"]**2), e["rho"])
R.note(f"exact shock at {Rex:.4f}; half-height edge: SPH run {Rsph:.4f}, exact solution seen through the kernel {Rref:.4f}")
R.note(f"edge against the unsmoothed shock: {100 * (Rsph / Rex - 1):+.1f}%")
R.check("shock radius error, both through the kernel", 100 * (Rsph / Rref - 1), 3, "%")
R.note(f"peak density: run {peak:.2f}, exact through the kernel {epeak:.2f}, exact 4")
ex = np.where(mid < Rex, np.interp(mid / Rex, x, G), 1)
use = (mid > .3 * Rex) & (mid < .85 * Rex)
R.check("density profile, mean |error| at 0.3-0.85 R / 4", 100 * np.abs(rho - ex)[use].mean() / 4, 3, "%")
R.check("energy change", 100 * (log["E_tot"][-1] / log["E_tot"][0] - 1), 0.5, "%")
kin = 16 * np.pi / 25 * np.trapezoid(G * V**2 / 2 * x**4, x) * xi0**5
R.check(f"kinetic energy fraction (SPH {log['E_kin'][-1]:.4f}, exact {kin:.4f})", 100 * (log["E_kin"][-1] / kin - 1), 5, "%")

plt = plotter()
fig, ax = plt.subplots(figsize=(7, 4.2))
sub = np.random.default_rng(0).choice(r.size, 8000, replace=False)
ax.plot(r[sub], s["rho"][sub], ".", ms=2, color=BLUE, alpha=.35, label="SPH particles")
ax.plot(np.r_[x * Rex, Rex, .5], np.r_[G, 1, 1], color=INK, label="exact solution")
ax.plot(np.sqrt(e["x"]**2 + e["y"]**2 + e["z"]**2)[sub], e["rho"][sub], ".", ms=1.5, color=ORANGE, alpha=.35, label="exact solution seen by the SPH kernel")
ax.set(xlim=(0, .5), ylim=(0, 4.3), xlabel="distance from the explosion", ylabel="density",
       title="Blast wave: simulation against the exact solution")
ax.legend(loc="upper left", markerscale=5)
fig.savefig(RESULTS / "test_sedov.png")
R.finish()
