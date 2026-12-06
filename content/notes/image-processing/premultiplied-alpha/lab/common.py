"""実験で共通に使う処理。

透過 PNG の読み込み、透明な画素の色の差し替え、背景への合成、
2 枚の合成結果の色差（ΔE00）を扱う。
"""

from pathlib import Path

import colour
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

HERE = Path(__file__).resolve().parent
PHOTOS = HERE / "photos"
OUT = HERE / "output"

# 写真の短い名前と、Wikimedia Commons のファイル名
NAMES = {
    "dahlia": "Blue_Flower_Transparent_Background.png",
    "bouquet": "Bosje_bloemen.png",
    "cactus": "Cactus_flower_extracted.png",
    "cake": "Erdbeerkuchen.png",
    "raspberry": "Rasberries.png",
    "sunflower": "SunflowerIMG_2257_WP2.png",
}

# 合成に使う背景（灰色）
GRAY = (128, 128, 128)


def load(name: str) -> np.ndarray:
    """写真を RGBA の uint8 配列で返す（ICC プロファイルは使わない）。"""
    im = Image.open(PHOTOS / NAMES[name])
    return np.asarray(im.convert("RGBA")).copy()


def fill_transparent(rgba: np.ndarray, color) -> np.ndarray:
    """α が 0 の画素の RGB だけを color に替える。見た目は変わらない。"""
    out = rgba.copy()
    out[out[..., 3] == 0, :3] = color
    return out


def bleed(rgba: np.ndarray) -> np.ndarray:
    """α が 0 の画素の RGB を、いちばん近い α > 0 の画素の RGB で埋める。"""
    from scipy import ndimage

    clear = rgba[..., 3] == 0
    _, (iy, ix) = ndimage.distance_transform_edt(clear, return_indices=True)
    out = rgba.copy()
    out[..., :3] = rgba[iy, ix, :3]
    return out


def composite(rgba: np.ndarray, back=GRAY) -> np.ndarray:
    """ストレートアルファの RGBA を背景に重ね、RGB（0〜1 の float）を返す。"""
    c = rgba[..., :3].astype(np.float64) / 255
    a = rgba[..., 3:4].astype(np.float64) / 255
    b = np.asarray(back, dtype=np.float64) / 255
    return a * c + (1 - a) * b


def to_lab(rgb01: np.ndarray) -> np.ndarray:
    """sRGB の数値（0〜1）を CIE Lab に直す。"""
    xyz = colour.sRGB_to_XYZ(rgb01)
    return colour.XYZ_to_Lab(xyz)


def de00(rgb_a: np.ndarray, rgb_b: np.ndarray) -> np.ndarray:
    """画素ごとの ΔE00。"""
    return colour.delta_E(to_lab(rgb_a), to_lab(rgb_b), method="CIE 2000")


def edge_mask(rgba: np.ndarray) -> np.ndarray:
    """縮小の結果で、半透明（0 < α < 255）になった画素。"""
    a = rgba[..., 3]
    return (a > 0) & (a < 255)


def premultiply(rgba: np.ndarray) -> np.ndarray:
    """float の乗算済みアルファ（RGB に α を掛けた値）にする。0〜1。"""
    f = rgba.astype(np.float64) / 255
    f[..., :3] *= f[..., 3:4]
    return f


def unpremultiply(f: np.ndarray) -> np.ndarray:
    """float の乗算済みアルファを、ストレートアルファの uint8 に戻す。"""
    out = f.copy()
    a = out[..., 3:4]
    with np.errstate(invalid="ignore", divide="ignore"):
        out[..., :3] = np.where(a > 0, out[..., :3] / a, 0)
    return np.clip(np.round(out * 255), 0, 255).astype(np.uint8)
