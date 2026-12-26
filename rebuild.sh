#!/usr/bin/env bash
# Rebuild the Reel. Usage: [KIT=dir] [TAKE=denzel.mp3] [SCALE=1] [SUB=8] ./rebuild.sh OUT_DIR
# The picture is rendered once, without words. Then words (and, with KIT, the sound) are laid on.
# TAKE adds the Jamaican cut from Nathan's recording.
set -euo pipefail
cd "$(dirname "$0")"; OUT=$(mkdir -p "${1:?give an output folder}" && cd "$1" && pwd); SCALE=${SCALE:-1}; SUB=${SUB:-8}
python3 src/engine.py; python3 src/check.py
M=()
if [ -n "${KIT:-}" ]; then
  python3 audio/engine_sound.py; python3 "$KIT/reelkit.py" audio/story.json "$OUT/audio"; python3 audio/check_mix.py "$OUT/audio"
  cmp -s <(python3 -c "import json;d=json.load(open('audio/beats.json'));print(d['frames'],[b['start'] for b in d['beats']])") <(python3 -c "import json;d=json.load(open('$OUT/audio/beats.json'));print(d['frames'],[b['start'] for b in d['beats']])") || { echo "timing differs from audio/beats.json: copy the new one there first"; exit 1; }
  M=(--audio "$OUT/audio/mix.mp3")
  if [ -n "${TAKE:-}" ]; then python3 "$KIT/jamkit.py" audio/story-jam.json "$TAKE" "$OUT/audio" "$OUT/audio-jam"; fi      # TAKE = the Denzel recording
fi
python3 video/farm.py "$OUT" --scale $SCALE --sub $SUB        # restartable chunks -> $OUT/video.mp4; run again to resume
python3 video/words.py "$OUT/video.mp4" audio/beats.json "$OUT/reel.mp4" "${M[@]}"
[ ! -f "$OUT/audio-jam/beats.json" ] || python3 video/words.py "$OUT/video.mp4" "$OUT/audio-jam/beats.json" "$OUT/reel-jam.mp4" --audio "$OUT/audio-jam/mix.mp3"
echo "$OUT/reel.mp4"
