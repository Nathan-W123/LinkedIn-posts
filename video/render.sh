#!/bin/sh
# Render frames FIRST..LAST in chunks of 45 (resumable: finished chunks are kept). usage: render.sh WIDTH OUTDIR [FIRST LAST FRAMEFILE]
# FRAMEFILE defaults to the short 4:5 cut; reel_frames.bin renders 9:16.
set -e; cd "$(dirname "$0")/.."; W=${1:-1080}; F=${5:-video/build/frames.bin}; H=$((W * 5 / 4 / 2 * 2)); case $F in *reel*) H=$((W * 16 / 9 / 2 * 2));; esac; O=${2:-video/build/chunks}; A=${3:-0}; Z=${4:-705}; mkdir -p "$O"
i=$A; while [ "$i" -lt "$Z" ]; do
  j=$((i + 45)); [ "$j" -gt "$Z" ] && j=$Z; f=$(printf "%s/c%04d.mkv" "$O" "$i")
  if [ ! -f "$f" ]; then
    video/build/render video/build/scene.bin results/iterations.bin "$F" "$W" "$H" "$i" "$j" 4 2>/dev/null |
      ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s "${W}x$H" -r 30 -i - -c:v libx264 -preset veryfast -crf 8 -pix_fmt yuv444p "$f.tmp.mkv"
    n=$(ffprobe -v error -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$f.tmp.mkv"); [ "$n" -eq $((j - i)) ] || { echo "short chunk $f: $n frames"; exit 1; }
    mv "$f.tmp.mkv" "$f"; echo "$f"
  fi; i=$j
done
