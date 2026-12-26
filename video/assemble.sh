#!/bin/bash
# without mix.mp3 the video is silent
# assemble.sh [frames folder] [output] : 1800 jpgs + audio/out/mix.mp3 -> mp4 (default out/frames -> out/piano.mp4)
cd "$(dirname "$0")"; F=${1:-out/frames}; O=${2:-out/piano.mp4}; n=$(ls $F/f*.jpg | wc -l); [ "$n" -eq 1800 ] || { echo "only $n of 1800 frames"; exit 1; }
A=(); M=${3:-../audio/out/mix.mp3}; [ -f $M ] && A=(-i $M -c:a aac -b:a 256k) || echo "no $M: silent video"
ffmpeg -y -v error -framerate 30 -i $F/f%05d.jpg "${A[@]:0:2}" -vf "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p" -c:v libx264 -crf 17 -preset slow -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv "${A[@]:2}" -t 60 -movflags +faststart $O && ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration,color_space -of compact $O
