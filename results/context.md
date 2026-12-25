# results/

What it does: holds the measured outcome of a run and the plots.

Run: `python3 experiments/analyze.py runs/NAME N_PARTICLES` (N as given to run_impact.sh). Set `OUT=folder` to write elsewhere.

| File | Content | Made by |
|---|---|---|
| `summary.json` | final disk mass, errors, composition, largest clump | analyze.py |
| `orbit_history.csv` | the same measures for every snapshot | analyze.py |
| `orbit_mass.png`, `conservation.png` | orbiting mass and conservation against time | analyze.py |
| `planet_profile*.png`, `test_*.png` | checks against exact answers | tests/ |

- Inputs: `runs/NAME/impact` (or snapshots directly in `runs/NAME`), `target_profile.csv` or `runs/NAME_settled/t.csv`.
- Depends on it: nothing in the code reads these files.

Gotchas
- **The files now here come from the 20,000 particle sample.** Look at `run` in `summary.json`. The next run overwrites them.
- Rows before about 2 h mean little: the impactor still counts as "escaping" or "in orbit" until it has merged.
- `disk_mass_moons` uses classify() in `src/moonio.py`. `disk_mass_strict_canup_5500_moons` is a separate count with the paper's 5.5 g/cm³.
- `disk_mass_counting_error_moons` is only sqrt(N) of the disk particles. It leaves out resolution, equation of state and time dependence.
- Clumps: orbiting particles above 1000 kg/m³ linked within 1.5 rock spacings, then cut to the self-bound part.
