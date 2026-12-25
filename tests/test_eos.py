"""Tillotson EOS in src/eos.hpp: parameters, formula, sound speed and continuity."""
import numpy as np
from common import Report, eos, lib

R = Report("eos")
# Reinhardt & Stadel 2017 Table A1, cgs: rho0 a b A B u0 us us' alpha beta
TABLE = {0: [7.86, .5, 1.5, 1.28e12, 1.05e12, 9.5e10, 1.42e10, 8.45e10, 5, 5],
         1: [3.5, .5, 1.4, 1.31e12, 4.9e11, 5.5e12, 4.5e10, 1.5e11, 5, 5]}
TO_CODE = np.array([1e-3, 1, 1, 1e-13, 1e-13, 1e-10, 1e-10, 1e-10, 1, 1])   # g/cc, erg/cc, erg/g -> code units


def reference(par, rho, u):
    """Eqs A1-A3 of the paper written out separately (alpha: exponent linear in 1/eta-1; beta: squared)."""
    r0, a, b, A, B, u0, us, uv, al, be = par
    eta = rho / r0; mu = eta - 1; w = u / (u0 * eta**2) + 1; z = 1 / eta - 1
    cold = (a + b / w) * rho * u + A * mu + B * mu**2
    hot = a * rho * u + (b * rho * u / w + A * mu * np.exp(-al * z)) * np.exp(-be * z**2)
    mid = ((u - us) * hot + (uv - u) * np.maximum(cold, 0)) / (uv - us)      # floor on the cold branch: our change, see src/eos.hpp
    P = np.where((rho >= r0) | (u <= us), cold, np.where(u >= uv, hot, mid))
    return np.where(rho < r0, np.maximum(P, 0), P)


rng = np.random.default_rng(1)
for mat, name in ((0, "iron"), (1, "olivine")):
    par = np.array(TABLE[mat]) * TO_CODE
    code = np.empty(10); lib().c_params(mat, code)
    R.check(f"{name} parameters, largest relative difference from Table A1", np.abs(code / par - 1).max(), 1e-12)
    r0, us, uv = par[0], par[6], par[7]
    n = 20000
    regions = {"compressed": (r0 * rng.uniform(1.001, 4, n), rng.uniform(0.01, 4 * uv, n)),
               "expanded cold": (r0 * rng.uniform(.5, .999, n), rng.uniform(0.01, .999 * us, n)),
               "intermediate": (r0 * rng.uniform(.01, .999, n), rng.uniform(1.001 * us, .999 * uv, n)),
               "vapor": (r0 * rng.uniform(.001, .999, n), rng.uniform(1.001 * uv, 10 * uv, n))}
    for reg, (rho, u) in regions.items():
        P, c2 = eos(mat, rho, u)
        ref = reference(par, rho, u)
        R.check(f"{name} {reg}: P against eqs A1-A3", np.max(np.abs(P - ref) / (np.abs(ref) + 1e-6)), 1e-6)
        # c^2 = dP/drho + (P/rho^2) dP/du, by central differences of the independent formula
        e = 1e-5; dr, du = e * rho, e * u
        fd = (reference(par, rho + dr, u) - reference(par, rho - dr, u)) / (2 * dr) \
            + ref / rho**2 * (reference(par, rho, u + du) - reference(par, rho, u - du)) / (2 * du)
        ok = (ref > 1e-5) & (fd > 0.26)               # skip the P = 0 clamp and the c^2 floor of 0.25
        R.check(f"{name} {reg}: c^2 against finite differences", np.max(np.abs(c2[ok] / fd[ok] - 1)), 1e-4)
        if (~ok).any():
            R.note(f"{name} {reg}: {100 * (~ok).mean():.0f}% of samples sit on the P=0 clamp or c^2 floor (not compared)")
    thin = r0 * np.logspace(-6, -1, 200)
    R.check(f"{name}: fastest sound speed in thin gas below 2 u_cv (km/s)", max(np.sqrt(eos(mat, thin, u_ * uv)[1]).max() for u_ in (.4, .7, .99, 1.5, 2)), 10)
    d = 1e-9
    x = np.linspace(.05, .999, 500) * r0
    for lab, ub in (("u_iv", us), ("u_cv", uv)):
        R.check(f"{name}: P jump across {lab} / A", np.abs(eos(mat, x, ub * (1 + d))[0] - eos(mat, x, ub * (1 - d))[0]).max() / par[3], 1e-7)
    u = np.linspace(.01, 3 * uv, 500)
    R.check(f"{name}: P jump across rho0 / A", np.abs(eos(mat, r0 * (1 + d), u)[0] - eos(mat, r0 * (1 - d), u)[0]).max() / par[3], 1e-7)
    cj = np.sqrt(eos(mat, r0 * (1 + d), u)[1]) - np.sqrt(eos(mat, r0 * (1 - d), u)[1])
    R.note(f"{name}: sound speed jumps by up to {np.abs(cj).max():.2f} km/s across rho0")
R.finish()
