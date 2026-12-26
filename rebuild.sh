#!/usr/bin/env bash
# Rebuild the Reel. Usage: [KIT=dir] [SCALE=1] [SUB=8] ./rebuild.sh OUT_DIR
set -euo pipefail
cd "$(dirname "$0")"; OUT=${1:?give an output folder}; mkdir -p "$OUT"; SCALE=${SCALE:-1}; SUB=${SUB:-8}
python3 src/engine.py; python3 src/check.py
if [ -n "${KIT:-}" ]; then
  python3 audio/engine_sound.py; python3 "$KIT/reelkit.py" audio/story.json "$OUT/audio"; python3 audio/check_mix.py "$OUT/audio"; cp "$OUT/audio/beats.json" audio/beats.json
fi
python3 video/farm.py "$OUT" --scale $SCALE --sub $SUB                    # restartable chunks -> $OUT/video.mp4; run again to resume
if [ -n "${KIT:-}" ]; then
  ffmpeg -y -v error -i "$OUT/video.mp4" -i "$OUT/audio/mix.mp3" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -movflags +faststart "$OUT/reel.mp4"
else
  cp "$OUT/video.mp4" "$OUT/reel.mp4"
fi
echo "$OUT/reel.mp4"
