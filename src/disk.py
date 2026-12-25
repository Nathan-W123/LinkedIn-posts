"""Thin-disk physics around a spinning black hole (G = c = M = 1, prograde orbits).

Sources: Bardeen, Press & Teukolsky 1972 (ApJ 178, 347) for the orbits and the
innermost stable orbit; Page & Thorne 1974 (ApJ 191, 499) for the heating.
"""
import numpy as np

A_MAX = 0.998   # Thorne 1974 (ApJ 191, 507): spin limit for a hole fed by a thin disk


def horizon(a):
    return 1 + np.sqrt(1 - a * a)


def isco(a):
    """Innermost stable circular orbit."""
    z1 = 1 + np.cbrt(1 - a * a) * (np.cbrt(1 + a) + np.cbrt(1 - a))
    z2 = np.sqrt(3 * a * a + z1 * z1)
    return 3 + z2 - np.sqrt((3 - z1) * (3 + z1 + 2 * z2))


def omega(r, a):
    """Orbital rate dphi/dt of gas on a circular orbit: 1/(r^1.5 + a)."""
    return 1 / (r ** 1.5 + a)


def ut(r, a):
    """dt/dtau of the same gas."""
    return (1 + a * r ** -1.5) / np.sqrt(1 - 3 / r + 2 * a * r ** -1.5)


def frame_drag(r, a):
    """Rate at which the hole turns space at the equator: 2a/(r^3 + a^2 r + 2a^2)."""
    return 2 * a / (r ** 3 + a * a * r + 2 * a * a)


def redshift(r, a, lam, gcam):
    """nu_observed / nu_emitted for disk gas. lam = L_z/E of the ray."""
    return gcam / (ut(r, a) * (1 - omega(r, a) * lam))


def flux(r, a):
    """Page-Thorne surface heating for unit accretion rate (zero inside the ISCO)."""
    r = np.asarray(r, float)
    a = max(a, 1e-9)                       # x2 -> 0 at zero spin; the limit is smooth
    x, x0 = np.sqrt(r), np.sqrt(isco(a))
    t = np.arccos(a) / 3
    x1, x2, x3 = 2 * np.cos(t - np.pi / 3), 2 * np.cos(t + np.pi / 3), -2 * np.cos(t)
    ok = x > x0
    x = np.where(ok, x, x0 * 1.0001)
    s = x - x0 - 1.5 * a * np.log(x / x0)
    for p, q, u in ((x1, x2, x3), (x2, x1, x3), (x3, x1, x2)):
        s = s - 3 * (p - a) ** 2 / (p * (p - q) * (p - u)) * np.log((x - p) / (x0 - p))
    f = 1.5 * s / (x * x * (x ** 3 - 3 * x + 2 * a))
    return np.where(ok, f / (4 * np.pi * r), 0.0)
