# data/

What it does: records where every number in the simulation comes from. There are no data files.

- Key file: `sources.md`. Constants, equation of state values, impact setup, analysis choices, and known mismatches.
- Inputs: values typed into `src/units.hpp`, `src/eos.hpp`, `src/planet.cpp`, `src/moonio.py`, `experiments/run_impact.sh`.
- Outputs: none. Nothing reads this folder at run time.
- Depends on it: `tests/test_eos.py` holds its own copy of the Tillotson table.

Gotchas
- If you change a constant in the code, change `sources.md` and the test's copy too.
- Rows marked "no" or "our choice" have no published source.
