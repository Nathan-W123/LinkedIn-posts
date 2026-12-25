"""Second, separate implementation of the physics in Python, used only to check the C++ core.
Shares nothing with src/ : own constants, own table reader, scipy's spline and integrators."""
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import brentq

GM_E, GM_M, GM_S = 398600.436233, 4902.800076, 132712440040.944  # JPL DE421
A_WGS, F_WGS = 6378.137, 1 / 298.257223563


class Reference:
    def __init__(self, csv):
        d = np.genfromtxt(csv, delimiter=",", comments="#")
        d = d[~np.isnan(d[:, 0])]
        self.moon = CubicHermiteSpline(d[:, 0], d[:, 1:4], d[:, 4:7])
        self.sun = CubicHermiteSpline(d[:, 0], d[:, 7:10], d[:, 10:13])

    def accel(self, t, r):
        """Barycentre-style bookkeeping: pull on the craft minus pull on Earth."""
        m, s = self.moon(t), self.sun(t)

        def pull(gm, to, at):
            d = to - at
            return gm * d / np.linalg.norm(d) ** 3

        origin = np.zeros(3)
        craft = pull(GM_E, origin, r) + pull(GM_M, m, r) + pull(GM_S, s, r)
        earth = pull(GM_M, m, origin) + pull(GM_S, s, origin)
        return craft - earth

    def rhs(self, t, y):
        return np.concatenate([y[3:], self.accel(t, y[:3])])

    def solve(self, t0, y0, t1, method="DOP853", rtol=1e-12, atol=1e-9):
        sol = solve_ivp(self.rhs, (t0, t1), y0, method=method, rtol=rtol,
                        atol=[atol] * 3 + [atol * 1e-3] * 3, dense_output=True)
        assert sol.success, sol.message
        return sol


def altitude(r):
    """Geodetic height by solving for the foot of the normal (Lagrange multiplier), WGS84."""
    p, z = np.hypot(r[0], r[1]), r[2]
    a2, b2 = A_WGS**2, (A_WGS * (1 - F_WGS)) ** 2
    g = lambda k: a2 * p * p / (a2 + k) ** 2 + b2 * z * z / (b2 + k) ** 2 - 1
    k = brentq(g, -0.9 * b2, 1e4 * a2, xtol=1e-9, rtol=1e-15)
    foot = np.array([a2 * p / (a2 + k), b2 * z / (b2 + k)])
    return np.sign(k) * np.hypot(p - foot[0], z - foot[1])


def kepler(r_p, r_a, t, gm=GM_E):
    """Planar two-body state at time t after perigee."""
    a, e = (r_p + r_a) / 2, (r_a - r_p) / (r_a + r_p)
    n = np.sqrt(gm / a**3)
    M = n * t
    E = brentq(lambda E: E - e * np.sin(E) - M, M - 1.1, M + 1.1, xtol=1e-15, rtol=1e-15)
    for _ in range(3):
        E -= (E - e * np.sin(E) - M) / (1 - e * np.cos(E))
    c, s, b = np.cos(E), np.sin(E), a * np.sqrt(1 - e * e)
    Ed = n / (1 - e * c)
    return np.array([a * (c - e), b * s, 0]), np.array([-a * s * Ed, b * c * Ed, 0])
