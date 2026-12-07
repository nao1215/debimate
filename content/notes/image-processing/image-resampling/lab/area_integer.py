"""OpenCV の INTER_AREA で、縮小率がちょうど整数の時とそうでない時の時間を比べる（1 スレッド、21 回の中央値）。

5017x3345 の写真をそのまま 627x418 にする場合と、右端と下端を 1 画素ずつ切って 5016x3344（ちょうど 1/8）にしてから
627x418 にする場合を、同じプロセスで交互に測る。OpenCV は縮小率が整数の時だけ速い処理に切り替える。
"""

import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
RUNS = 21


def median_ms(arr, size):
    ts = []
    for _ in range(RUNS):
        t = time.perf_counter()
        cv2.resize(arr, size, interpolation=cv2.INTER_AREA)
        ts.append(time.perf_counter() - t)
    return float(np.median(ts)) * 1000


def main():
    cv2.setNumThreads(1)
    img = np.asarray(Image.open(HERE / "photos/church.jpg").convert("RGB"))
    exact = np.ascontiguousarray(img[:3344, :5016])
    size = (627, 418)
    a, b = median_ms(img, size), median_ms(exact, size)
    print(f"5017x3345 -> 627x418（1/8 ちょうどではない）  {a:.2f} ms")
    print(f"5016x3344 -> 627x418（ちょうど 1/8）          {b:.2f} ms")
    print(f"比 {a / b:.1f} 倍")


if __name__ == "__main__":
    main()
