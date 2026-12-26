#!/bin/bash
# Whole soundtrack from a fresh copy that has audio/kit (kit + music.mp3): bash audio/build.sh
# kit without cues (line times) -> make_cues.py (wavs, cues, cue_times) -> kit with cues (final mix)
set -euo pipefail
A="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export PYTHONDONTWRITEBYTECODE=1
if ls -d ~/.cache/huggingface/hub/*faster-whisper-small.en >/dev/null 2>&1; then export HF_HUB_OFFLINE=1; fi   # model already here: no download
python3 -c "import json,sys; s=json.load(open(sys.argv[1])); s['cues']=[]; s['lock']=sys.argv[1].replace('story.json','lock.json'); json.dump(s,open(sys.argv[2],'w'))" "$A/story.json" "$T/story.json"
python3 "$A/kit/reelkit.py" "$T/story.json" "$A/out"
python3 "$A/pin.py"
python3 "$A/make_cues.py"
python3 "$A/kit/reelkit.py" "$A/story.json" "$A/out"
python3 "$A/pin.py"
cp "$A/out/beats.json" "$A/beats.json"
echo "done: $A/out/mix.mp3, $A/beats.json, $A/cue_times.json"
