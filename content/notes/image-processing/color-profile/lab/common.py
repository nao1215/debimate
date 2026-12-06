"""色の測り方の共通部分。

色は全て CIE Lab（D50）に直して比べる。Lab は表示する機器によらない色の座標で、
画像の画素の数値をプロファイルで Lab に直すと、その画素が本来どの色を指すかが決まる。
色差は CIEDE2000（ΔE00）で測る。
"""

import io

import numpy as np
import pyvips
from PIL import Image, ImageCms


def load(path):
    return pyvips.Image.new_from_file(str(path))


def has_profile(img):
    return img.get_typeof("icc-profile-data") != 0


def profile_name(path):
    """ファイルに埋め込まれたプロファイルの説明の文字列。無ければ「なし」。"""
    icc = Image.open(path).info.get("icc_profile")
    if not icc:
        return "なし"
    return ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip()


def profile_bytes(path):
    icc = Image.open(path).info.get("icc_profile")
    return len(icc) if icc else 0


def true_lab(img):
    """埋め込まれたプロファイルに従って画素を Lab に直す。画素が本来指す色。"""
    return img.icc_import(embedded=True, pcs="lab", intent="relative")


def shown_lab(img):
    """表示する側がする解釈で Lab に直す。プロファイルがあればそれ、無ければ sRGB とみなす。"""
    if has_profile(img):
        return img.icc_import(embedded=True, pcs="lab", intent="relative")
    return img.icc_import(input_profile="srgb", pcs="lab", intent="relative")


def as_srgb_numbers(img):
    """プロファイルを外し、画素の数値だけを残す（数値は変えない）。"""
    out = img.copy()
    if has_profile(out):
        out.remove("icc-profile-data")
    return out


def to_srgb(img):
    """埋め込まれたプロファイルから sRGB に変換する（sRGB の外の色は sRGB の端に寄る）。"""
    return img.icc_transform("srgb", embedded=True, intent="relative")


def array(img):
    return np.ndarray(buffer=img.write_to_memory(), dtype=np.float32 if img.format == "float" else np.uint8,
                      shape=[img.height, img.width, img.bands])


def de00(lab_a, lab_b):
    """2 つの Lab 画像の画素ごとの ΔE00。"""
    if (lab_a.width, lab_a.height) != (lab_b.width, lab_b.height):
        lab_a = lab_a.resize(lab_b.width / lab_a.width, vscale=lab_b.height / lab_a.height)
    return array(lab_a.dE00(lab_b))[..., 0]
