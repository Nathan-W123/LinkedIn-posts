# data/
Inputs and unit/frame conversions. Every number has a source in SOURCES.md.

| File | What |
|---|---|
| mission.py | Documented states, burns, corridor, comparison values |
| frames.py | Clock, DE421 Moon/Sun, body orientation, report row <-> vector (both ways) |
| de421_april1970.npz | April 1970 cut-out of JPL DE421, so everything works offline |
| de421_april1970.npz.b64 | The same file as text; run_all.sh unpacks it if the .npz is missing |
| extract_de421.py | How that cut-out was made (no need to rerun) |
| make_ephemeris.py | Writes ephemeris.csv (600 s table) for the C++ core |
| textures/ | NASA Earth and Moon maps, star list, licences. Only video/ needs them. If missing, download list in textures/SOURCES.md |

Run: `python3 make_ephemeris.py`. Used by experiments/, tests/, video/.
Gotchas: heading and latitude conventions (end of SOURCES.md). t = 0 is range zero, 19:13:00 UTC. IERS downloads are switched off.
