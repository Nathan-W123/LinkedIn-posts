#!/usr/bin/env bash
# Rebuild the Reel. Usage: [KIT=dir] [SCALE=1] [SUB=8] ./rebuild.sh OUT_DIR
set -euo pipefail
cd "$(dirname "$0")"; OUT=${1:?give an output folder}; mkdir -p "$OUT"; SCALE=${SCALE:-1}; SUB=${SUB:-8}
python3 src/engine.py; python3 src/check.py
if [ -n "${KIT:-}" ]; then
  python3 audio/engine_sound.py; python3 "$KIT/reelkit.py" audio/story.json "$OUT/audio"; python3 audio/check_mix.py "$OUT/audio"; cp "$OUT/audio/beats.json" audio/beats.json
fi
N=$(python3 -c "import json;print(json.load(open('audio/beats.json'))['frames'])")
M=${SPLIT:-$((N*52/100))}
LP_NUM_THREADS=1 python3 video/render.py --frames 0:$M --scale $SCALE --sub $SUB --out "$OUT/a.mp4" & A=$!
LP_NUM_THREADS=1 python3 video/render.py --frames $M:$N --scale $SCALE --sub $SUB --out "$OUT/b.mp4"; wait $A
printf "file 'a.mp4'\nfile 'b.mp4'\n" > "$OUT/list.txt"
if [ -n "${KIT:-}" ]; then
  ffmpeg -y -v error -f concat -safe 0 -i "$OUT/list.txt" -i "$OUT/audio/mix.mp3" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -movflags +faststart "$OUT/reel.mp4"
else
  ffmpeg -y -v error -f concat -safe 0 -i "$OUT/list.txt" -c copy -movflags +faststart "$OUT/reel.mp4"
fi
echo "$OUT/reel.mp4"
