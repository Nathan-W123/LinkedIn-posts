# Sources, units, frames

| Item | Value used | Source |
|---|---|---|
| Spacecraft states | Table 4-II rows in mission.py: GET, latitude (deg), longitude (deg E), altitude (nautical miles), inertial speed (ft/s), flight-path angle, heading | Apollo 13 Mission Report, MSC-02680, Sept 1970: https://apollojournals.org/afj/ap13fj/pdf/a13-mission-report-197007.pdf ; times, speeds, angles cross-checked with Orloff, Apollo by the Numbers: https://www.nasa.gov/wp-content/uploads/static/history/SP-4029/Apollo_13g_Transearth_Phase.htm and Apollo_13f_Translunar_Phase.htm |
| Free-return burn | -21.3, +4.1, -31.2 ft/s at 61:29:42.84 | Flight Journal, Day 3 part 4: https://apollojournals.org/afj/ap13fj/10day3-free-return.html |
| Speed-up burn (PC+2) | +833.0, -50.9, -213.9 ft/s at 79:27:38.30; radioed perigee 20.5 nmi, entry 142:39:22 | Flight Journal, Day 4 part 2: https://apollojournals.org/afj/ap13fj/13day4-leaving-moon.html |
| Closest approach | 254 km (137 nmi) | commonly quoted, e.g. https://www.wikipedia.org/wiki/Apollo13 ; Mission Report Table 4-III prints about 136 nmi at 77:20:57 |
| After the burn as flown | vacuum perigee 80.6 nmi, "no entry" | Mission Report Table 4-III; Goodman gives 78.9 nmi |
| Entry corridor and target | -5.25 to -7.40 deg, target -6.5 deg, at 400,000 ft | Goodman 2009, AIAA paper on Apollo 13 guidance: https://ntrs.nasa.gov/api/citations/20090026451/downloads/20090026451.pdf |
| Moon, Sun, Moon orientation, GM | JPL DE421 | Folkner, Williams & Boggs 2009, IPN Progress Report 42-178; numbers cut from the PyPI package de421 2008.1 (MIT) |
| Moon axes offset (principal to mean-Earth) | 0.30, 78.56, 67.92 arcsec | Williams, Boggs & Folkner 2008, JPL IOM 335-JW,DB,WF-20080314-001 |
| Earth orientation | IAU 2006/2000A, IERS-B UT1 and pole | ERFA and astropy-iers-data (BSD) |
| Earth ellipsoid / Moon radius | WGS84 / 1737.4 km | NGA; IAU WGCCRE |
| Textures | see textures/SOURCES.md | NASA, public domain |

**Clock:** GET 0 = range zero, 19:13:00 UTC, 11 April 1970. **Units:** 1 ft = 0.3048 m, 1 nmi = 1.852 km. **Integration frame:** ICRF axes, Earth-centred.

The PDFs were read through a text extraction of a scan. Digits were cross-checked against Apollo by the Numbers where both print them; latitudes and
longitudes exist only in the Mission Report, so they rest on the scan plus the coast checks below.

# Two readings the report does not spell out
1. **Heading at the Moon** is measured from Earth's north pole, not the Moon's. Coasting the 61:30 post-burn row to 79:27:39, the heading is off by 21.5 deg
   with the Moon's pole and 0.1 deg with Earth's. The speed-up burn implied by the two Moon rows is 857.7 or 860.48 ft/s; the report says 860.5.
2. **Latitude.** The rows just before the 30 h, 61 h and 105 h burns print about 0.1 deg more than the rows seconds later. That gap equals geodetic minus
   geocentric latitude, so those rows and the hour-4 row are converted; the rest are read as geocentric.
   This matters: reading the hour-30 post-burn row as geodetic would move the closest approach from 254 to 466 km. The test that decides it is the coast to
   hour 61, which is off by 0.009 deg as used and 0.127 deg the other way. Taking altitude along the geodetic vertical instead gives 258.3 km.

Agreement between rows with these readings: Earth-side coasts match to about 0.01 deg (0.02 deg from hour 79 to 105). The leg past the Moon, which magnifies
rounding, matches to 0.4 to 0.8 deg and 49 nmi.
Both readings were chosen from coasts BETWEEN rows, not from the closest approach or the entry result.
