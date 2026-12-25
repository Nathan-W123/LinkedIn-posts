# tests/

What it does: compares the simulation code with exact answers or independent calculations.

Run: `tests/run_all.sh [RUN_DIR]` (about 1 minute, one core). It exits 1 if anything fails.

| File | Checks against |
|---|---|
| `test_eos.py` | published Tillotson table, formulas retyped from the paper, finite differences |
| `test_gravity.py [CHK]` | direct sum over all pairs, double precision |
| `test_sedov.py` | exact blast wave, integrated here |
| `test_rock_shock.py [n]` | exact shock jump for olivine |
| `test_planet.py [RUN_DIR]` | 1D hydrostatic profile |
| `lib.cpp`, `common.py` | C interface to `src/`; build, run, pass/fail and plot helpers |

- Inputs: `build/moonsim`, `src/`, `runs/sample20k_settled/` (or a run folder with `settle_target`, `settle_impactor`, `*_profile.csv`).
- Outputs: `runs/tests/` (scratch, safe to delete), plots in `results/`.
- Depends on it: `experiments/analyze.py` uses the plot style in `common.py`.

Known failures. The limits were set before the results were seen and have not been loosened.
- `rock_shock` pressure is 4.2% low at n=32 (limit 3%). At n=64 it is 0.5% low and all checks pass (about 3.5 minutes).
- `planet` on the 20k sample: the target's surface is 2.3% low and three impactor radii are 2.7 to 5.6% off (limit 2%).
  The impactor has 2,683 particles. With ten times more (`runs/tests/fine`) every impactor check passes.

Gotchas
- `test_planet.py` first compared the radius holding 99% of the particles and failed by 5%. The outermost particles form one shell that
  stands for a thick layer, so the check now places that shell in the 1D profile. The raw number is still printed.
- `test_sedov.py` compares the shock edge with the exact solution passed through the same kernel. Against the bare shock it is 3.9% out.
- The slab test stops before waves from the free sides reach the middle. Running longer lowers the pressure and is not a bug.
- `moonsim run` resumes if `state.chk` exists. `fresh_run()` deletes it first.
