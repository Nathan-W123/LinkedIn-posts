# src/
The physics core: SPH, gravity, equation of state, planets and time stepping. One binary, `build/moonsim`.

| File | Job |
|---|---|
| units.hpp | code units (Mm, 1e24 kg, 1000 s) and constants |
| eos.hpp | Tillotson pressure and sound speed for iron and olivine; ideal gas for tests |
| kernel.hpp | Wendland C2 kernel, support 2h, about 92 neighbours |
| particles.hpp | arrays holding all particle data |
| tree.* | Morton sort, octree, Barnes-Hut gravity with quadrupoles |
| sph.* | density and smoothing length, pressure and viscous forces, heating |
| planet.* | 1D hydrostatic planet and particle placement |
| simulate.* | kick-drift-kick leapfrog, adaptive step, logging, snapshots |
| state.* | checkpoint and snapshot files |
| main.cpp | command line: planet, impact, block, run |
| moonio.py | reads snapshots; sorts particles into planet, orbit, escaping |

**In:** key=value arguments. **Out:** `log.csv`, `snap_<seconds>.bin`, `state.chk` in the run folder.
**Build:** `make` in the repo root. **Run:** `build/moonsim` prints the options; normal use is `experiments/run_impact.sh`.
**Used by:** experiments/, tests/, video/.

Gotchas
- Particles are re-sorted every step. Use `id` to follow one; snapshots are already ordered by id.
- `run` continues from `state.chk` if it exists. That file is written when a chunk ends, so use `wall=` and do not kill it.
- Cold stretched rock gets zero pressure, not tension.
- `-march=native`: rebuild on each machine.
