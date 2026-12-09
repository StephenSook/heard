#!/bin/bash
# make_assets.sh : every Heard icon file from the Blender render.
# Inputs: icon-final-1024.png (composed, RGB) and raw-smile-2048.png (transparent cassette only).
# Output: out/ios, out/android, out/web, out/store. No alpha in the iOS and Play icons.
set -eu
cd "$(dirname "$0")"
FULL=icon-final-1024.png
RAW=raw-smile-2048.png
O=out
mkdir -p $O/ios $O/web $O/store $O/android
FONT_B="$HOME/Library/Fonts/IBMPlexMono-Bold.otf"
FONT_R="$HOME/Library/Fonts/IBMPlexMono-Regular.otf"

# ---- iOS (single 1024 universal icon, RGB, no alpha)
magick $FULL -alpha off -depth 8 $O/ios/AppIcon-1024.png

# ---- Play Store hi-res icon (512, full square; Google applies the mask)
magick $FULL -resize 512x512 -alpha off -depth 8 $O/store/play-icon-512.png

# ---- Android adaptive icon layers (108dp canvas; safe zone is a 66dp circle)
# Background: the warm gradient plus glow, no cassette.
magick -size 1024x1024 radial-gradient:'#2b2319'-'#0b0a09' $O/bg1024.png
# Foreground: the cassette scaled so its corners sit inside the 66dp safe circle (width 53% of canvas).
magick $RAW -trim +repage -resize 543x $O/fg-trim.png
magick -size 1024x1024 xc:none $O/fg-trim.png -gravity center -composite $O/fg1024.png
# Glow for the background layer, centred like the foreground.
magick $O/fg1024.png -alpha extract -blur 0x70 -level 0,80% +level-colors '#000000','#f2b84b' $O/glow1024.png
magick $O/bg1024.png \( $O/glow1024.png -alpha off \) -compose screen -define compose:args=20 -composite -alpha off $O/bgglow1024.png
# Monochrome (themed icons, Android 13+): the bright parts of the cassette (label, reels, smile, dots) as a white glyph.
# Clean vector glyph (white on transparent), same proportions as the cassette: body with the window cut out,
# reels and the smile inside the window, two capstan holes. Kept inside the 66dp safe circle.
magick -size 1024x1024 xc:black -fill white \
  -draw "roundrectangle 240,340 784,684 40,40" \
  -fill black -draw "roundrectangle 320,430 704,560 26,26" \
  -fill white -draw "circle 400,495 400,447" -draw "circle 624,495 624,447" \
  -fill black -draw "circle 400,495 400,475" -draw "circle 624,495 624,475" \
  -fill none -stroke white -strokewidth 14 -draw "path 'M 455,515 Q 512,560 569,515'" \
  -stroke none -fill black -draw "circle 410,630 410,612" -draw "circle 614,630 614,612" \
  $O/mono-mask.png
magick -size 1024x1024 xc:white $O/mono-mask.png -alpha off -compose copy_opacity -composite $O/mono1024.png

for d in mdpi:1 hdpi:1.5 xhdpi:2 xxhdpi:3 xxxhdpi:4; do
  n=${d%%:*}; f=${d##*:}
  a=$(python3 -c "print(round(108*$f))")   # adaptive layer size
  l=$(python3 -c "print(round(48*$f))")    # legacy launcher size
  dir=$O/android/mipmap-$n; mkdir -p $dir
  magick $O/fg1024.png -resize ${a}x${a} $dir/ic_launcher_foreground.png
  magick $O/bgglow1024.png -resize ${a}x${a} $dir/ic_launcher_background.png
  magick $O/mono1024.png -resize ${a}x${a} $dir/ic_launcher_monochrome.png
  # legacy square-with-rounded-corners and round icons (pre-Android 8)
  magick $FULL -resize ${l}x${l} \( -size ${l}x${l} xc:black -fill white -draw "roundrectangle 0,0,$((l-1)),$((l-1)),$((l*18/100)),$((l*18/100))" \) -alpha off -compose copy_opacity -composite $dir/ic_launcher.png
  magick $FULL -resize ${l}x${l} \( -size ${l}x${l} xc:black -fill white -draw "circle $((l/2)),$((l/2)) $((l/2)),0" \) -alpha off -compose copy_opacity -composite $dir/ic_launcher_round.png
done
mkdir -p $O/android/mipmap-anydpi-v26
for name in ic_launcher ic_launcher_round; do
cat > $O/android/mipmap-anydpi-v26/$name.xml <<'XML'
<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome" />
</adaptive-icon>
XML
done

# ---- Web (Next.js App Router file conventions: app/favicon.ico, app/icon.png, app/apple-icon.png, app/opengraph-image.png)
magick $FULL -resize 512x512 \( -size 512x512 xc:black -fill white -draw "roundrectangle 0,0,511,511,104,104" \) -alpha off -compose copy_opacity -composite $O/web/icon.png
magick $FULL -resize 180x180 -alpha off $O/web/apple-icon.png
magick $O/web/icon.png -define icon:auto-resize=48,32,16 $O/web/favicon.ico

# Link preview card 1200x630: cassette left, wordmark and the site's own description right.
magick -size 1200x630 radial-gradient:'#2b2319'-'#0b0a09' $O/og-bg.png
magick $RAW -trim +repage -resize 470x -background none -gravity center -extent 1000x630 $O/og-cassette.png
magick $O/og-cassette.png -alpha extract -blur 0x45 -level 0,80% +level-colors '#000000','#f2b84b' $O/og-glow.png
magick $O/og-bg.png \( $O/og-glow.png -alpha off \) -gravity west -geometry -205+0 -compose screen -define compose:args=22 -composite \
  $O/og-cassette.png -gravity west -geometry -205+0 -compose over -composite \
  -font "$FONT_B" -fill '#ece9e1' -pointsize 100 -gravity northwest -annotate +620+175 'Heard' \
  -font "$FONT_R" -fill '#f2b84b' -pointsize 28 -annotate +624+305 'Ask a health question.' \
  -font "$FONT_R" -fill '#ece9e1' -pointsize 28 -annotate +624+348 'Hear a patient who answered it' \
  -annotate +624+388 'at an FDA meeting.' \
  -alpha off -depth 8 $O/web/opengraph-image.png
cp $O/web/opengraph-image.png $O/web/twitter-image.png
echo "assets done"
