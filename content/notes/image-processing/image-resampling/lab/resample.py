"""カーネルで画素を重み付き平均する縮小・拡大（グレースケール、横と縦を 1 回ずつ）。

widen=True なら、縮小の時にカーネルを縦と横の両方で縮小率の分だけ広げる。
widen=False なら、縮小でも拡大と同じ幅のまま使う。
"""

import numpy as np


def box(x):
    # ニアレストネイバー: 一番近い 1 画素だけ。
    return 1.0 if -0.5 <= x < 0.5 else 0.0


def linear(x):
    # バイリニア: 距離 1 までの三角形。
    return max(0.0, 1 - abs(x))


def lanczos3(x):
    # Lanczos3: sinc を、幅 3 の sinc で窓掛けしたもの。
    return float(np.sinc(x) * np.sinc(x / 3)) if abs(x) < 3 else 0.0


KERNELS = {"nearest": (box, 0.5), "bilinear": (linear, 1.0), "lanczos3": (lanczos3, 3.0)}


def weights(src, dst, kernel, widen):
    f, support = KERNELS[kernel]
    ratio = src / dst  # 縮小なら 1 より大きい
    scale = max(ratio, 1.0) if widen else 1.0
    radius = support * scale
    w = np.zeros((dst, src))
    for v in range(dst):
        center = (v + 0.5) * ratio - 0.5  # 出力の画素の中心を、入力の座標に写す
        lo = int(np.floor(center - radius))
        hi = int(np.ceil(center + radius))
        for u in range(lo, hi + 1):
            k = f((u - center) / scale)
            if k != 0:
                w[v, min(max(u, 0), src - 1)] += k  # 端は端の画素を繰り返す
        w[v] /= w[v].sum()
    return w


def resize(img, width, height, kernel="bilinear", widen=True):
    wy = weights(img.shape[0], height, kernel, widen)
    wx = weights(img.shape[1], width, kernel, widen)
    return wy @ img @ wx.T
