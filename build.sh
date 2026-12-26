#!/bin/bash
# bash build.sh KIT_DIR OUT_DIR    needs: pip install bpy numpy scipy shapely pillow soundfile kokoro-onnx faster-whisper; ffmpeg; Inter font
set -e
R=$(cd "$(dirname "$0")" && pwd); K=$(cd "$1" && pwd); mkdir -p "$2"; O=$(cd "$2" && pwd)
python3 "$R/video/check.py"
python3 "$R/audio/make_ticks.py"
(cd "$K" && python3 reelkit.py "$R/audio/story.json" "$O/sound")
python3 "$R/audio/check_audio.py" "$O/sound"
N=$(python3 -c "import json;print(json.load(open('$R/audio/beats.json'))['frames']-1)")
python3 "$R/video/render.py" --frames 0-$N --out "$O/frames"
python3 "$R/video/compose.py" video "$O/frames" "$O/sound/mix.mp3" "$O/reel.mp4"
ffmpeg -y -v error -i "$O/reel.mp4" -vf crop=1080:1350:0:285 -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy -movflags +faststart "$O/reel-4x5.mp4"
# second cut, same frames, Patois voice and text (needs jamkit.py in KIT_DIR)
if [ -f "$K/jamkit.py" ]; then
  (cd "$K" && python3 jamkit.py "$R/audio/story-jam.json" "$O/sound" "$O/sound-jam")
  BEATS="$R/audio/beats-jam.json" python3 "$R/video/compose.py" video "$O/frames" "$O/sound-jam/mix.mp3" "$O/reel-jam.mp4"
  ffmpeg -y -v error -i "$O/reel-jam.mp4" -vf crop=1080:1350:0:285 -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy -movflags +faststart "$O/reel-jam-4x5.mp4"
fi
