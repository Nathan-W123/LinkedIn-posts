"""Time scales, Moon/Sun positions, body orientation, and mission-report states -> vectors.

Time everywhere: t = TDB seconds since range zero, 1970-04-11 19:13:00 UTC (Mission Report).
Axes everywhere: ICRF directions, origin at Earth's centre, km and km/s."""
from pathlib import Path
import numpy as np
from numpy.polynomial import chebyshev as C
import erfa
from astropy.time import Time
import astropy.units as u
from astropy.utils import iers
iers.conf.auto_download = False          # work offline; IERS-B ships with astropy

HERE = Path(__file__).parent
FT, NMI = 0.0003048, 1.852               # km (exact)
RE, FLAT = 6378.137, 1 / 298.257223563   # WGS84
RM = 1737.4                              # IAU/WGCCRE mean radius
EMRAT = 81.3005690699153                 # DE421 Earth/Moon mass ratio
T_ZERO = Time("1970-04-11 19:13:00", scale="utc")
JD_ZERO = T_ZERO.tdb.jd1, T_ZERO.tdb.jd2
_Z = dict(np.load(HERE / "de421_april1970.npz"))


def get(h, m=0, s=0.0):
    """Ground elapsed time -> t. (The 1970 UTC rate offset is < 0.01 s over the flight.)"""
    return 3600.0 * h + 60.0 * m + s


def _cheb(name, t):
    c, start, span = _Z[name], float(_Z[name + "_start"]), float(_Z[name + "_span"])
    d = (JD_ZERO[0] - start) + JD_ZERO[1] + t / 86400.0
    i = int(d // span); x = 2 * (d - i * span) / span - 1
    k = c[i].T
    return C.chebval(x, k), C.chebval(x, C.chebder(k)) * 2 / (span * 86400.0)


def moon(t):
    return _cheb("moon", t)


def sun(t):
    (s, sv), (b, bv), (m, mv) = _cheb("sun", t), _cheb("earthmoon", t), _cheb("moon", t)
    f = 1 / (1 + EMRAT)                  # Earth = barycentre - moon * f
    return s - (b - m * f), sv - (bv - mv * f)


def _rx(a): c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
def _ry(a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
def _rz(a): c, s = np.cos(a), np.sin(a); return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


def moon_matrix(t):
    """ICRF -> selenographic (mean Earth / polar axis) from DE421 librations.
    PA->ME angles: Williams, Boggs & Folkner 2008, JPL IOM 335-JW,DB,WF-20080314-001."""
    (phi, th, psi), _ = _cheb("librations", t)
    as_ = np.pi / 648000
    return _rx(-0.30 * as_) @ _ry(-78.56 * as_) @ _rz(-67.92 * as_) @ _rz(psi) @ _rx(th) @ _rz(phi)


def earth_matrix(t):
    """ICRF -> Earth-fixed (ITRS), IAU 2006/2000A with IERS-B UT1 and polar motion."""
    T = T_ZERO.tdb + t / 86400.0 * u.day
    tab = iers.IERS_B.open()
    T.delta_ut1_utc = tab.ut1_utc(T.utc).to_value("s")
    xp, yp = (v.to_value("rad") for v in tab.pm_xy(T.utc))
    return erfa.c2t06a(T.tt.jd1, T.tt.jd2, T.ut1.jd1, T.ut1.jd2, xp, yp)


def true_pole(t):
    T = T_ZERO.tt.jd2 + t / 86400.0
    return erfa.pnm06a(T_ZERO.tt.jd1, T)[2]


def report_state(body, t, lat, lon, alt_nmi, v_fps, fpa, heading, moon_radius=RM):
    """One row of Mission Report Table 4-II -> geocentric ICRF state. Angles in degrees, lon + east.
    Latitude is geocentric, velocity is 'space-fixed' (inertial, body-centred), flight-path angle
    is from the body-centred local horizontal, heading is east of north.
    Moon rows: 'north' for the heading is Earth's pole, not the Moon's. The report does not say so; it was
    inferred because the documented pre-burn coast only agrees with that reading (see data/context.md)."""
    la, lo, ga, he = np.radians([lat, lon, fpa, heading])
    n = np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
    if body == "Earth":
        M, pole = earth_matrix(t), true_pole(t)
        # latitude from the centre; altitude measured above the ellipsoid along the same line (fine at these heights)
        rs = RE * (1 - FLAT) / np.sqrt((1 - FLAT) ** 2 * np.cos(la) ** 2 + np.sin(la) ** 2)
        p = n * (rs + alt_nmi * NMI)
        r0, v0 = np.zeros(3), np.zeros(3)
    else:
        M = moon_matrix(t); pole = true_pole(t); p = n * (moon_radius + alt_nmi * NMI); r0, v0 = moon(t)
    r = M.T @ p; u = r / np.linalg.norm(r)
    e = np.cross(pole, u); e /= np.linalg.norm(e); nn = np.cross(u, e)
    v = v_fps * FT * (np.sin(ga) * u + np.cos(ga) * (np.cos(he) * nn + np.sin(he) * e))
    return np.r_[r0 + r, v0 + v]


def describe(body, t, y, moon_radius=RM):
    """State -> (lat, lon, alt_nmi, v_fps, fpa, heading): inverse of report_state."""
    if body == "Earth": M, pole, r, v = earth_matrix(t), true_pole(t), y[:3], y[3:]
    else:
        m, mv = moon(t); M = moon_matrix(t); pole, r, v = true_pole(t), y[:3] - m, y[3:] - mv
    p = M @ r; R = np.linalg.norm(r); u = r / R
    if body == "Earth":
        lon, lat = np.arctan2(p[1], p[0]), np.arcsin(p[2] / R); h = R - RE * (1 - FLAT) / np.sqrt((1 - FLAT) ** 2 * np.cos(lat) ** 2 + np.sin(lat) ** 2)
    else: lon, lat, h = np.arctan2(p[1], p[0]), np.arcsin(p[2] / R), R - moon_radius
    e = np.cross(pole, u); e /= np.linalg.norm(e); nn = np.cross(u, e); V = np.linalg.norm(v)
    return np.array([np.degrees(lat), np.degrees(lon), h / NMI, V / FT,
                     np.degrees(np.arcsin(v @ u / V)), np.degrees(np.arctan2(v @ e, v @ nn))])
