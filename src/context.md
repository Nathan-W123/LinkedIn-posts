# src: physics core

| File | Job |
|---|---|
| `geodesic.hpp/.cpp` | one light ray in the Kerr metric: launch, adaptive Dormand-Prince 5(4), one at a time or eight side by side, disk crossings, drift monitor |
| `critical.py` | exact shadow edge from theory, independent of the tracer |
| `raymap.cpp` | C interface: ray lists, and full-frame maps supersampled at edges |
| `raymap.py` | ctypes wrapper, returns numpy arrays |
| `disk.py` | innermost stable orbit, orbital speed, frame dragging, Page-Thorne heating, redshift |

In: spin, camera distance and angle, screen size. Out: per ray, where it ends, up to two disk crossings, its constants.
Build: `make`. Check: `make test`. Used by `video/`, `tests/`, `experiments/`.

Why 1/r: with w = 1/r and a unit direction vector n, the equations are polynomials. No trouble at the
horizon, the poles or infinity, and turning points need no sign switching. Only the radial part of the
azimuth blows up at the horizon, so it is tracked separately and ignored in the last 0.1%.

Gotchas
- Rays run backward from the camera, but `lam` = L_z/E belongs to the real, forward-moving photon.
- `dE` is the leftover of the radial equation, not a separate energy test: energy is scaled to 1.
- Tolerance 1e-6 is enough for pictures, 1e-4 is not.
- Camera exactly on the equator reports a crossing at its own position.
