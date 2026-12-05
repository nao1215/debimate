"""たくさんの写真を 2 通りで 1/8 に縮め、差の大きさと光量の減り方を写真ごとに数える。

使い方: uv run python survey.py 写真1.jpg 写真2.jpg ... > output/survey.txt
写真ごとの結果は output/survey.csv に書く。6000 万画素を超える写真は飛ばす。
"""

import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from srgb import resize_linear, resize_srgb, to_linear

Image.MAX_IMAGE_PIXELS = None
OUT = Path(__file__).parent / "output"
LUT = to_linear(np.arange(256))


def main(paths):
    OUT.mkdir(exist_ok=True)
    rows = []
    for p in paths:
        img = Image.open(p).convert("RGB")
        if img.width * img.height > 60_000_000:
            continue
        size = (img.width // 8, img.height // 8)
        a = np.asarray(resize_srgb(img, size))
        b = np.asarray(resize_linear(img, size))
        d = np.abs(a.astype(np.int16) - b).max(axis=2)
        rows.append({
            "name": Path(p).name,
            "over10": float(np.mean(d >= 10)),
            "max": int(d.max()),
            "light_ratio": float(LUT[a].mean() / LUT[b].mean()),
        })
    with open(OUT / "survey.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    over = np.array([r["over10"] for r in rows])
    ratio = np.array([r["light_ratio"] for r in rows])
    print(f"写真 {len(rows)} 枚")
    print(f"10 以上違う画素の割合: 中央値 {np.median(over):.1%}、最小 {over.min():.1%}、最大 {over.max():.1%}")
    print(f"sRGB の値のまま縮めた時の光量（光量で縮めた時に対する比）: "
          f"中央値 {np.median(ratio):.1%}、最小 {ratio.min():.1%}、最大 {ratio.max():.1%}")


if __name__ == "__main__":
    main(sys.argv[1:])
