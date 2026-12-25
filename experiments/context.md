# experiments/ - the runs behind results/
- config.json: solver settings and the list of runs (comparison lines, sensitivity, starts, studies). No car numbers here.
- lapopt.py: small Python wrapper around build/lapopt; also used by tests/.
- run_all.py: does everything, one run at a time, and writes results/ (`make lap`, about 12 min on one core).
  `python3 experiments/run_all.py --main-only` writes just the main lap and results/READY (about 30 s).

In: data/car.json, data/processed/track.csv, build/lapopt. Out: results/ (see its context.md).

Gotchas
- data/car.json is frozen. Sensitivity runs override values on the command line; never edit the file or fit to the pole.
- "road_width +-0.5m" changes the FULL width, so each side moves 0.25 m.
- Every sensitivity run is re-optimised from the center line. Repeat runs differ by some hundredths of a second
  (see multi_start), so do not read smaller changes.
- The main run must stay below about 1500 saved iterations to keep iterations.bin under 20 MB.
