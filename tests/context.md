# tests/

Physics checks for the ray tracer (`build/libkerr.so` through `src/raymap.py`) and `src/disk.py`.
`reference.py` never imports from `src/`.

Files
- `reference.py`: shadow curve (Bardeen 1973), bisection of the shadow edge, a Cartesian
  Kerr-Schild ray integrator (scipy DOP853), circular orbits and Page-Thorne flux from the metric.
- `test_shadow.py`: zero-spin circle, spinning shadow edge, screen orientation, `trace_map` vs `trace_rays`.
- `test_independent.py`: ray-by-ray comparison with the Kerr-Schild integrator.
- `test_conserved.py`: drift limits, convergence, disk hits at the render tolerance.
- `test_disk.py`: ISCO, orbits, flux, redshift, frame dragging.
- `test_batch.py`: eight-at-a-time tracer vs the one-at-a-time tracer.
- `test_critical.py`: exact edge curve (`src/critical.py`) vs traced rays at the video camera.

Run: `make test`, or `python3 -m pytest -q tests` after `make`. About 30 s on 2 cores.
Inputs: the built library. Outputs: none.
Used by: `experiments/validate.py` imports `reference.py` and helpers from `test_independent.py`.

Gotchas
- Units G = c = M = 1. Rays are traced into the past, so the reference uses the outgoing
  Kerr-Schild form. The usual ingoing form is singular where these rays meet the horizon.
- Screen right is +phi, so prograde light (lam > 0) is on the left and the flat side is left.
- The tracer keeps 3 disk-plane crossings, the reference keeps all; counts are compared up to 3.
- For a camera exactly on the equator the first "crossing" can be the camera itself (r1 = rcam).
- dE from `trace_rays` is the residual of the radial null condition. Energy itself is scaled to 1.
- `isco(1)` is checked by formula only; the numerical root needs a < 1.
