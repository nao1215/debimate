"""縮小すると別の絵が出る画像（image scaling attack）を作り、OpenCV と Pillow で縮めて比べる。

OpenCV の INTER_LINEAR で幅と高さを 1/8 にすると、出力の 1 画素は入力の 8x8 画素のうち
真ん中の 2x2 画素（8v+3 と 8v+4 の行・列）だけの平均になる。その 2x2 画素をフクロウの画素で
塗り替える。64 画素のうち 4 画素しか変えないので、元の大きさでは亀の写真に見える。

写真はどちらも Wikimedia Commons の画像（CC BY-SA 4.0）。
https://commons.wikimedia.org/wiki/File:Radiated_tortoise_(Astrochelys_radiata)_Tsimanampetsotsa.jpg
https://commons.wikimedia.org/wiki/File:Eurasian_eagle-owl_(44034).jpg
"""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
OUT = HERE / "output"
S = 8


def main():
    OUT.mkdir(exist_ok=True)
    base = np.asarray(Image.open(HERE / "photos/tortoise.jpg").convert("RGB")).copy()  # 6000x4000
    h, w = base.shape[0] // S, base.shape[1] // S  # 500x750
    owl = Image.open(HERE / "photos/owl.jpg").convert("RGB")
    owl = owl.crop((0, 0, owl.width, owl.width * h // w))  # 縦横比を合わせて上を残す
    target = np.asarray(owl.resize((w, h), Image.Resampling.LANCZOS))

    attacked = base.copy()
    for dy in (3, 4):
        for dx in (3, 4):
            attacked[dy::S, dx::S][:h, :w] = target

    Image.fromarray(attacked).save(OUT / "attack_full.png")
    cv = cv2.resize(attacked, (w, h), interpolation=cv2.INTER_LINEAR)
    pil = np.asarray(Image.fromarray(attacked).resize((w, h), Image.Resampling.BILINEAR))
    Image.fromarray(cv).save(OUT / "attack_opencv_linear.png")
    Image.fromarray(pil).save(OUT / "attack_pillow_bilinear.png")

    changed = np.any(attacked != base, axis=2).mean()
    print(f"入力 {base.shape[1]}x{base.shape[0]}、出力 {w}x{h}")
    print(f"書き換えた画素の割合: {changed:.4f}")
    print(f"OpenCV INTER_LINEAR とフクロウの差（平均、0〜255）: {np.abs(cv.astype(int) - target).mean():.2f}")
    print(f"Pillow BILINEAR とフクロウの差（平均、0〜255）: {np.abs(pil.astype(int) - target).mean():.2f}")


if __name__ == "__main__":
    main()
