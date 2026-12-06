"""同じ quality で 4:4:4・4:2:2・4:2:0 の JPEG を Pillow で書き出し、容量と色差を比べる。

色差は元の PNG と、JPEG をデコードした画像の画素ごとの ΔE00。
mean は全画素の平均、p99 は 99 パーセンタイル、ge5 は ΔE00 が 5 以上の画素の割合（%）。
"""

import numpy as np

from common import ALL_NAMES, SUBSAMPLING, de00, decode, encode_pillow, jpeg_sampling, load

QUALITIES = [50, 75, 90, 95, 100]


def main():
    print("name\tquality\tsampling\tbytes\tbpp\tmean\tp99\tge5")
    for name in ALL_NAMES:
        rgb = load(name)
        h, w, _ = rgb.shape
        for q in QUALITIES:
            for s in SUBSAMPLING:
                data = encode_pillow(rgb, q, s)
                assert jpeg_sampling(data) == s
                d = de00(rgb, decode(data))
                print(
                    f"{name}\t{q}\t{s}\t{len(data)}\t{len(data) * 8 / (w * h):.3f}\t"
                    f"{d.mean():.3f}\t{float(np.percentile(d, 99)):.2f}\t{(d >= 5).mean() * 100:.2f}"
                )


if __name__ == "__main__":
    main()
