"""写真ごとに、プロファイルを外した時と sRGB に変換した時の色差を測る。

各写真の本来の色（埋め込まれたプロファイルで Lab に直した色）と、
(1) プロファイルを外して画素の数値を sRGB とみなした時の色
(2) sRGB に変換した時の色
(3) sRGB に変換してからプロファイルを外した時の色
を比べ、ΔE00 の平均と 95 パーセンタイル、最大を出す。
sRGB に変換して色が ΔE00 で 1 より大きくずれる画素は、本来の色が sRGB の範囲の外にある画素で、
その割合も出す。

    uv run python strip.py > output/strip.txt
"""

from pathlib import Path

import numpy as np

from common import as_srgb_numbers, de00, load, profile_bytes, profile_name, shown_lab, to_srgb, true_lab

PHOTOS = ["canna", "autumn", "canyon", "bali", "fishing", "teal", "quebec"]


def main():
    print("写真  プロファイル  バイト数  変換で ΔE00 が 1 を超える画素  外した時の ΔE00（平均 / 95% / 最大）"
          "  変換した時の ΔE00（平均 / 最大）  変換して外した時の ΔE00（平均）")
    for name in PHOTOS:
        path = Path("photos") / f"{name}.jpg"
        img = load(path)
        ref = true_lab(img)
        stripped = de00(ref, shown_lab(as_srgb_numbers(img)))
        converted = de00(ref, shown_lab(to_srgb(img)))
        conv_stripped = de00(ref, shown_lab(as_srgb_numbers(to_srgb(img))))
        print(f"{name}  {profile_name(path)}  {profile_bytes(path)}  {(converted > 1).mean() * 100:.1f}%  "
              f"{stripped.mean():.2f} / {np.percentile(stripped, 95):.2f} / {stripped.max():.1f}  "
              f"{converted.mean():.2f} / {converted.max():.1f}  {conv_stripped.mean():.2f}")


if __name__ == "__main__":
    main()
