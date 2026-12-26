#!/bin/bash
# Rebuilds everything from a fresh copy. Sound needs the private kit in audio/kit/ (not in this repo);
# without it the picture still renders from the committed audio/beats.json and audio/cue_times.json.
set -e; cd "$(dirname "$0")"
python3 src/build.py
[ -f audio/kit/reelkit.py ] && bash audio/build.sh || echo "no sound kit: rendering silent video from committed timing"
cd video; [ -d node_modules ] || npm install
export NODE_PATH=${NODE_PATH:-$(npm root -g)}
node render.js --from 0 --to 899 & node render.js --from 900 --to 1799 & wait
./assemble.sh
