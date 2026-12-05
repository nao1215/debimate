"""白地に黒の文字と黒地に白の文字を 1/4 に縮め、文字の範囲の光量の平均を比べる。

文字の形が同じなら、黒い文字の画像と白い文字の画像の光量は足して 1 になる。
光量で縮めればその関係が残り、sRGB の値のまま縮めると両方とも暗い側へずれる。
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from srgb import resize_linear, resize_srgb, to_linear

OUT = Path(__file__).parent / "output"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
TEXT = "画像を縮めると文字の太さが変わる"


def render(fg, bg):
    font = ImageFont.truetype(FONT, 96, index=0)
    img = Image.new("RGB", (1600, 160), bg)
    draw = ImageDraw.Draw(img)
    draw.fontmode = "1"  # 縁を中間の色にしない（白か黒だけで描く）
    draw.text((32, 16), TEXT, font=font, fill=fg)
    return img


def light(img):
    return to_linear(np.asarray(img)).mean()


def main():
    OUT.mkdir(exist_ok=True)
    black = render((0, 0, 0), (255, 255, 255))
    white = render((255, 255, 255), (0, 0, 0))
    size = (black.width // 4, black.height // 4)
    print("画像全体の光量の平均")
    print(f"  元の画像        白地に黒い文字 {light(black):.3f}、黒地に白い文字 {light(white):.3f}、"
          f"足すと {light(black) + light(white):.3f}")
    for label, fn in (("sRGB の値のまま", resize_srgb), ("光量に直して", resize_linear)):
        b, w = fn(black, size), fn(white, size)
        tag = "srgb" if fn is resize_srgb else "linear"
        b.save(OUT / f"text_black_{tag}.png")
        w.save(OUT / f"text_white_{tag}.png")
        print(f"  {label:<10} 白地に黒い文字 {light(b):.3f}、黒地に白い文字 {light(w):.3f}、"
              f"足すと {light(b) + light(w):.3f}")


if __name__ == "__main__":
    main()
