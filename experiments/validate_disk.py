"""Disk checks: src/disk.py against orbits, flux and redshift built from the metric.
Called by validate.py. Returns through add(check, reference, value, limit)."""
import numpy as np

import disk
import reference as ref

SPINS = (0.0, 0.5, 0.9, 0.998)


def rel(x, y):
    return float(np.max(np.abs(np.asarray(x, float) / np.asarray(y, float) - 1)))


def disk_checks(add):
    for a, known in ((0.0, 6.0), (0.998, 1.237), (1.0, 1.0)):
        add(f"ISCO radius at spin {a:g} (M)", f"{known:g}", disk.isco(a), text=f"difference {disk.isco(a) - known:.1e}")
    a_all = np.linspace(0, 1, 101)
    add("ISCO, 101 spins from 0 to 1, max difference (M)", "Bardeen, Press & Teukolsky 1972",
        max(abs(disk.isco(a) - ref.isco_formula(a)) for a in a_all), 1e-10)
    add("ISCO, 5 spins, max difference (M)", "zero of d2V/dr2, 40-digit",
        max(abs(disk.isco(a) - ref.isco_numeric(a)) for a in SPINS + (0.9999,)), 1e-8)

    worst = dict(om=0, ut=0, norm=0, drag=0, g=0)
    rng = np.random.default_rng(21)
    for a in SPINS:
        r = np.geomspace(ref.isco_formula(a) * 1.0001, 60, 200)
        orb = np.array([ref.orbit(x, a) for x in r])
        om, ut = np.asarray(disk.omega(r, a)), np.asarray(disk.ut(r, a))
        gtt, gtp, gpp = ref.eq_metric(r, a)
        worst["om"] = max(worst["om"], rel(om, orb[:, 0]))
        worst["ut"] = max(worst["ut"], rel(ut, orb[:, 1]))
        worst["norm"] = max(worst["norm"], np.abs(ut**2 * (gtt + 2 * om * gtp + om**2 * gpp) + 1).max())
        if a:
            worst["drag"] = max(worst["drag"], rel(disk.frame_drag(r, a), -gtp / gpp))
        lam = rng.uniform(-1, 1, r.size) * 5
        lam = np.where(lam * orb[:, 0] < 0.9, lam, 0.0)
        g = np.array([ref.redshift_contraction(x, a, l, 1.02) for x, l in zip(r, lam)])
        worst["g"] = max(worst["g"], rel(disk.redshift(r, a, lam, 1.02), g))
    add("orbital frequency, 800 radii, max relative", "geodesic equation from the metric", worst["om"], 1e-10)
    add("orbit u^t, 800 radii, max relative", "u.u = -1", worst["ut"], 1e-9)
    add("u.u + 1 from disk.py's own omega and ut, max", "0", worst["norm"], 1e-9)
    add("redshift g, 800 random photons, max relative", "(u.p) camera / (u.p) disk", worst["g"], 1e-9)
    add("frame dragging rate, 600 radii, max relative", "-g_tphi / g_phiphi", worst["drag"], 1e-12)

    # Flux scale is arbitrary for a picture, so compare shape: one constant per spin.
    for a in SPINS:
        ri = ref.isco_formula(a)
        r = ri * np.array([1.02, 1.1, 1.3, 1.6, 2, 3, 5, 8, 15])
        f, t = np.asarray(disk.flux(r, a)), np.array([ref.page_thorne(x, a) for x in r])
        k = f / t
        add(f"flux at spin {a:g}, 9 radii, spread of the ratio to theory", "Page & Thorne 1974 integral",
            k.max() / k.min() - 1, 1e-4, text=f"disk.flux = {np.median(k):.8g} x theory for Mdot = 1")

    # zero-spin limits of the earlier non-spinning code: omega = r^-1.5, ut = (1-3/r)^-1/2,
    # g = ut^-1 / (1 - omega lam) / sqrt(1 - 2/rcam), face-on sqrt(1 - 3/r)
    r = np.linspace(6.001, 20, 50)
    old = 1 / np.sqrt(1 - 2 / 50) * np.sqrt(1 - 3 / r) / (1 - r**-1.5 * 3.0)
    add("zero spin: redshift, max relative", "earlier non-spinning code",
        rel(disk.redshift(r, 0.0, 3.0, 1 / np.sqrt(1 - 2 / 50)), old), 1e-12)
    add("zero spin, face-on, distant camera: redshift, max relative", "sqrt(1 - 3/r)",
        rel(disk.redshift(r, 0.0, 0.0, 1.0), np.sqrt(1 - 3 / r)), 1e-12)
