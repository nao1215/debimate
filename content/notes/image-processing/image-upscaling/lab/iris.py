"""オオヤマネコの左目の虹彩の色を、元の画像と 4 倍に戻した画像で比べる。

uv run python iris.py > output/iris.txt
  虹彩は、瞳の中心 (267, 233) から半径 6〜13 画素の輪とした（元の画像を目で見て決めた）。
  輪の中の画素の平均色を sRGB と CIE Lab で求め、元の画像との色差を CIEDE2000（ΔE00）で測る。
"""
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.color import deltaE_ciede2000, rgb2lab

HERE = Path(__file__).parent
WORK = HERE / "work"
CENTER = (267, 233)
R_IN, R_OUT = 6, 13
METHODS = ["bicubic", "lanczos", "swinir", "realesrnet", "realesrgan", "swinir_gan"]


def ring_mean(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    yy, xx = np.mgrid[: a.shape[0], : a.shape[1]]
    r = np.hypot(xx - CENTER[0], yy - CENTER[1])
    m = (r >= R_IN) & (r <= R_OUT)
    return a[m].mean(axis=0)


def lab(rgb):
    return rgb2lab((rgb / 255)[None, None, :])[0, 0]


def main():
    gt = ring_mean(WORK / "gt" / "lynx.png")
    print(f"{'条件':6} {'方法':11} {'平均の RGB':18} {'L':>5} {'a':>6} {'b':>6} {'ΔE00':>6}")
    g = lab(gt)
    print(f"{'-':6} {'gt':11} {str(tuple(int(round(v)) for v in gt)):18} {g[0]:5.1f} {g[1]:6.1f} {g[2]:6.1f} {0:6.1f}")
    for cond in ("clean", "jpeg"):
        for m in METHODS:
            c = ring_mean(WORK / "sr" / cond / m / "lynx.png")
            lc = lab(c)
            de = deltaE_ciede2000(g[None, None, :], lc[None, None, :])[0, 0]
            print(f"{cond:6} {m:11} {str(tuple(int(round(v)) for v in c)):18} {lc[0]:5.1f} {lc[1]:6.1f} {lc[2]:6.1f} {de:6.1f}")


if __name__ == "__main__":
    main()
