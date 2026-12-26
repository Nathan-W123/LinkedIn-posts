"""Time histories of the film's failures, integrated from forces. SI time (s); mm, deg, bar, K.

Real events last milliseconds: play them slowed with resample(). The shape is
kept; only the clock is stretched. Every function returns a dict of equal-length
arrays plus a few scalars. Gas shares fresh + burning + burnt = 1.
"""
from functools import lru_cache
import numpy as np
from . import engine as e

A = e.PISTON_AREA_M2
PATM = e.P_ATM * 1e5
G = 9.81
GAM = 1.30                                # one constant ratio for the hot gas


def _burn(t, dur):
    x = np.clip(np.asarray(t, float) / dur, 0, 1)
    return (1 - np.exp(-5 * x**3)) / (1 - np.exp(-5.0))


def _shares(t, dur):
    x = _burn(t, dur)
    old = _burn(np.asarray(t) - dur * 0.6, dur)
    return dict(fresh=1 - x, burning=x - old, burnt=old, x_burnt=x)


def resample(d, n, t0=None, t1=None):
    """The same history on n evenly spaced times (n = film frames): plain slow motion."""
    t = d["t"]
    tt = np.linspace(t[0] if t0 is None else t0, t[-1] if t1 is None else t1, n)
    return {k: (tt if k == "t" else np.interp(tt, t, v))
            if isinstance(v, np.ndarray) and v.shape == t.shape else v for k, v in d.items()}


def shot(upside_down=False, gas_h=40.0, t_end=0.030):
    """Loose piston in a tube with one closed end; a charge at 1 atm is burnt once.

    The piston starts gas_h (mm) from the closed end. Default: closed at the top
    by the head, piston leaves the open lower end. upside_down=True: closed at the
    bottom, piston shoots up and out. Keys: t, travel (mm along the tube), z
    (crown, engine coordinates; if upside_down, height above the closed end), v
    (m/s along the tube), p, T, gas shares, i_exit (crown passes the open end).
    """
    m, drag, burn = 0.40, 40.0, 0.004     # kg, N ring friction, s
    q = 2.15e6                            # J/kg, as in engine.py
    tube = (e.ROOF_Z - e.BORE_BOTTOM_Z) / 1e3
    x0 = gas_h / 1e3
    mass = PATM * A * x0 / (e.R_GAS * 300.0)
    n = 6000
    t = np.linspace(0, t_end, n)
    dt = t[1]
    X, v, p = np.empty(n), np.zeros(n), np.empty(n)
    X[0], p[0] = x0, PATM
    grav = -G if upside_down else G
    xb = _burn(t, burn)
    i_exit = n - 1
    out = False
    for i in range(n - 1):
        F = (p[i] - PATM) * A + m * grav
        if not out:
            F = F - np.sign(v[i]) * drag if v[i] else np.sign(F) * max(abs(F) - drag, 0.0)
        v[i + 1] = v[i] + F / m * dt
        X[i + 1] = X[i] + v[i + 1] * dt
        if not out and X[i + 1] >= tube:
            out, i_exit = True, i + 1
        if out:                           # open end: pressure vents in about a millisecond
            p[i + 1] = PATM + (p[i] - PATM) * np.exp(-dt / 0.0008)
        else:
            dQ = mass * q * (xb[i + 1] - xb[i])
            p[i + 1] = p[i] * (X[i] / X[i + 1])**GAM + (GAM - 1) * dQ / (A * X[i + 1])
    T = p * A * np.minimum(X, tube) / (mass * e.R_GAS)
    T[i_exit:] = T[i_exit] * (p[i_exit:] / p[i_exit])**((GAM - 1) / GAM)
    z = X * 1e3 if upside_down else e.ROOF_Z - X * 1e3
    return dict(t=t, travel=(X - x0) * 1e3, z=z, v=v, p=p / 1e5, T=T, i_exit=i_exit,
                t_exit=t[i_exit], v_exit=v[i_exit], **_shares(t, burn))


# One push on a crank. Same charge, same trapped burnt gas and same friction in
# both runs; ONLY the turning inertia differs.
J_LIGHT = 0.004                           # kg m2: bare crank throw and rod
J_FLYWHEEL = 0.16                         # kg m2: with the 270 mm steel flywheel
PUSH_CHARGE_BAR = 8.0                     # charge pressure at the top before the spark
DRAG_COULOMB = 3.0                        # Nm, rubbing
DRAG_VISCOUS = 0.12                      # Nm s/rad, oil and air: grows with speed


