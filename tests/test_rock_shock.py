"""Two olivine slabs meet at 8 km/s: central state against the Rankine-Hugoniot solution. usage: test_rock_shock.py [n]"""
import sys
import numpy as np
from scipy.optimize import brentq
from common import BLUE, INK, RESULTS, Report, eos, fresh_run, plotter

R = Report("rock_shock")
r0, u0, up = 3.5e-3, 0.01, 4.0                         # code units; by symmetry each slab stops dead
p0 = eos(1, r0, u0)[0][0]


def behind(r1):
    """Shock speed, pressure and energy behind the shock from mass and momentum conservation, for density r1."""
    Us = up * r1 / (r1 - r0)
    P = p0 + r0 * Us * up
    return Us, P, u0 + 0.5 * (P + p0) * (1 / r0 - 1 / r1)


r1 = brentq(lambda r: eos(1, r, behind(r)[2])[0][0] - behind(r)[1], 1.05 * r0, 3 * r0)
Us, P1, u1 = behind(r1)
n, L = int(sys.argv[1]) if len(sys.argv) > 1 else 32, 1.0
cs = np.sqrt(eos(1, r1, u1)[1][0])
t = 0.8 * L / 2 / cs                                   # stop before waves from the free sides reach the axis
s, log = fresh_run("slabs", t / 3.6, kind="slabs", n=n, speed=8, length_km=1000)
d = L / n
front = (Us - up) * t
# Central column that waves from the free sides have not reached, away from the front and the contact plane.
core = np.hypot(s["y"], s["z"]) < L / 2 - cs * t
x = np.abs(s["x"])
ok = core & (x > 2 * d) & (x < front - 2.5 * d)
R.note(f"exact: rho {r1 * 1e6:.0f} kg/m^3, P {P1 * 1e3:.1f} GPa, u {u1:.2f} MJ/kg, shock speed {Us:.2f} km/s, sound speed {cs:.2f} km/s, t = {t * 1e3:.0f} s; {ok.sum()} particles used")
for q, ex, k, un in (("rho", r1, 1e6, "kg/m^3"), ("P", P1, 1e3, "GPa"), ("u", u1, 1, "MJ/kg")):
    R.check(f"{q} error (SPH {np.mean(s[q][ok]) * k:.4g}, exact {ex * k:.4g} {un})", 100 * (np.mean(s[q][ok]) / ex - 1), 3, "%")
wall = core & (x < d)
R.note(f"contact plane: u {100 * (s['u'][wall].mean() / u1 - 1):+.0f}%, rho {100 * (s['rho'][wall].mean() / r1 - 1):+.0f}% (wall heating of artificial viscosity)")
R.check("energy change", 100 * (log["E_tot"][-1] / log["E_tot"][0] - 1), 0.5, "%")

plt = plotter()
fig, axs = plt.subplots(3, 1, figsize=(7, 7.5), sharex=True)
for ax, q, ex, a, k, lab in zip(axs, ("rho", "P", "u"), (r1, P1, u1), (r0, p0, u0), (1, 1e3, 1), ("density (t/m³)", "pressure (GPa)", "internal energy (MJ/kg)")):
    k = 1e3 if q == "rho" else k
    ax.plot(s["x"][core] * 1e3, s[q][core] * k, ".", ms=4, color=BLUE, label="SPH particles")
    f = front * 1e3
    ax.plot([-600, -f, -f, f, f, 600], np.array([a, a, ex, ex, a, a]) * k, color=INK, label="exact shock")
    ax.set(ylabel=lab, xlim=(-600, 600))
axs[0].set_title("Rock slabs colliding at 8 km/s"); axs[0].legend(loc="lower right"); axs[2].set_xlabel("distance from the contact plane (km)")
fig.savefig(RESULTS / "test_rock_shock.png")
R.finish()
