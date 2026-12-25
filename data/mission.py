"""Documented Apollo 13 numbers used by the project. Sources: data/SOURCES.md.
Row = (body, GET seconds, lat, lon E, altitude nmi, inertial speed ft/s, flight-path angle, heading)."""
import numpy as np
from frames import FLAT, get

def _gc(lat):
    """Four Earth rows (4:01, and just before the burns at 30:40, 61:29, 105:18) print the geodetic latitude of the ground point.
    Coasting between rows shows the other rows are geocentric to ~0.01 deg; these convert to match."""
    return np.degrees(np.arctan((1 - FLAT) ** 2 * np.tan(np.radians(lat))))

# Apollo 13 Mission Report (MSC-02680), Table 4-II
ROWS = {
    "sivb_sep":  ("Earth", get(4, 1, 0.8), _gc(31.95), -105.30, 12455.83, 16619.0, 61.092, 91.491),
    "mcc2_ign":  ("Earth", get(30, 40, 49.6), _gc(22.93), -101.85, 121381.93, 4682.5, 77.464, 112.843),
    "mcc2_cut":  ("Earth", get(30, 40, 53.1), 22.80, -101.86, 121385.43, 4685.6, 77.743, 112.751),
    "free_ign":  ("Earth", get(61, 29, 43.5), _gc(20.85), 159.70, 188371.38, 3065.8, 79.364, 115.464),
    "free_cut":  ("Earth", get(61, 30, 17.7), 20.74, 159.56, 188393.19, 3093.2, 79.934, 116.54),
    "speed_ign": ("Moon", get(79, 27, 39.0), 3.73, 65.46, 5465.26, 4547.7, 72.645, -116.308),
    "speed_cut": ("Moon", get(79, 32, 2.8), 3.62, 64.77, 5658.68, 5020.2, 64.784, -117.886),
    "mcc3_ign":  ("Earth", get(105, 18, 28.0), _gc(19.63), -136.84, 152224.32, 4457.8, -79.673, 114.134),
    "mcc3_cut":  ("Earth", get(105, 18, 42.0), 19.50, -136.90, 152215.52, 4456.6, -79.765, 114.242),
    "mcc4_ign":  ("Earth", get(137, 39, 51.5), 11.35, 113.39, 37808.58, 10109.1, -72.369, 118.663),
    "mcc4_cut":  ("Earth", get(137, 40, 13.0), 11.34, 113.32, 37776.05, 10114.6, -72.373, 118.660),
}
# Burns as radioed to the crew (Apollo 13 Flight Journal), ft/s, local-vertical frame X, Y, Z
FREE_RETURN_DV = np.array([-21.3, 4.1, -31.2])     # Earth-centred frame, 61:29:42.84
SPEED_UP_DV = np.array([833.0, -50.9, -213.9])     # Moon-centred frame, 79:27:38.30
T_FREE = (ROWS["free_ign"][1] + ROWS["free_cut"][1]) / 2       # impulse at mid-burn
T_SPEED = (ROWS["speed_ign"][1] + ROWS["speed_cut"][1]) / 2
# Entry corridor and target at 400,000 ft: Goodman 2009 (NTRS 20090026451)
SHALLOW, STEEP, TARGET = -5.25, -7.40, -6.50
# Values to compare against
DOC = dict(perilune_km=254.0, perilune_t=get(77, 20, 57), perilune_before_nmi=63.2, perilune_before_t=get(77, 28, 39),
           flown_perigee_nmi=80.6, pad_ei_t=get(142, 39, 22), pad_perigee_nmi=20.5, imu_fpa=-7.11,
           free_ei_t=get(151, 45), ei_t=get(142, 40, 45.7), ei_fpa=-6.269, ei_speed_fps=36210.6,
           speed_dv_fps=860.5)
