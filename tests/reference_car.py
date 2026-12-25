"""Independent Python version of the car model, written from the equations (not from src/), for checking the C++ core."""
import json, os
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Ref:
    def __init__(self, **over):
        self.c = {**json.load(open(os.path.join(ROOT, "data/car.json"))), **over}

    def forces(self, v):
        """normal load, mu_x, mu_y, drag + rolling resistance, front-to-rear split of the static load on the rear axle"""
        c = self.c; q = .5 * c["rho_air"] * v**2; W = c["mass_kg"] * c["g"]; N = W + q * c["ClA_m2"]
        f = (N / 4 - c["Fz1_N"]) / (c["Fz2_N"] - c["Fz1_N"])
        mx = c["mu_x_at_Fz1"] + f * (c["mu_x_at_Fz2"] - c["mu_x_at_Fz1"]); my = c["mu_y_at_Fz1"] + f * (c["mu_y_at_Fz2"] - c["mu_y_at_Fz1"])
        rear = W * c["cg_to_front_axle_m"] / c["wheelbase_m"] + q * c["ClA_m2"] * c["cp_to_front_axle_m"] / c["wheelbase_m"]
        return N, mx, my, q * c["CdA_m2"] + c["Crr"] * N, rear

    def side(self, v, k):                                  # sqrt(1 - lateral share^2), nan above the limit
        N, _, my, _, _ = self.forces(v)
        return np.sqrt(1 - (self.c["mass_kg"] * v**2 * abs(k) / (my * N))**2 + 0j).real

    def drive(self, v, k=0.):
        c = self.c; _, mx, _, _, rear = self.forces(v); s = self.side(v, k); h = c["cg_height_m"] / c["wheelbase_m"]
        F = 0.                                             # load transfer solved by fixed-point iteration, not closed form
        for _ in range(60):
            F = mx * s * (rear + h * F)
        return min(F, c["power_unit_W"] * c["driveline_efficiency"] / v)

    def a_drive(self, v, k=0.): return (self.drive(v, k) - self.forces(v)[3]) / self.c["mass_kg"]
    def a_brake(self, v, k=0.): N, mx, _, R, _ = self.forces(v); return -(mx * N * self.side(v, k) + R) / self.c["mass_kg"]

    def v_lateral(self, k):
        f = lambda v: self.forces(v)[2] * self.forces(v)[0] - self.c["mass_kg"] * v**2 * k
        return brentq(f, .1, 300)

    def v_circle(self, k):
        """Steady speed on a circle: grip must also feed the driving force that balances drag."""
        hi = self.v_lateral(k)
        return hi if self.forces(hi)[3] == 0 else brentq(lambda v: self.a_drive(v, k), .5 * hi, hi * (1 - 1e-13))

    def run(self, v0, length, brake=False):
        """Fine ODE solution in distance; returns v(s) as a function."""
        a = self.a_brake if brake else self.a_drive
        o = solve_ivp(lambda s, y: [a(np.sqrt(y[0])) * 2], (0, length), [v0**2], rtol=1e-11, atol=1e-9, max_step=2., dense_output=True)
        return lambda s: np.sqrt(o.sol(s)[0])

    def usage(self, v, k, ax):
        N, mx, my, R, _ = self.forces(v); m = self.c["mass_kg"]
        return np.hypot((m * ax + R) / (mx * N), m * v**2 * k / (my * N))
