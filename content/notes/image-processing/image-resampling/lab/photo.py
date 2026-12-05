"""写真を 1/8 に縮め、OpenCV の INTER_LINEAR・INTER_AREA と Pillow の BILINEAR・LANCZOS を比べる。

写真は rosier の README の素材にも使った Wikimedia Commons の画像（CC BY-SA 4.0）。
https://commons.wikimedia.org/wiki/File:Reformierte_Kirche_Scuol._11-10-2024._(actm.)_02.jpg
"""

import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

OUT = Path(__file__).parent / "output"


def main(src):
    OUT.mkdir(exist_ok=True)
    pil = Image.open(src).convert("RGB")
    arr = np.asarray(pil)
    w, h = pil.width // 8, pil.height // 8
    outs = {
        "opencv_linear": cv2.resize(arr, (w, h), interpolation=cv2.INTER_LINEAR),
        "opencv_area": cv2.resize(arr, (w, h), interpolation=cv2.INTER_AREA),
        "pillow_bilinear": np.asarray(pil.resize((w, h), Image.Resampling.BILINEAR)),
        "pillow_lanczos": np.asarray(pil.resize((w, h), Image.Resampling.LANCZOS)),
    }
    for name, a in outs.items():
        Image.fromarray(a).save(OUT / f"church8_{name}.png")
    print(f"{pil.width}x{pil.height} -> {w}x{h}")


if __name__ == "__main__":
    main(sys.argv[1])
