"""Made-up ephemeris for tests: Moon and Sun on circular orbits, in the same CSV format as the
real file. Sizes and rates are roughly right; phases are arbitrary."""
import numpy as np

STEP = 600.0


def circular(t, radius, period, phase, tilt_deg):
    w = 2 * np.pi / period
    a, c, s = w * t + phase, np.cos(np.radians(tilt_deg)), np.sin(np.radians(tilt_deg))
    r = radius * np.stack([np.cos(a), np.sin(a) * c, np.sin(a) * s], -1)
    v = radius * w * np.stack([-np.sin(a), np.cos(a) * c, np.cos(a) * s], -1)
    return np.concatenate([r, v], -1)


def moon(t):
    return circular(t, 384400.0, 27.321661 * 86400, 2.0, 28.0)


def sun(t):
    return circular(t, 1.496e8, 365.25636 * 86400, 0.4, 23.44)


def write(path):
    t = np.arange(-3600.0, 260 * 3600 + STEP / 2, STEP)
    rows = np.column_stack([t, moon(t), sun(t)])
    with open(path, "w") as f:
        f.write("# synthetic circular-orbit ephemeris, tests only (geocentric; km, km/s, s)\n")
        f.write("t,mx,my,mz,mvx,mvy,mvz,sx,sy,sz,svx,svy,svz\n")
        for r in rows:
            f.write(",".join(repr(float(x)) for x in r) + "\n")
