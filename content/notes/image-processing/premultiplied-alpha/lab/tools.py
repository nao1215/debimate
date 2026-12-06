"""縮小・回転・ぼかしが、透明な画素の RGB を縁へ混ぜるかを確かめる。

同じ写真から、α が 0 の画素の RGB だけを黒 (0,0,0) と白 (255,255,255) に替えた
2 枚を作る。2 枚は見た目が同じなので、乗算済みアルファで計算する処理なら結果も同じになる。
処理の結果を灰色の背景に重ね、半透明な画素での ΔE00 の平均と最大を出す。

出力は output/tools.txt。
"""

import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pyvips
from PIL import Image, ImageFilter

from common import NAMES, composite, de00, edge_mask, fill_transparent, load

SCALE = 8  # 1/8 に縮小する
SIGMA = 4.0  # ぼかしの標準偏差（画素）
ANGLE = 10  # 回転の角度


def pil(rgba):
    return Image.fromarray(rgba, "RGBA")


def arr(im):
    return np.asarray(im.convert("RGBA"))


def vips_in(rgba):
    h, w, _ = rgba.shape
    # ファイルから読み込んだ時と同じく sRGB の 4 バンド（4 つ目がアルファ）として扱わせる
    im = pyvips.Image.new_from_memory(rgba.tobytes(), w, h, 4, "uchar")
    return im.copy(interpretation="srgb")


def vips_out(im):
    return np.ndarray(
        buffer=im.cast("uchar").write_to_memory(),
        dtype=np.uint8,
        shape=(im.height, im.width, im.bands),
    )


def magick(rgba, *args):
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "in.png", Path(d) / "out.png"
        pil(rgba).save(src)
        subprocess.run(["magick", str(src), *args, f"PNG32:{dst}"], check=True)
        return arr(Image.open(dst))


def size(rgba):
    h, w, _ = rgba.shape
    return (w // SCALE, h // SCALE)


OPS = {
    "Pillow resize（LANCZOS）": lambda x: arr(pil(x).resize(size(x), Image.LANCZOS)),
    "Pillow reduce": lambda x: arr(pil(x).reduce(SCALE)),
    "Pillow thumbnail": lambda x: (lambda im: (im.thumbnail(size(x)), arr(im))[1])(pil(x)),
    "Pillow rotate（BICUBIC）": lambda x: arr(pil(x).rotate(ANGLE, Image.BICUBIC)),
    "Pillow GaussianBlur": lambda x: arr(pil(x).filter(ImageFilter.GaussianBlur(SIGMA))),
    "OpenCV resize（INTER_AREA）": lambda x: cv2.resize(x, size(x), interpolation=cv2.INTER_AREA),
    "OpenCV resize（INTER_LINEAR）": lambda x: cv2.resize(x, size(x), interpolation=cv2.INTER_LINEAR),
    "OpenCV warpAffine（回転）": lambda x: cv2.warpAffine(
        x,
        cv2.getRotationMatrix2D((x.shape[1] / 2, x.shape[0] / 2), ANGLE, 1.0),
        (x.shape[1], x.shape[0]),
        flags=cv2.INTER_CUBIC,
    ),
    "OpenCV GaussianBlur": lambda x: cv2.GaussianBlur(x, (0, 0), SIGMA),
    "libvips resize": lambda x: vips_out(vips_in(x).resize(1 / SCALE)),
    "libvips thumbnail_image": lambda x: vips_out(vips_in(x).thumbnail_image(size(x)[0])),
    "libvips gaussblur": lambda x: vips_out(vips_in(x).gaussblur(SIGMA)),
    "ImageMagick -resize": lambda x: magick(x, "-resize", f"{100 / SCALE}%"),
    "ImageMagick -thumbnail": lambda x: magick(x, "-thumbnail", f"{100 / SCALE}%"),
    "ImageMagick -rotate": lambda x: magick(x, "-background", "none", "-rotate", str(ANGLE)),
    "ImageMagick -blur": lambda x: magick(x, "-blur", f"0x{SIGMA}"),
}


def compare(a, b):
    """2 つの結果を灰色に重ね、どちらかで半透明な画素の ΔE00 を返す。"""
    if a.shape != b.shape:
        raise ValueError(f"大きさが違う: {a.shape} {b.shape}")
    m = edge_mask(a) | edge_mask(b)
    d = de00(composite(a[m]), composite(b[m]))
    return d


def main() -> None:
    import sys

    only = sys.argv[1:]  # 処理の名前の一部を渡すと、それだけを測る
    names = list(NAMES)
    print(f"縮小は 1/{SCALE}、ぼかしは σ={SIGMA}、回転は {ANGLE} 度。")
    print("値は、透明な画素を黒にした入力と白にした入力の結果の ΔE00（半透明な画素の平均 / 最大）。")
    print("処理\t" + "\t".join(names) + "\t6 枚の平均")
    inputs = {}
    for n in names:
        src = load(n)
        inputs[n] = (fill_transparent(src, (0, 0, 0)), fill_transparent(src, (255, 255, 255)))
    for label, op in OPS.items():
        if only and not any(k in label for k in only):
            continue
        cells, means = [], []
        for n in names:
            black, white = inputs[n]
            d = compare(op(black), op(white))
            cells.append(f"{d.mean():.2f}/{d.max():.1f}")
            means.append(d.mean())
        print(f"{label}\t" + "\t".join(cells) + f"\t{np.mean(means):.2f}", flush=True)


if __name__ == "__main__":
    main()
