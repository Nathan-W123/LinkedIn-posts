#!/bin/bash
# out/frames/*.jpg + audio/out/mix.mp3 -> out/piano.mp4
cd "$(dirname "$0")"; n=$(ls out/frames/f*.jpg | wc -l); [ "$n" -eq 1800 ] || { echo "only $n of 1800 frames"; exit 1; }
ffmpeg -y -v error -framerate 30 -i out/frames/f%05d.jpg -i ../audio/out/mix.mp3 -vf "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p" -c:v libx264 -crf 17 -preset slow -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 256k -t 60 -movflags +faststart out/piano.mp4 && ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration -of compact out/piano.mp4
