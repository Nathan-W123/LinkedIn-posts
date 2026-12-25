"""Write ephemeris.csv (Moon and Sun, 600 s steps) for the C++ core from the DE421 cut-out."""
from pathlib import Path
import numpy as np
import frames as F
t = np.arange(-7200.0, 300 * 3600 + 1, 600.0)
rows = np.array([np.r_[x, *F.moon(x), *F.sun(x)] for x in t])
head = ("JPL DE421 (Folkner, Williams & Boggs 2009, IPN PR 42-178), geocentric ICRF, km and km/s\n"
        "t = TDB seconds since 1970-04-11 19:13:00 UTC (Apollo 13 range zero)\n"
        "t,mx,my,mz,mvx,mvy,mvz,sx,sy,sz,svx,svy,svz")
np.savetxt(Path(__file__).with_name("ephemeris.csv"), rows, delimiter=",", header=head, fmt="%.12g")
print("ephemeris.csv", rows.shape)
