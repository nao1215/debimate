"""拡大の比較。写真の一部を 8 倍にし、段差（暗い所と明るい所の境目）の行き過ぎ（リンギング）を測る。"""

from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
OUT = HERE / "output"
FILTERS = {
    "NEAREST": Image.Resampling.NEAREST,
    "BILINEAR": Image.Resampling.BILINEAR,
    "BICUBIC": Image.Resampling.BICUBIC,
    "LANCZOS": Image.Resampling.LANCZOS,
}


def main():
    OUT.mkdir(exist_ok=True)
    # 亀の頭のあたりを 1/16 に縮めて 64x48 にしたものを、8 倍の 512x384 に戻す
    tortoise = Image.open(HERE / "photos/tortoise.jpg").convert("RGB")
    small = tortoise.crop((1100, 1950, 2124, 2718)).resize((64, 48), Image.Resampling.LANCZOS)
    small.save(OUT / "up_small.png")
    for name, f in FILTERS.items():
        small.resize((512, 384), f).save(OUT / f"up8_{name}.png")

    # 64 と 192 の段差を 8 倍に拡大し、最小と最大を見る（0〜255 に収まるよう 8 bit で計算する）
    step = np.full((1, 16), 64, dtype=np.uint8)
    step[:, 8:] = 192
    print("フィルター,最小,最大,行き過ぎ（下）,行き過ぎ（上）")
    for name, f in FILTERS.items():
        row = np.asarray(Image.fromarray(step).resize((128, 1), f), dtype=int)[0]
        np.savetxt(OUT / f"step_{name}.txt", row, fmt="%d")
        print(f"{name},{row.min()},{row.max()},{64 - row.min()},{row.max() - 192}")


if __name__ == "__main__":
    main()
