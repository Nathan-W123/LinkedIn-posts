# results/
Small outputs only. Large track files stay in build/.

| File | From |
|---|---|
| baseline.json | baseline.py: simulated vs documented, the fitted trim |
| nominal_path.npz | baseline.py: planned path every 60 s (t in s, km, km/s) |
| dispersion.cfg/.csv, dispersion_tight.* | 256 runs, one row each; run 0 is the planned burn |
| analysis.json | analyze.py: numbers used in the caption |

Rebuild: `../run_all.sh`. Used by video/ and post/. Do not edit by hand.
