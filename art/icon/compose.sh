#!/bin/bash
# compose.sh <raw-transparent.png> <out-1024.png>
# Warm radial background + soft amber glow + the transparent cassette render, flattened to RGB (no alpha).
set -eu
RAW="$1"; OUT="$2"; T=$(mktemp -d)
magick -size 1024x1024 radial-gradient:'#2b2319'-'#0b0a09' "$T/bg.png"
magick "$RAW" -resize 1024x1024 "$T/fg.png"
magick "$T/fg.png" -alpha extract -blur 0x90 -level 0,85% +level-colors '#000000','#f2b84b' "$T/glow.png"
magick "$T/bg.png" \( "$T/glow.png" -alpha off \) -compose screen -define compose:args=18 -composite "$T/bg2.png"
magick "$T/bg2.png" "$T/fg.png" -compose over -composite -alpha off -colorspace sRGB -depth 8 "$OUT"
rm -rf "$T"
