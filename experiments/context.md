# experiments/
| File | What |
|---|---|
| baseline.py | Checks with nothing fitted; the nominal path and its one fitted trim; writes the Monte Carlo configs |
| analyze.py | Class counts, smallest harmful error, error growth (state-transition matrix), rounding spread, sensitivity |

| reel_paths.py | Extra real paths for the Reel (no free-return burn, no speed-up burn, as flown, corrections, corridor edges, fine fan) -> build/reel_paths.npz |

Order: baseline.py -> build/apollo13_dispersion results/dispersion.cfg (and dispersion_tight.cfg) -> analyze.py. `../run_all.sh` does it.
In: data/, src/. Out: results/. Used by video/ and post/numbers.md.
Gotchas: burn errors are Gaussian. dispersion = 1% size, 1 deg direction per axis (large, so the fan is visible). dispersion_tight = a tenth of that.
Burns are instant velocity changes at mid-burn. No corrections after the speed-up burn. No atmosphere.
