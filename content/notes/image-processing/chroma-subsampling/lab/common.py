"""実験で共通に使う処理。

入力画像の読み込み、JPEG のサンプリング係数の取り出し、
2 枚の画像の色差（ΔE00）を扱う。
"""

import io
import struct
from pathlib import Path

import colour
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

HERE = Path(__file__).resolve().parent
PHOTOS = HERE / "photos"
INPUTS = HERE / "inputs"
OUT = HERE / "output"

# 写真の短い名前、Wikimedia Commons のファイル名、縮小の倍率
PHOTO_FILES = {
    "kingfisher": ("Alcedo_azurea_-_Julatten.jpg", 2),
    "fox": ("Alaska_Red_Fox_(Vulpes_vulpes).jpg", 2),
    "salineras": ("Salineras_de_Maras,_Maras,_Perú,_2015-07-30,_DD_12.JPG", 4),
    "chipmunk": ("Streifenhoernchen.jpg", 2),
}

# UI の画像（make_inputs.py が inputs/ に作る PNG）
UI_NAMES = ["text", "screenshot", "chart"]

ALL_NAMES = list(PHOTO_FILES) + UI_NAMES

# Pillow の subsampling 引数の値
SUBSAMPLING = {"4:4:4": 0, "4:2:2": 1, "4:2:0": 2}


def load(name: str) -> np.ndarray:
    """入力画像を RGB の uint8 配列で返す。"""
    return np.asarray(Image.open(INPUTS / f"{name}.png").convert("RGB")).copy()


def encode_pillow(rgb: np.ndarray, quality: int, subsampling: str) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, "JPEG", quality=quality, subsampling=SUBSAMPLING[subsampling])
    return buf.getvalue()


def decode(data: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).copy()


def jpeg_sampling(data: bytes) -> str:
    """JPEG の SOF セグメントから成分ごとのサンプリング係数を取り出し、4:4:4 などで返す。"""
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            raise ValueError("marker expected")
        marker = data[i + 1]
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            n = data[i + 9]
            comps = []
            for k in range(n):
                hv = data[i + 10 + 3 * k + 1]
                comps.append((hv >> 4, hv & 0x0F))
            return sampling_name(comps)
        i += 2 + length
    raise ValueError("SOF not found")


def sampling_name(comps) -> str:
    if len(comps) == 1:
        return "gray"
    (yh, yv), (cbh, cbv), (crh, crv) = comps[:3]
    if (cbh, cbv) != (crh, crv):
        return f"Y{yh}x{yv} Cb{cbh}x{cbv} Cr{crh}x{crv}"
    h, v = yh // cbh, yv // cbv
    return {(1, 1): "4:4:4", (2, 1): "4:2:2", (2, 2): "4:2:0", (4, 1): "4:1:1", (1, 2): "4:4:0"}.get(
        (h, v), f"{yh}x{yv},{cbh}x{cbv}"
    )


def avif_sampling(data: bytes) -> str:
    """AVIF の av1C ボックスから chroma_subsampling_x・y を取り出す。"""
    k = data.find(b"av1C")
    if k < 0:
        raise ValueError("av1C not found")
    b = data[k + 4 + 2]
    mono = (b >> 4) & 1
    sx, sy = (b >> 3) & 1, (b >> 2) & 1
    if mono:
        return "gray"
    return {(0, 0): "4:4:4", (1, 0): "4:2:2", (1, 1): "4:2:0"}[(sx, sy)]


def to_lab(rgb: np.ndarray) -> np.ndarray:
    srgb = rgb.astype(np.float64) / 255
    return colour.XYZ_to_Lab(colour.sRGB_to_XYZ(srgb))


def de00(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """2 枚の sRGB 画像（uint8）の画素ごとの ΔE00。"""
    return colour.delta_E(to_lab(a), to_lab(b), method="CIE 2000")
