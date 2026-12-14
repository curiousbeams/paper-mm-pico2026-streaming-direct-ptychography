#!/bin/bash
# Encode every FRAMES_DIR/<name>/%04d.png into OUT_DIR/<name>.mp4 (H.264, 8 fps, CRF 18).
#   encode_videos.sh FRAMES_DIR OUT_DIR
frames=$1; out=$2; mkdir -p "$out"
for d in "$frames"/*/; do
  name=$(basename "$d")
  ffmpeg -loglevel error -y -framerate 8 -i "$d/%04d.png" -c:v libx264 -preset slow -crf 18 \
    -pix_fmt yuv420p -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" "$out/$name.mp4" && echo "$out/$name.mp4"
done
