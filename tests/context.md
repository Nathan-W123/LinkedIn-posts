# tests: checks of the C++ core

| File | Job |
|---|---|
| run_tests.py | all checks; prints measured numbers, exits nonzero on failure |
| reference.py | separate Python version of the same physics (scipy), plus Kepler and WGS84 height |
| synthetic.py | made-up circular-orbit Moon/Sun table in the real file's format |

Run (after building): `python3 tests/run_tests.py` for all (a few seconds), or name some:
twobody, tolerance, order, scipy, radau, reverse, events, samples, dispersion.

Inputs: build/libapollo13.so, build/apollo13_dispersion. Outputs: text only; files go to a temp folder.
Depends on: src/, numpy, scipy. Nothing depends on this folder.

Gotchas
- The sky here is synthetic. These tests prove the maths, not the match to the real mission.
- The test path (T0, Y0) was found by search so that it passes 254 km above the Moon and
  returns at an entry angle near -6.2 deg. It is not Apollo 13 data.
- Order test: only the finest steps count, since coarse steps near the Moon are not yet in the
  small-step regime. The full table is printed.
