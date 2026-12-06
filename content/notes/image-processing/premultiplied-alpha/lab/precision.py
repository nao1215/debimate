"""8 ビットの乗算済みアルファに直して戻すと、色の値がどれだけ残るかを数える。

色の値 C（0〜255）と α（1〜255）の全ての組で、
乗算済みの値 P = round(C × α / 255) を作り、C' = round(P × 255 / α) に戻す。
α ごとに、戻した値の種類の数と、元の値との差の最大を出す。

出力は output/precision.txt。
"""

import numpy as np


def roundtrip(alpha: int) -> np.ndarray:
    c = np.arange(256)
    p = np.round(c * alpha / 255)
    return np.clip(np.round(p * 255 / alpha), 0, 255).astype(int)


def main() -> None:
    print("α\t戻した値の種類\t差の最大")
    for a in (1, 2, 4, 8, 16, 32, 64, 128, 192, 255):
        back = roundtrip(a)
        diff = np.abs(back - np.arange(256)).max()
        print(f"{a}\t{len(np.unique(back))}\t{diff}")
    # 全ての α での一覧（図で使う）
    print()
    print("α\t種類")
    for a in range(1, 256):
        print(f"{a}\t{len(np.unique(roundtrip(a)))}")


if __name__ == "__main__":
    main()
