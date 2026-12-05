#!/bin/sh
# stripes.py が書いた白黒の縞を、ImageMagick と Chrome で 1/2 に縮め、真ん中の画素の値を出す。
# 使い方: sh tools.sh > output/tools.txt
set -eu
cd "$(dirname "$0")/output"

echo "ImageMagick: $(magick -version | head -n 1)"
printf '  既定の -resize 50%%:                         '
magick stripes.png -resize 50% -format '%[pixel:p{128,128}]\n' info:
printf '  -colorspace RGB で光量に直してから縮める: '
magick stripes.png -colorspace RGB -resize 50% -colorspace sRGB -format '%[pixel:p{128,128}]\n' info:

# 512×512 の縞を、HTML の img で 256×256 に表示して撮る（1 CSS ピクセル = 1 画素）。
# Hugo が content/ の中の HTML を読まないよう、HTML は一時ディレクトリに書く。
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp stripes.png checker.png "$tmp/"
cat > "$tmp/browser.html" <<'EOF'
<!DOCTYPE html>
<html><body style="margin:0;background:#fff">
<img src="stripes.png" width="256" height="256" style="display:block">
<img src="checker.png" width="256" height="256" style="display:block">
</body></html>
EOF
google-chrome --headless=new --disable-gpu --force-device-scale-factor=1 \
  --window-size=300,560 --screenshot="$PWD/browser.png" "file://$tmp/browser.html" 2>/dev/null
echo "Chrome: $(google-chrome --version)（headless、GPU なし）"
python3 -c "
from PIL import Image
im = Image.open('browser.png').convert('RGB')
print('  白黒の縞の真ん中の画素:', im.getpixel((128, 128)))
print('  赤緑の市松模様の真ん中の画素:', im.getpixel((128, 384)))
"
