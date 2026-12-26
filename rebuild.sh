#!/bin/sh
# Rebuild the Reel from a clean copy.  sh rebuild.sh OUT [MIX.mp3] [MIX_JAM.mp3]
# Without a mix the video is silent (the music and voice files are not in this repo; see audio/context.md).
set -e
cd "$(dirname "$0")"
OUT=${1:-out}; MIX=$2; JAM=$3
python3 -m pip install -q -r requirements.txt
python3 -m src.check
python3 audio/make_story.py
python3 audio/make_engine_sounds.py "$OUT/own"
python3 video/render.py --scale 0.8 --spp 3 --out "$OUT/frames"
python3 video/assemble.py "$OUT/frames" "${MIX:-none}" "$OUT"
if [ -f audio/beats-jam.json ]; then python3 video/assemble.py "$OUT/frames" "${JAM:-none}" "$OUT" --words audio/beats-jam.json; fi
