#!/bin/bash
# Rebuilds everything from a fresh copy. Sound needs the private kit in audio/kit/ (not in this repo);
# without it the picture still renders from the committed audio/beats.json and audio/cue_times.json.
set -e; cd "$(dirname "$0")"
python3 src/build.py
[ -f audio/kit/reelkit.py ] && { bash audio/build.sh; (cd audio && python3 kit/jamkit.py story-jam.json out/ out-jam/ && cp out-jam/beats.json beats-jam.json); } || echo "no sound kit: rendering silent video from committed timing"
cd video; [ -d node_modules ] || npm install
export NODE_PATH=${NODE_PATH:-$(npm root -g)}
node render.js --notext --out out/clean --from 0 --to 899 & node render.js --notext --out out/clean --from 900 --to 1799 & wait
# words are laid over the clean picture, once per cut
node render.js --text ../audio/beats.json --out out/frames & node render.js --text ../audio/beats-jam.json --out out/frames-jam & wait
./assemble.sh
./assemble.sh out/frames-jam out/piano-jam.mp4 ../audio/out-jam/mix.mp3
