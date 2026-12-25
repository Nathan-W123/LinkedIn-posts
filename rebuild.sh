#!/usr/bin/env bash
# Rebuild everything: solver, checks, impact run, analysis, frames, video. Restartable.
# usage: ./rebuild.sh [N_PARTICLES=200000] [HOURS=16.2]
set -euo pipefail
cd "$(dirname "$0")"
[ -f /usr/share/fonts/opentype/inter/Inter-Bold.otf ] || { echo "install the Inter font first (apt install fonts-inter)"; exit 1; }
N=${1:-200000}; HOURS=${2:-16.2}; NAME=run_$N
make -j2
make -C video
experiments/run_impact.sh "$NAME" "$N" "$HOURS"
tests/run_all.sh "runs/$NAME" || echo "continuing with the failed checks named above"
python3 experiments/analyze.py "runs/$NAME" "$N"
python3 video/render.py "runs/$NAME/impact"
python3 video/add_text.py "runs/frames_$NAME" "runs/$NAME.mp4"
echo "video: runs/$NAME.mp4"
if [ -f video/audio/mix.mp3 ]; then
  python3 video/reel.py "runs/$NAME/impact" --out "runs/frames_reel_$NAME"
  python3 video/reel_text.py "runs/frames_reel_$NAME" "runs/reel_$NAME"
fi
