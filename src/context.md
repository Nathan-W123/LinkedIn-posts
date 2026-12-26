# src: the engine's mechanism

**What it does.** Computes where every part of the film's inline-four is, what its gas is doing, how each
early version of the machine fails, and matching combustion sound. numpy only; importing runs no simulation.
Units are mm and degrees; axes and angle signs are at the top of `engine.py`.

**Key files**
- `engine.py`: all dimensions, crank, valves, cam lobes, belt, gas and torque
- `scenarios.py`: the failures as time histories (`resample()` gives one value per film frame)
- `thermal.py`: fire and aluminium temperatures
- `sound.py`: writes pulses to a WAV, outside the repo by default
- `check.py`: tests all of the above
- `sources.md`: facts, links, safe wording

**Run** (from the repo root)
- `python3 -m src.check` takes about a second, exits 1 on any failure
- `python3 -m src.sound one_to_four 6 800 /tmp/engine_sound.wav`

**Model limits.** The gas is one uniform zone at full load and 3000 rpm, with constants set to typical values,
not fitted to a real engine. The crank-push scenarios use chosen friction and charge values.

**Depends on it.** The Blender scenes import the dimensions and motion; the script uses `sources.md`.
Change a dimension only in `engine.py`, then rerun the check.
