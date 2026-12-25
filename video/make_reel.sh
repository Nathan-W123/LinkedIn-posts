#!/bin/sh
# Reel from results/: needs ../run_all.sh first. About 15 min on 2 cores. Rerun to resume.
set -e
cd "$(dirname "$0")"
python3 ../experiments/reel_paths.py
python3 reel.py
ffmpeg -v error -y -i reel_silent.mp4 -i audio/mix.mp3 -c:v copy -c:a aac -b:a 256k -t 60.4 -movflags +faststart apollo13_reel.mp4
ffmpeg -v error -y -i apollo13_reel.mp4 -vf "crop=1080:1350:0:285" -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy -t 60.4 -movflags +faststart apollo13_reel_4x5.mp4
