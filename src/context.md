# src: watch mechanism

**Does:** real geometry (mm) and motion (s, rad) of an 18,000 beats/h Swiss lever watch, for the renderer and the tick sound.

| File | Role |
|---|---|
| `geometry.py` | `parts()`, `mainspring()`, `hairspring()`, `free_spring()`, `jewels()`, `PIVOTS`; the API is in its docstring |
| `dynamics.py` | balance + fork + escape wheel with contact between the actual polygons; failure cases; all assumptions are constants at the top |
| `motion.py` | `state(t, mode)`, `events(t0, t1)`, `DUR`; reads `data/*.npz` |
| `check.py` | all checks, plus `preview/escapement.png` and `preview/layout.png` |
| `sources.md` | facts with URLs, common wrong explanations |

**Run:** `python motion.py` rebuilds the tables (about 1 min; needed after any change to the escapement, balance or `dynamics.py`), `python check.py` (about 10 s). Needs numpy, scipy, shapely; numba only for `dynamics.py`; matplotlib only for `check.py`.

**Depends on it:** the Blender scenes and the sound (tick times from `events`).

**Good to know**
- `balance` angle = `ESC_ROT` + beta. The hairspring takes `balance_beta` and is already in world orientation: do not rotate it.
- Escapement and balance loop exactly every 0.4 s; the train wheels do not (fourth wheel moves half a tooth).
- The drawn mainspring (0.20 mm) and hairspring (0.05 mm) are thicker than real, to be visible; the mechanics uses 0.10 mm for the mainspring.
- Seen from the dial side: hands turn clockwise, escape wheel anticlockwise. The impulse pin and fork sit in front of the balance so nothing hides them.
