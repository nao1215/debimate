"""白黒 1 画素の縞と、赤緑 1 画素の市松模様を 1/2 に縮め、真ん中の画素の値を比べる。

縮めた画像は output/ に保存する（ImageMagick と Chrome の確かめにも使う）。
"""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from srgb import resize_linear, resize_srgb, to_linear

OUT = Path(__file__).parent / "output"
N = 512


def stripes():
    a = np.zeros((N, N, 3), np.uint8)
    a[:, 1::2] = 255
    return Image.fromarray(a)


def checker():
    a = np.zeros((N, N, 3), np.uint8)
    yy, xx = np.indices((N, N))
    red = (yy + xx) % 2 == 0
    a[red] = (255, 0, 0)
    a[~red] = (0, 255, 0)
    return Image.fromarray(a)


def shrink_all(img):
    arr = np.asarray(img)
    half = (N // 2, N // 2)
    return {
        ("pillow_bilinear", "Pillow BILINEAR"): resize_srgb(img, half, Image.Resampling.BILINEAR),
        ("pillow_lanczos", "Pillow LANCZOS"): resize_srgb(img, half, Image.Resampling.LANCZOS),
        ("opencv_area", "OpenCV INTER_AREA"):
            Image.fromarray(cv2.resize(arr, half, interpolation=cv2.INTER_AREA)),
        ("linear_bilinear", "光量で平均（Pillow BILINEAR）"):
            resize_linear(img, half, Image.Resampling.BILINEAR),
        ("linear_lanczos", "光量で平均（Pillow LANCZOS）"):
            resize_linear(img, half, Image.Resampling.LANCZOS),
    }


def main():
    OUT.mkdir(exist_ok=True)
    for name, img in (("stripes", stripes()), ("checker", checker())):
        img.save(OUT / f"{name}.png")
        print(f"[{name}] 元の画像の光量の平均:",
              np.round(to_linear(np.asarray(img)).mean(axis=(0, 1)), 3))
        for (key, label), small in shrink_all(img).items():
            px = np.asarray(small)[N // 4, N // 4]
            print(f"  {label:<28} 真ん中の画素 = {tuple(int(v) for v in px)}")
            small.save(OUT / f"{name}_{key}.png")


if __name__ == "__main__":
    main()
