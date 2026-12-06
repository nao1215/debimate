"""Orientation の値と画素の回し方の対応、表示された向きの判定。"""

import numpy as np
from PIL import Image

T = Image.Transpose

# 表示する時に、保存された画素へ掛ける変換（Exif の定義、Pillow の ImageOps.exif_transpose と同じ）。
TO_DISPLAY = {
    1: None,
    2: T.FLIP_LEFT_RIGHT,
    3: T.ROTATE_180,
    4: T.FLIP_TOP_BOTTOM,
    5: T.TRANSPOSE,
    6: T.ROTATE_270,  # 時計回りに 90°
    7: T.TRANSVERSE,
    8: T.ROTATE_90,  # 反時計回りに 90°
}

# 正しい向きの絵から、保存する画素を作る変換（TO_DISPLAY の逆）。
TO_STORED = dict(TO_DISPLAY)
TO_STORED[6] = T.ROTATE_90
TO_STORED[8] = T.ROTATE_270

# 正しい向きの絵に掛けると、その見え方になる変換と、見え方の名前。
LOOKS = [
    (None, "正しい向き"),
    (T.ROTATE_90, "反時計回りに 90° 回転"),
    (T.ROTATE_270, "時計回りに 90° 回転"),
    (T.ROTATE_180, "逆さま"),
    (T.FLIP_LEFT_RIGHT, "左右反転"),
    (T.FLIP_TOP_BOTTOM, "上下反転"),
    (T.TRANSPOSE, "左右反転して反時計回りに 90° 回転"),
    (T.TRANSVERSE, "左右反転して時計回りに 90° 回転"),
]


def apply(img, t):
    return img if t is None else img.transpose(t)


def looks(img, upright):
    """img が、正しい向きの絵 upright をどう回した見え方かを、画素の差が一番小さいもので決める。"""
    a = np.asarray(img.convert("L").resize((64, 64)), dtype=np.float64)
    best = None
    for t, name in LOOKS:
        ref = apply(upright, t)
        if (ref.width > ref.height) != (img.width > img.height):
            continue
        b = np.asarray(ref.convert("L").resize((64, 64)), dtype=np.float64)
        d = np.abs(a - b).mean()
        if best is None or d < best[0]:
            best = (d, name)
    return best[1]
