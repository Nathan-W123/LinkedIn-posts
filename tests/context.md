# tests/ - targeted checks of src/
test_core.py: energy without wind, energy balance with wind, published 12.8 m/s critical speed, decay below and growth above critical, vortex response, bad input.
Run only what a change touches: `python3 -m pytest tests/test_core.py -k energy`. Needs `make` first; the whole file takes about 4 s.
