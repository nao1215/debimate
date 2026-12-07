"""写真を sRGB の値のままと、光量に直してからの 2 通りで縮め、線形 RGB の平均と相対輝度を比べる。

使い方: uv run python photo.py photos/ojo.jpg 8
写真の出典は README.md の通り。縮めた画像は output/ に保存する。
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

from srgb import resize_linear, resize_srgb, to_linear

Image.MAX_IMAGE_PIXELS = None
OUT = Path(__file__).parent / "output"
LUT = to_linear(np.arange(256))


def luminance(img):
    """画素ごとの相対輝度（0〜1）。線形 RGB に 0.2126・0.7152・0.0722 の重みを付けて足す。"""
    lin = LUT[np.asarray(img.convert("RGB"))]
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def mean_light(img):
    """画像全体の線形 RGB の平均（0〜1）。大きな画像でも収まるよう行ごとに足す。"""
    arr = np.asarray(img.convert("RGB"))
    total = 0.0
    for row in np.array_split(arr, 64):
        total += LUT[row].sum()
    return total / arr.size


def main(src, factor):
    OUT.mkdir(exist_ok=True)
    img = Image.open(src).convert("RGB")
    size = (img.width // factor, img.height // factor)
    stem = Path(src).stem
    a = resize_srgb(img, size)
    b = resize_linear(img, size)
    a.save(OUT / f"{stem}_srgb.png")
    b.save(OUT / f"{stem}_linear.png")

    base = mean_light(img)
    print(f"{stem}: {img.width}x{img.height} -> {size[0]}x{size[1]}（Pillow LANCZOS）")
    print(f"  元の画像の線形 RGB の平均     {base:.4f}")
    for label, small in (("sRGB の値のまま縮めた", a), ("光量に直して縮めた", b)):
        m = mean_light(small)
        print(f"  {label:<16} {m:.4f}（元の {m / base:.1%}）")
    signed = np.asarray(b, np.int16) - np.asarray(a, np.int16)
    diff = np.abs(signed).max(axis=2)  # 画素ごとに、R・G・B で一番大きい差
    big = diff >= 10
    print(f"  2 枚の差（画素ごとに R・G・B で一番大きい差）: 平均 {diff.mean():.2f}、最大 {diff.max()}、"
          f"10 以上の画素 {big.mean():.1%}")
    brighter = luminance(b) > luminance(a)
    print(f"  10 以上の画素のうち、光量で縮めた方が相対輝度の高い画素 {np.mean(brighter[big]):.1%}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
