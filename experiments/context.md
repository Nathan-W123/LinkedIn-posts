# experiments/
Run scripts for the impact and the measurement of what stays in orbit.

- `run_impact.sh NAME N HOURS [WALL_SECONDS] [ANGLE]`: settles both planets for 4 h, joins them one hour before contact, runs the impact. Exit 3 = paused, call it again to continue.
- `analyze.py RUN_DIR N`: reads the snapshots and writes `results/summary.json`, `orbit_history.csv` and plots.
- `story_checks.py RUN_DIR N`: checks the Reel's lines (Theia's iron, share of the ring, ringing core).
- `clumps.py RUN_DIR N HOUR ...`: lists the largest clumps outside the planet and their orbits.

**In:** `build/moonsim`. **Out:** `runs/NAME/` (large, not in the repo).
**The posted run:** `run_impact.sh main200k 200000 16.2`, 2 cores, called repeatedly with a 580 s limit.
**Used by:** `rebuild.sh`; `video/` reads `runs/NAME/impact`.

Gotchas
- Time zero is one hour before contact.
- `SNAP` and `SNAP2` (environment) set the snapshot spacing in seconds: 30 up to hour 3, then 120. 200,000 particles take about 10 MB per snapshot, 6 GB for the posted run.
- Softening scales with particle spacing: 100 km at 20,000 particles, 46 km at 200,000.
