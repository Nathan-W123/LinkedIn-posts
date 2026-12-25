# src: physics core (C++17)

Flies a spacecraft under point-mass Earth, Moon and Sun gravity, finds events, runs the burn Monte Carlo.
Frame: Earth-centred, ICRF axes. Units: km, km/s, TDB seconds since range zero (1970-04-11 19:13:00 UTC).
Earth is the origin and is itself pulled by Moon and Sun, so its own acceleration is subtracted (gravity.cpp).

| File | Job |
|---|---|
| constants.h | every constant, with its source |
| ephemeris.* | Moon/Sun table, cubic Hermite, O(1) lookup |
| gravity.* | acceleration; flags for Moon, Sun, Earth J2 |
| dop853.*, dop853_coefficients.h | 8(5,3) integrator, step control, dense output |
| tools/gen_dop853_coefficients.py | rebuilds the coefficient header from SciPy (BSD-3) |
| geodesy.* | WGS84 height, flight-path angle |
| events.* | closest approach, perigees, 121.92 km crossing, Moon impact |
| coast.* | one run: integrate + events + samples |
| lvlh.h, burn_errors.* | Moon-relative burn axes (Apollo P30), random burn errors |
| config.*, dispersion_main.cpp | `apollo13_dispersion CONFIG` |
| c_api.*, apollo13.py | C interface and Python wrapper |

Inputs: ephemeris CSV (t, Moon r v, Sun r v; uniform step), config file for the Monte Carlo.
Outputs: summary CSV; tracks as float32 (runs, samples, 3) plus `<tracks>.json`.

Build: `cmake -S . -B build && cmake --build build -j2`, then `build/apollo13_dispersion my.cfg`.
Python: put src/ on sys.path, `from apollo13 import Core`. APOLLO13_LIB overrides the library path.
Used by: tests/, experiments/.

Gotchas
- atol is in km; velocity uses atol/1000 km/s.
- No atmosphere. Runs that reach entry are continued in vacuum only to get the vacuum perigee.
- Entry angle is inertial, against the geocentric horizontal. Heights are geodetic. Pole = ICRF Z.
- Hitting the Moon always stops a run. stop_at_entry does nothing when going backward in time.
- return_perigee = first perigee after leaving 66,200 km from the Moon; only a label, not physics.
- Config paths are relative to the current directory. Unknown keys are errors.
- a13_events in c_api.h and _Events in apollo13.py must stay identical.
