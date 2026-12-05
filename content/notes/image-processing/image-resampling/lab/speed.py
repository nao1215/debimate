"""5017x3345 の写真を 1/8 に縮める時間を、フィルターごとに測る（1 スレッド、21 回の中央値）。"""

import statistics
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
RUNS = 21


def bench(f):
    f()  # 1 回目は捨てる
    ts = []
    for _ in range(RUNS):
        t = time.perf_counter()
        f()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts) * 1000


def main():
    cv2.setNumThreads(1)
    pil = Image.open(HERE / "photos/church.jpg").convert("RGB")
    arr = np.asarray(pil)
    size = (pil.width // 8, pil.height // 8)
    cases = {
        "Pillow NEAREST": lambda: pil.resize(size, Image.Resampling.NEAREST),
        "Pillow BILINEAR": lambda: pil.resize(size, Image.Resampling.BILINEAR),
        "Pillow BICUBIC": lambda: pil.resize(size, Image.Resampling.BICUBIC),
        "Pillow LANCZOS": lambda: pil.resize(size, Image.Resampling.LANCZOS),
        "Pillow LANCZOS（reducing_gap=2）": lambda: pil.resize(size, Image.Resampling.LANCZOS, reducing_gap=2.0),
        "OpenCV INTER_NEAREST": lambda: cv2.resize(arr, size, interpolation=cv2.INTER_NEAREST),
        "OpenCV INTER_LINEAR": lambda: cv2.resize(arr, size, interpolation=cv2.INTER_LINEAR),
        "OpenCV INTER_CUBIC": lambda: cv2.resize(arr, size, interpolation=cv2.INTER_CUBIC),
        "OpenCV INTER_LANCZOS4": lambda: cv2.resize(arr, size, interpolation=cv2.INTER_LANCZOS4),
        "OpenCV INTER_AREA": lambda: cv2.resize(arr, size, interpolation=cv2.INTER_AREA),
    }
    print(f"{pil.width}x{pil.height} -> {size[0]}x{size[1]}")
    print("方法,ミリ秒")
    for name, f in cases.items():
        print(f"{name},{bench(f):.2f}")


if __name__ == "__main__":
    main()
