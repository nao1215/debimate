"""同心円の縞（ゾーンプレート）を縮小し、残った偽の模様と、残すべき縞の濃さを測る。

縞の細かさは中心からの距離 r に比例し、r の所で 1 画素あたり r / N 周期になる。
縮小率 s の出力が表せるのは 1 画素あたり 0.5 周期まで（入力では 0.5 / s 周期）なので、
それより細かい輪は灰色一色になるのが正しい。そこに残った濃淡を「偽の模様」として数える。
"""

import csv
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import resample

N = 2048
OUT = Path(__file__).parent / "output"


def zone_plate(n=N):
    y, x = np.mgrid[0:n, 0:n] + 0.5 - n / 2
    return 0.5 + 0.5 * np.cos(np.pi * (x * x + y * y) / n)


def measure(small, s):
    m = small.shape[0]
    y, x = (np.mgrid[0:m, 0:m] + 0.5 - m / 2) * s  # 入力の座標に戻した距離
    r = np.hypot(x, y)
    cut = N / (2 * s)  # ここより外の輪は、出力では表せない
    fake = small[(r > 1.3 * cut) & (r < 0.95 * N / 2)]
    keep = small[r < 0.7 * cut]
    return fake.std(), keep.std()


def methods(img):
    u8 = (img * 255).round().astype(np.uint8)
    pil = Image.fromarray(u8)

    def p(flt, gap=None):
        return lambda w: np.asarray(pil.resize((w, w), flt, reducing_gap=gap), dtype=float) / 255

    def c(flag):
        return lambda w: cv2.resize(u8, (w, w), interpolation=flag).astype(float) / 255

    def own(kernel, widen):
        return lambda w: resample.resize(img, w, w, kernel, widen)

    return {
        "自作 nearest": own("nearest", False),
        "自作 bilinear（広げない）": own("bilinear", False),
        "自作 bilinear（広げる）": own("bilinear", True),
        "自作 lanczos3（広げる）": own("lanczos3", True),
        "Pillow NEAREST": p(Image.Resampling.NEAREST),
        "Pillow BILINEAR": p(Image.Resampling.BILINEAR),
        "Pillow BICUBIC": p(Image.Resampling.BICUBIC),
        "Pillow LANCZOS": p(Image.Resampling.LANCZOS),
        "Pillow LANCZOS（reducing_gap=2）": p(Image.Resampling.LANCZOS, 2.0),
        "OpenCV INTER_NEAREST": c(cv2.INTER_NEAREST),
        "OpenCV INTER_LINEAR": c(cv2.INTER_LINEAR),
        "OpenCV INTER_CUBIC": c(cv2.INTER_CUBIC),
        "OpenCV INTER_LANCZOS4": c(cv2.INTER_LANCZOS4),
        "OpenCV INTER_AREA": c(cv2.INTER_AREA),
    }


def main():
    OUT.mkdir(exist_ok=True)
    img = zone_plate()
    Image.fromarray((img * 255).round().astype(np.uint8)).save(OUT / "zoneplate.png")
    ms = methods(img)

    # 1/8 に縮めた時の値
    w = csv.writer(sys.stdout)
    w.writerow(["方法", "偽の模様", "残すべき縞"])
    rows = []
    for name, f in ms.items():
        small = f(N // 8)
        fake, keep = measure(small, 8)
        rows.append([name, f"{fake:.4f}", f"{keep:.4f}"])
        w.writerow(rows[-1])
        Image.fromarray((np.clip(small, 0, 1) * 255).round().astype(np.uint8)).save(
            OUT / f"zp8_{name.replace(' ', '_')}.png"
        )
    with open(OUT / "zoneplate_8.csv", "w", newline="") as fp:
        csv.writer(fp).writerows([["方法", "偽の模様", "残すべき縞"], *rows])

    # 縮小率を 1.5 倍から 10 倍まで変えた時の偽の模様
    sweep = ["自作 nearest", "自作 bilinear（広げない）", "自作 bilinear（広げる）", "自作 lanczos3（広げる）",
             "Pillow BILINEAR", "OpenCV INTER_LINEAR", "OpenCV INTER_AREA"]
    with open(OUT / "sweep.csv", "w", newline="") as fp:
        cw = csv.writer(fp)
        cw.writerow(["縮小率", *sweep])
        for s in np.arange(1.5, 10.01, 0.25):
            m = int(round(N / s))
            cw.writerow([f"{N / m:.3f}", *[f"{measure(ms[k](m), N / m)[0]:.4f}" for k in sweep]])


if __name__ == "__main__":
    main()
