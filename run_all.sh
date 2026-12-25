#!/bin/sh
# Rebuild everything. `./run_all.sh` = physics and results; `./run_all.sh video` also renders the MP4 (about 5 min).
set -e
cd "$(dirname "$0")"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release >/dev/null && cmake --build build -j2
[ -f data/de421_april1970.npz ] || base64 -d data/de421_april1970.npz.b64 > data/de421_april1970.npz   # same file, kept as text too
python3 data/make_ephemeris.py
python3 tests/run_tests.py
python3 experiments/baseline.py >/dev/null
build/apollo13_dispersion results/dispersion.cfg
build/apollo13_dispersion results/dispersion_tight.cfg
python3 experiments/analyze.py >/dev/null
python3 tests/test_mission.py
[ "$1" = video ] && python3 video/render.py || true
