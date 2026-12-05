"""sRGB の値と光量（線形光）を行き来する関数と、2 通りの縮小。

変換の式は IEC 61966-2-1（sRGB）の定義の通り。
"""

import numpy as np
from PIL import Image


def to_linear(code):
    """0〜255 の sRGB の値を、0〜1 の光量にする。"""
    c = np.asarray(code, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(light):
    """0〜1 の光量を、0〜255 の sRGB の値（小数のまま）にする。"""
    v = np.clip(np.asarray(light, dtype=np.float64), 0.0, 1.0)
    c = np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)
    return c * 255.0


def resize_srgb(img, size, method=Image.Resampling.LANCZOS):
    """sRGB の値のまま縮める（Pillow の既定の動き）。"""
    return img.resize(size, method)


def resize_linear(img, size, method=Image.Resampling.LANCZOS):
    """光量に直してから縮め、sRGB の値に戻す。

    Pillow は 32 ビット浮動小数点の画像（モード F）も縮められるので、
    チャンネルごとに F にして縮める。
    """
    arr = np.asarray(img.convert("RGB"))
    lut = to_linear(np.arange(256)).astype(np.float32)
    out = []
    for ch in range(3):
        f = Image.fromarray(lut[arr[..., ch]])
        out.append(np.asarray(f.resize(size, method), dtype=np.float64))
    code = to_srgb(np.stack(out, axis=-1))
    return Image.fromarray(np.round(code).astype(np.uint8))
