"""Thin ctypes wrapper around libapollo13.so.

    from apollo13 import Core
    core = Core("data/ephemeris.csv")
    res = core.coast(t0, y0, t_end, sample_times=ts)
    res.entry.fpa_deg, res.samples

Units: km, km/s, TDB seconds since range zero (1970-04-11 19:13:00 UTC). Geocentric ICRF axes.
"""
import ctypes as ct
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

NO_MOON, NO_SUN, EARTH_J2 = 1, 2, 4
MAX_PERIGEES = 16
STATUS = {0: "reached_end", 1: "stopped_at_entry", 2: "hit_moon", -1: "bad_input",
          -2: "outside_ephemeris", -3: "step_failure"}

_D, _V6 = ct.c_double, ct.c_double * 6


class _Events(ct.Structure):  # must match a13_events in c_api.h
    _fields_ = (
        [(n, ct.c_int32) for n in ("status", "moon_interior", "moon_impact", "entry_found",
                                   "n_perigee", "return_perigee")]
        + [(n, ct.c_int64) for n in ("n_steps", "n_rejected", "n_rhs")]
        + [("t_stop", _D), ("y_stop", _V6),
           ("moon_t", _D), ("moon_distance", _D), ("moon_y", _V6),
           ("impact_t", _D),
           ("entry_t", _D), ("entry_y", _V6), ("entry_altitude", _D), ("entry_speed", _D),
           ("entry_fpa_deg", _D),
           ("perigee_t", _D * MAX_PERIGEES), ("perigee_altitude", _D * MAX_PERIGEES),
           ("perigee_moon_distance", _D * MAX_PERIGEES), ("perigee_y", _V6 * MAX_PERIGEES)])


@dataclass
class MoonApproach:
    t: float
    distance: float      # km from the Moon's centre
    state: np.ndarray    # geocentric
    interior: bool       # False: nearest point is only an end of the path


@dataclass
class Perigee:
    t: float
    altitude: float      # km, geodetic (WGS84)
    moon_distance: float
    state: np.ndarray


@dataclass
class Entry:
    t: float
    state: np.ndarray
    altitude: float
    speed: float         # km/s, inertial
    fpa_deg: float       # inertial, geocentric horizontal; negative = descending


@dataclass
class CoastResult:
    status: str
    t_stop: float
    y_stop: np.ndarray
    samples: np.ndarray | None        # (n, 6); NaN where the path was not flown
    moon: MoonApproach
    moon_impact_t: float | None
    entry: Entry | None
    perigees: list[Perigee]
    return_perigee: Perigee | None    # first perigee after leaving the Moon's neighbourhood
    n_steps: int
    n_rejected: int
    n_rhs: int


