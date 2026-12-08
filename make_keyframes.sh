#!/bin/sh
# Make keyframes.jpg from video.mp4 with exactly the commands from the
# Astral Age Sprint brief. Run from the repository root.
# (build_video.py runs these same commands as its last step.)
# The final rm removes the intermediate still-*.png files: the brief says
# they must not enter the repository.
set -e
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
rm -f still-0.png still-1.png still-2.png still-3.png still-4.png still-5.png still-6.png still-7.png
