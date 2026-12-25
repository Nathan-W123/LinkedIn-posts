# src/ - lap-time optimiser core (C++17, header-only pieces + one main)
Builds `build/lapopt` (`make core`). Reads data/car.json and data/processed/track.csv, prints one JSON object.

| File | Job |
|---|---|
| car.hpp | JSON numbers -> car; tyre limits, drive, brake, lateral speed limit, all with derivatives |
| track.hpp | track.csv -> evenly spaced mesh (periodic cubic splines) |
| line.hpp | offset n(s) as periodic cubic B-spline, exact path curvature, chain rule back to control points |
| profile.hpp | speed profile (trapezoidal forward + backward pass in v^2) and its exact adjoint |
| objective.hpp | lap time / path length / curvature objective + gradient |
| optimizer.hpp | projected L-BFGS with a smoothing metric |
| main.cpp | options, coarse-to-fine loop, output files |

Options (`--name value`): car, track, out (folder), set KEY=VAL (repeatable car override), mu-scale, width-delta (full
road width), grade 0/1, goal time|length|curvature, start center|left|right|random:SEED|FILE, knot (m), levels, refine
(mesh points per csv point), smooth, ell (metric length, m), iters (per stage), ftol, taus (list), save-knots FILE,
gradcheck 1, eps, check-tau, verbose 1. `--mode profile --path FILE --ds D [--periodic 1 | --v0 --v1]`: speed only.

Used by: experiments/ and tests/ (through experiments/lapopt.py). Output formats: results/context.md.

Gotchas
- Knots are 2 m, not 8-12 m. n(s) is measured from a centerline that itself has 7 m radii, so coarse knots cannot
  cancel its wiggles: they give a ROUGHER path and a slower lap (see summary.json studies.knot). Path smoothness comes
  from `smooth` * integral (dkappa/ds)^2 ds instead. Reported times never include that term.
- Keep the mesh about 4x finer than the knots; with 1.5 m knots on a 1 m mesh the optimiser exploited the mesh by 0.2 s.
- The exact lap time has kinks (min over nodes). `taus` rounds them during optimisation only, last stage is tau = 0.
- Exact lap time in the history can rise (up to 0.03 s) on some accepted steps: steps are accepted on the smoothed objective.
- Grade adds only g sin(theta); vertical curvature (load change over crests) is not modelled.
- mu is flat outside 500-12000 N per tyre; no speed above 115 m/s is considered.
- Drive is rear-axle traction with load transfer h/L*Fx; `usage` is for the whole-car ellipse, so it stays below 1 at
  rear traction limit.
