# moon-forming-impact

A Mars-sized planet hits the young Earth and throws hot rock into orbit. Smoothed particle hydrodynamics (SPH) and self-gravity from scratch in C++17; rendering and analysis in Python.

![mass in orbit](results/orbit_mass.png)

## What it does
- Each planet is a hydrostatic iron core and rock mantle, settled alone before the collision.
- Rock and iron follow the published Tillotson equation of state.
- Gravity uses a Barnes-Hut tree with quadrupoles; shocks use Monaghan artificial viscosity with a Balsara switch.
- The setup is the canonical impact of Canup (2004): 0.8875 and 0.1375 Earth masses, 46 degrees, escape speed.

Results are in `results/summary.json`, sources in `data/sources.md`, check results in `tests/context.md`.

## Build and run
    pip install -r requirements.txt        # also needs g++, make and ffmpeg
    ./rebuild.sh                           # everything: build, tests, 200,000-particle run, video (many hours on 2 cores)
    ./rebuild.sh 20000 13                  # quick version: 20,000 particles, 13 simulated hours (about 15 minutes)

## What it does not show
It makes a **debris disk, not a finished Moon**. Kegerreis et al. (2022) found that at least 10 million particles are needed to follow a moon forming directly; this run has 200,000. The number of particles in orbit is small, so clumps and iron content are rough. The Tillotson equation of state has no real melting or vapor phase, standard SPH smooths the core-mantle boundary, and neither planet spins before the impact.
