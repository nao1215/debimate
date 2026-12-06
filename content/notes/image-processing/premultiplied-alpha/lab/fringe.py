"""透明な画素の RGB を変えて、ストレートアルファのまま縮小した時の縁のずれを測る。

透明な画素の RGB を、元のまま・黒・白・近い画素の色で埋めた（bleed）の 4 通りにする。
それぞれを OpenCV の resize（INTER_AREA）で 1/8 に縮小し、
乗算済みアルファで縮小した結果と比べる（灰色の背景に重ねて ΔE00、半透明な画素の平均）。
乗算済みアルファで縮小した結果は、透明な画素の RGB によらず同じになる。

出力は output/fringe.txt。
"""

import cv2
import numpy as np

from common import NAMES, bleed, composite, de00, edge_mask, fill_transparent, load

SCALE = 8


def straight(rgba):
    h, w, _ = rgba.shape
    return cv2.resize(rgba, (w // SCALE, h // SCALE), interpolation=cv2.INTER_AREA)


def premultiplied(rgba):
    """RGB に α を掛けてから縮小し、縮小した後で α で割る。"""
    h, w, _ = rgba.shape
    f = rgba.astype(np.float32) / 255
    f[..., :3] *= f[..., 3:4]
    small = cv2.resize(f, (w // SCALE, h // SCALE), interpolation=cv2.INTER_AREA)
    a = small[..., 3:4]
    rgb = np.where(a > 0, small[..., :3] / np.maximum(a, 1e-12), 0)
    out = np.concatenate([rgb, a], axis=2)
    return np.clip(np.round(out * 255), 0, 255).astype(np.uint8)


VARIANTS = {
    "元のまま": lambda x: x,
    "黒": lambda x: fill_transparent(x, (0, 0, 0)),
    "白": lambda x: fill_transparent(x, (255, 255, 255)),
    "近い画素の色": bleed,
}


def main() -> None:
    print("OpenCV resize（INTER_AREA）で 1/8。乗算済みアルファで縮小した結果との ΔE00（半透明な画素の平均 / 99 パーセンタイル）")
    print("写真\t" + "\t".join(VARIANTS) + "\t乗算済み同士（黒と白）")
    for name in NAMES:
        src = load(name)
        ref = premultiplied(src)
        m = edge_mask(ref)
        cells = []
        for label, make in VARIANTS.items():
            got = straight(make(src))
            d = de00(composite(got[m]), composite(ref[m]))
            cells.append(f"{d.mean():.2f}/{np.percentile(d, 99):.1f}")
        pb = premultiplied(fill_transparent(src, (0, 0, 0)))
        pw = premultiplied(fill_transparent(src, (255, 255, 255)))
        dd = de00(composite(pb[m]), composite(pw[m]))
        print(f"{name}\t" + "\t".join(cells) + f"\t{dd.max():.2f}", flush=True)


if __name__ == "__main__":
    main()
