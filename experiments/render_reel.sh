#!/usr/bin/env bash
# Everything the Reel needs, restartable. About 5 h on 2 cores, nearly all 3D frames. Then: python3 video/reel.py
set -euo pipefail
cd "$(dirname "$0")/.."
python3 experiments/story_runs.py
python3 video/make_reel_shots.py
make build/flow2d; export OMP_NUM_THREADS=2
[ -f build/flow/reel.bin ] || build/flow2d mode=twist N=40 wall=5 Re=5000 t0=87 t1=113 runin=15 out=build/flow/reel
[ -f build/flow/still.bin ] || build/flow2d mode=static N=40 wall=5 Re=5000 t0=26 t1=52 runin=26 out=build/flow/still
[ -f video/reel_flow/00000.png ] || python3 video/flow_render.py --reel --bin build/flow/reel.bin --start 87.6 --last 189 --out video/reel_flow
[ -f video/reel_still/00179.png ] || python3 video/flow_render.py --reel --bin build/flow/still.bin --start 27 --last 179 --out video/reel_still
python3 video/render.py --config reel_shots.json --shot all --out video/reel_frames
echo REELFRAMES
