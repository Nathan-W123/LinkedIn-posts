# experiments/

Fuller versions of the checks in `tests/`, with measured errors written to `results/`.

Files
- `validate.py`: runs everything and writes the three result files.
- `validate_disk.py`: the disk part (`src/disk.py`), called by `validate.py`.

Run: `make`, then `python3 experiments/validate.py`. About 1.5 min on 2 cores.
Exit code is 1 if any check fails or the disk part could not run.
Inputs: `build/libkerr.so`, `src/raymap.py`, `src/disk.py`, `tests/reference.py`.
Outputs: `results/validation.json`, `results/validation.md`, `results/shadow_edge.npz`.
Used by: any number quoted in the video or post should come from these outputs.

Gotchas
- Pass limits were set before the runs from the integrator tolerance. Do not raise them to get a pass.
- "tol 1e-06" rows are the render setting. "tol 1e-10" and "1e-12" rows show the method's accuracy.
- Rows without a criterion are measurements, not checks.
- Camera is at r = 50 M in all runs.