class Core:
    def __init__(self, ephemeris, lib=None):
        path = lib or os.environ.get("APOLLO13_LIB") or \
            Path(__file__).resolve().parent.parent / "build" / "libapollo13.so"
        if not Path(path).exists():
            raise FileNotFoundError(f"{path} missing: cmake -S . -B build && cmake --build build")
        self._lib = L = ct.CDLL(str(path))
        pd, vp = ct.POINTER(_D), ct.c_void_p
        for name, res, args in (
            ("a13_load", vp, [ct.c_char_p]),
            ("a13_free", None, [vp]),
            ("a13_last_error", ct.c_char_p, []),
            ("a13_ephemeris_span", None, [vp, pd, pd]),
            ("a13_body_state", ct.c_int, [vp, ct.c_int, _D, pd]),
            ("a13_coast", ct.c_int, [vp, _D, pd, _D, _D, _D, ct.c_int, ct.c_int, ct.c_int64,
                                     pd, pd, ct.POINTER(_Events)]),
            ("a13_fixed_steps", ct.c_int, [vp, _D, pd, _D, ct.c_int64, ct.c_int, pd]),
            ("a13_lvlh_axes", ct.c_int, [vp, _D, pd, pd]),
            ("a13_acceleration", None, [vp, _D, pd, ct.c_int, pd]),
            ("a13_geodetic_altitude", _D, [pd]),
        ):
            f = getattr(L, name)
            f.restype, f.argtypes = res, args
        self._core = L.a13_load(os.fsencode(ephemeris))
        if not self._core:
            raise RuntimeError(L.a13_last_error().decode())
        a, b = _D(), _D()
        L.a13_ephemeris_span(self._core, a, b)
        self.t_first, self.t_last = a.value, b.value

    def __del__(self):
        if getattr(self, "_core", None):
            self._lib.a13_free(self._core)
            self._core = None

    @staticmethod
    def _in(x, n):
        a = np.ascontiguousarray(x, dtype=np.float64)
        if a.shape != (n,):
            raise ValueError(f"expected {n} numbers, got shape {a.shape}")
        return a

    @staticmethod
    def _p(a):
        return a.ctypes.data_as(ct.POINTER(_D))

    @staticmethod
    def _flags(moon, sun, j2):
        return (0 if moon else NO_MOON) | (0 if sun else NO_SUN) | (EARTH_J2 if j2 else 0)

    @staticmethod
    def _check(status):
        if status < 0:
            raise RuntimeError(f"apollo13 core: {STATUS[status]}")

    def coast(self, t0, y0, t_end, rtol=1e-12, atol=1e-9, moon=True, sun=True, j2=False,
              stop_at_entry=True, sample_times=None) -> CoastResult:
        """Integrate from t0 to t_end (backward if t_end < t0). Raises RuntimeError on failure.

        atol is in km; the velocity tolerance is atol/1000 km/s.
        stop_at_entry has no effect going backward.
        """
        y0 = self._in(y0, 6)
        ts = out = None
        if sample_times is not None:
            ts = np.ascontiguousarray(sample_times, dtype=np.float64)
            ts = self._in(ts, ts.size)
            out = np.empty((ts.size, 6))
        ev = _Events()
        self._check(self._lib.a13_coast(
            self._core, t0, self._p(y0), t_end, rtol, atol, self._flags(moon, sun, j2),
            int(stop_at_entry), 0 if ts is None else ts.size,
            None if ts is None else self._p(ts), None if out is None else self._p(out),
            ct.byref(ev)))
        perigees = [Perigee(ev.perigee_t[i], ev.perigee_altitude[i], ev.perigee_moon_distance[i],
                            np.array(ev.perigee_y[i]))
                    for i in range(min(ev.n_perigee, MAX_PERIGEES))]
        return CoastResult(
            status=STATUS[ev.status], t_stop=ev.t_stop, y_stop=np.array(ev.y_stop), samples=out,
            moon=MoonApproach(ev.moon_t, ev.moon_distance, np.array(ev.moon_y),
                              bool(ev.moon_interior)),
            moon_impact_t=ev.impact_t if ev.moon_impact else None,
            entry=Entry(ev.entry_t, np.array(ev.entry_y), ev.entry_altitude, ev.entry_speed,
                        ev.entry_fpa_deg) if ev.entry_found else None,
            perigees=perigees,
            return_perigee=perigees[ev.return_perigee] if ev.return_perigee >= 0 else None,
            n_steps=ev.n_steps, n_rejected=ev.n_rejected, n_rhs=ev.n_rhs)

    def _body(self, body, t):
        y = np.empty(6)
        self._check(self._lib.a13_body_state(self._core, body, t, self._p(y)))
        return y

    def moon_state(self, t):
        return self._body(0, t)

    def sun_state(self, t):
        return self._body(1, t)

    def lvlh_axes(self, t, y):
        """3x3 matrix, rows X, Y, Z in ICRF. dv_icrf = axes.T @ dv_lvlh."""
        m = np.empty(9)
        self._check(self._lib.a13_lvlh_axes(self._core, t, self._p(self._in(y, 6)), self._p(m)))
        return m.reshape(3, 3)

    def acceleration(self, t, r, moon=True, sun=True, j2=False):
        a = np.empty(3)
        self._lib.a13_acceleration(self._core, t, self._p(self._in(r, 3)),
                                   self._flags(moon, sun, j2), self._p(a))
        return a

    def fixed_steps(self, t0, y0, t_end, n, moon=True, sun=True, j2=False):
        """n equal DOP853 steps without error control (order-of-convergence test)."""
        y = np.empty(6)
        self._check(self._lib.a13_fixed_steps(self._core, t0, self._p(self._in(y0, 6)), t_end, n,
                                              self._flags(moon, sun, j2), self._p(y)))
        return y

    def geodetic_altitude(self, r):
        return self._lib.a13_geodetic_altitude(self._p(self._in(r, 3)))
