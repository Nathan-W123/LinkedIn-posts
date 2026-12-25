#!/usr/bin/env bash
# Everything the Reel needs, restartable. About 5 h on 2 cores, nearly all 3D frames. Then: python3 video/reel.py
set -euo pipefail
cd "$(dirname "$0")/.."
python3 experiments/story_runs.py
python3 video/make_reel_shots.py
python3 video/render.py --config reel_shots.json --shot all --out video/reel_frames
[ -f build/flow/final.bin ] || bash experiments/run_flow.sh sim
[ -f build/flow/still.bin ] || { bash experiments/run_flow.sh build; OMP_NUM_THREADS=2 build/flow2d mode=static N=40 wall=5 Re=5000 t0=26 t1=52 runin=26 out=build/flow/still; }
python3 video/flow_render.py --reel --start 86.2 --last 196 --out video/reel_flow
python3 video/flow_render.py --reel --bin build/flow/still.bin --start 27 --last 179 --out video/reel_still
echo REELFRAMES
