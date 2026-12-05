"""sRGB の値を光量に直して 8 ビットと 16 ビットの整数で持ち、sRGB の値に戻した時に残る階調の数を数える。

結果は output/precision.csv（入力の値ごとの戻した値）にも書く。
"""

import csv
from pathlib import Path

import numpy as np

from srgb import to_linear, to_srgb

OUT = Path(__file__).parent / "output"


def roundtrip(bits):
    top = 2**bits - 1
    stored = np.round(to_linear(np.arange(256)) * top)
    return np.round(to_srgb(stored / top)).astype(int), stored.astype(int)


def main():
    OUT.mkdir(exist_ok=True)
    back8, stored8 = roundtrip(8)
    back16, _ = roundtrip(16)
    print(f"8 ビットで持った時に残る階調の数: {len(set(back8))} / 256")
    print(f"16 ビットで持った時に残る階調の数: {len(set(back16))} / 256")
    dark = np.arange(64)
    print(f"sRGB の 0〜63 は、8 ビットの光量で {stored8[0]}〜{stored8[63]}"
          f"（{len(set(stored8[dark]))} 階調）になる")
    print(f"sRGB の 192〜255 は、8 ビットの光量で {stored8[192]}〜{stored8[255]} になる")
    for v in (1, 5, 10, 13, 20, 30):
        print(f"  sRGB {v:3d} -> 光量 8 ビット {stored8[v]:3d} -> 戻すと {back8[v]:3d}")
    with open(OUT / "precision.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["srgb", "linear8", "back8", "back16"])
        for v in range(256):
            w.writerow([v, stored8[v], back8[v], back16[v]])


if __name__ == "__main__":
    main()