def _one_push(J, t_end, n):
    t = np.linspace(0, t_end, n)
    dt = t[1]
    phi, w = np.empty(n), np.zeros(n)
    p, T = np.empty(n), np.empty(n)
    phi[0] = np.radians(8.0)              # just past the top
    # lookups for speed
    grid = np.arange(0, 361.0)
    Vg = e.volume_cc(grid) * 1e-6
    d1g, d2g = e.dz_dphi(grid) / 1e3, e.d2z_dphi2(grid) / 1e3

    def geo(ph):
        a = np.degrees(ph) % 360
        i = int(a)
        f = a - i
        return tuple(g[i] * (1 - f) + g[i + 1] * f for g in (Vg, d1g, d2g))

    V, d1, d2 = geo(phi[0])
    p[0], T[0] = PUSH_CHARGE_BAR * 1e5, 600.0
    mR = p[0] * V / T[0]
    burn = 0.004
    xb = _burn(t, burn)
    for i in range(n - 1):
        Je = J + e.M_RECIP * d1 * d1
        Tq = -(p[i] - PATM) * A * d1 - e.M_RECIP * d1 * d2 * w[i]**2
        fr = DRAG_COULOMB
        if abs(w[i]) < 0.05 and abs(Tq) < fr:
            w[i + 1] = 0.0
        else:
            s = np.sign(w[i]) if w[i] else np.sign(Tq)
            w1 = w[i] + (Tq - s * fr - DRAG_VISCOUS * w[i]) / Je * dt
            w[i + 1] = 0.0 if w1 * w[i] < 0 and abs(Tq) < fr else w1
        phi[i + 1] = phi[i] + w[i + 1] * dt
        V1, d1, d2 = geo(phi[i + 1])
        area = 2 * A + np.pi * e.BORE / 1e3 * V1 / A
        dQ = mR / e.R_GAS * e.Q_CHARGE * (xb[i + 1] - xb[i]) - 40.0 * area * (T[i] - 400.0) * dt
        p[i + 1] = p[i] * (V / V1)**GAM + (GAM - 1) * dQ / V1
        leak = np.exp(-dt / 1.5)          # slow seep past the rings, towards 1 atm
        p[i + 1] = PATM + (p[i + 1] - PATM) * leak
        V = V1
        T[i + 1] = p[i + 1] * V / mR
    phi_d = np.degrees(phi)
    return dict(t=t, theta=phi_d, rpm=w * 30 / np.pi, z=e.piston_crown_z(phi_d), p=p / 1e5, T=T,
                turns=phi_d / 360, max_theta=phi_d.max(), end_theta=phi_d[-1], **_shares(t, burn))


@lru_cache(maxsize=4)
def crank_no_flywheel(t_end=0.6, n=24000):
    """One push, almost no inertia. Past the bottom, stopped on the way up by the
    trapped gas and friction, rocks back and settles before ever reaching the top."""
    return _one_push(J_LIGHT, t_end, n)


@lru_cache(maxsize=4)
def crank_with_flywheel(t_end=3.0, n=45000):
    """The same push and gas with a flywheel: over the top, turn after turn, slowing.

    Honest note: the burnt gas stays trapped (no valves yet), so it acts as a leaky
    spring. The flywheel adds no energy. It turns slower for the same energy, so
    oil drag, which grows with speed, takes less from it per turn.
    """
    return _one_push(J_FLYWHEEL, t_end, n)


# Running engine: the full four-stroke gas torque against a steady load.
J_MODEST = 0.12


def _run(cyls, rpm, cycles, J, size=1.0, step=0.5):
    th = np.arange(0, 720 * cycles + step / 2, step)
    dphi = np.radians(step)
    g = size * sum(e.gas_torque(th, c) for c in cyls)
    load = np.trapezoid(e.gas_torque(np.arange(0, 720.1, step)), dx=dphi) / (4 * np.pi) * len(cyls) * size
    Je = J + size * sum(e.M_RECIP * (e.dz_dphi(th, c) / 1e3)**2 for c in cyls)
    work = np.concatenate([[0], np.cumsum((g[1:] + g[:-1]) / 2 - load) * dphi])
    # energy balance: Je w^2 / 2 = E0 + work; find E0 so the time-mean speed is rpm
    lo, hi = -work.min() * 1.0001, -work.min() + 50 * J * (rpm * np.pi / 30)**2
    for _ in range(60):
        E0 = (lo + hi) / 2
        w = np.sqrt(2 * np.maximum(E0 + work, 1e-9) / Je)
        T = np.sum(2 * dphi / (w[1:] + w[:-1]))
        if th[-1] / 6 / T < rpm:
            lo = E0
        else:
            hi = E0
    t = np.concatenate([[0], np.cumsum(2 * dphi / (w[1:] + w[:-1]))])
    r = w * 30 / np.pi
    st = e.gas_state(th, cyls[0])
    return dict(t=t, theta=th, rpm=r, torque=g, load=load, z=e.piston_crown_z(th, cyls[0]),
                p=st["p"], T=st["T"], fresh=st["fresh"], burning=st["burning"], burnt=st["burnt"],
                fluctuation=(r.max() - r.min()) / rpm)


def one_cylinder_run(rpm=900.0, cycles=4, J=J_MODEST):
    """One four-stroke cylinder at full push: surges each power stroke, sags for the rest.
    fluctuation = (max - min) / mean speed. Gas shares are cylinder 1's."""
    return _run((0,), rpm, cycles, J)


def four_cylinder_run(rpm=900.0, cycles=4, J=J_MODEST, same_power=False):
    """Four of the same cylinders, taking turns, on the same flywheel.

    By default the engine also does four times the work (as in the film, where three
    cylinders are added). same_power=True scales each cylinder to a quarter, so
    only the turn-taking differs from one_cylinder_run().
    """
    return _run((0, 1, 2, 3), rpm, cycles, J, 0.25 if same_power else 1.0)


def exhaust_open_early(open_at=30.0):
    """Exhaust valve starts opening open_at deg after firing TDC instead of 130.

    Returns a (deg, 0..180), p_right, p_wrong (bar) and power_stroke_work_lost
    (share of the work done above atmospheric pressure over the power stroke).
    """
    out = {}
    a = np.arange(0, 180.01, 0.25)
    W = []
    for k, ev in (("p_right", e.EVO), ("p_wrong", float(open_at))):
        c = e.cycle(evo=ev)
        out[k] = np.interp(a, c["a"], c["p"])
        W.append(np.trapezoid(out[k] - e.P_ATM, e.volume_cc(a)))
    return dict(a=a, power_stroke_work_lost=1 - W[1] / W[0], **out)
