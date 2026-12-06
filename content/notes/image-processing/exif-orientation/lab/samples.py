"""フクロウの写真から、Orientation のタグを付けた画像を作る。

使い方: uv run python samples.py photos/owl.jpg
photos/owl.jpg は README.md の写真。縦に構えたカメラが書くのと同じ形で、
画素は横長のまま保存し、Orientation のタグで向きを伝えるファイルを output/ に作る。
"""

import sys
from pathlib import Path

from PIL import Image

from orient import TO_STORED, apply

OUT = Path(__file__).parent / "output"


def exif_with(orientation):
    exif = Image.Exif()
    exif[0x0112] = orientation  # Orientation
    return exif


def main(src):
    OUT.mkdir(exist_ok=True)
    photo = Image.open(src).convert("RGB")
    # 杭の上のフクロウを、縦 4・横 3 の縦長に切り抜く。
    h = photo.height
    w = h * 3 // 4
    left = int(photo.width * 0.59) - w // 2
    upright = photo.crop((left, 0, left + w, h)).resize((900, 1200), Image.Resampling.LANCZOS)
    upright.save(OUT / "upright.png")

    for v in range(1, 9):
        stored = apply(upright, TO_STORED[v])
        stored.save(OUT / f"owl_o{v}.jpg", quality=90, exif=exif_with(v))

    stored6 = apply(upright, TO_STORED[6])
    for ext in ("png", "webp", "tiff", "avif"):
        stored6.save(OUT / f"owl_o6.{ext}", exif=exif_with(6))
    print(f"正しい向き {upright.width}x{upright.height}、保存した画素 {stored6.width}x{stored6.height}")


if __name__ == "__main__":
    main(sys.argv[1])
