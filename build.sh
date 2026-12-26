#!/bin/bash
# Rebuilds everything from a fresh copy. Sound needs the private kit in audio/kit/ (not in this repo);
# without it the picture still renders from the committed audio/beats.json and audio/cue_times.json.
set -e; cd "$(dirname "$0")"
python3 src/build.py
[ -f audio/kit/reelkit.py ] && bash audio/build.sh || echo "no sound kit: rendering silent video from committed timing"
cd video; [ -d node_modules ] || npm install
export NODE_PATH=${NODE_PATH:-$(npm root -g)}
node render.js --notext --out out/clean --from 0 --to 899 & node render.js --notext --out out/clean --from 900 --to 1799 & wait
# words are laid over the clean picture, once per cut
node render.js --text ../audio/beats.json --out out/frames
./assemble.sh
# second cut (Jamaican voice): same clean picture, words from audio/beats-jam.json. The voice needs Nathan's private recording in audio/takes/
if [ -f ../audio/takes/denzel2.mp3 ]; then (cd .. && python3 audio/jam.py); fi
node render.js --text ../audio/beats-jam.json --out out/frames-jam
./assemble.sh out/frames-jam out/piano-jam.mp4 ../audio/out-jam/mix.mp3
