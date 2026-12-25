#!/usr/bin/env bash
# Rebuild everything: solver, checks, impact run, analysis, frames, video. Restartable.
# usage: ./rebuild.sh [N_PARTICLES=200000] [HOURS=25]
set -euo pipefail
cd "$(dirname "$0")"
N=${1:-200000}; HOURS=${2:-25}; NAME=run_$N
make -j2
make -C video
experiments/run_impact.sh "$NAME" "$N" "$HOURS"
tests/run_all.sh "runs/$NAME" || echo "some checks failed; see above (planet radii need about 200,000 particles)"
python3 experiments/analyze.py "runs/$NAME" "$N"
python3 video/render.py "runs/$NAME/impact"
python3 video/add_text.py "runs/frames_$NAME" "runs/$NAME.mp4"
echo "video: runs/$NAME.mp4"
