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
    pip install -r requirements.txt        # also needs g++, make, ffmpeg and the Inter font (fonts-inter)
    ./rebuild.sh                           # everything: build, tests, 200,000-particle run, video (about 5 hours on 2 cores)
    ./rebuild.sh 20000 16                  # quick version: 20,000 particles, 16 simulated hours (about 15 minutes)

## Result
| 15 hours after contact | This run | Published |
|---|---|---|
| Mass in orbit | 1.7 Moons, still falling slowly | 1.0 to 2.1 (Canup 2004, successful impacts) |
| Share from the impactor | 60% | 73 to 89% (same) |
| Iron share | 4% | 0 to 10% (same) |
| Same small run without and with one equation-of-state detail (`data/sources.md`) | 1.6 and 2.3 Moons in orbit | |
| Total energy change | 0.03% | |

## The 60 s Reel
`video/reel.py` and `video/reel_text.py` make a vertical version with narration. It needs `video/audio/mix.mp3`, which is not in this repo; `rebuild.sh` skips the Reel without it.

## What it does not show
It makes a **debris disk, not a finished Moon**. Kegerreis et al. (2022) found that at least 10 million particles are needed to follow a moon forming directly; this run has 200,000. At low resolution they also saw one large clump that falls back, so the fall-back here may depend on resolution. The number of particles in orbit is small, so clumps and iron content are rough. The Tillotson equation of state has no real melting or vapor phase, standard SPH smooths the core-mantle boundary, and neither planet spins before the impact.
