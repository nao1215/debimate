"""赤い文字の画像（inputs/text.png）を、文字の色と背景の色の組ごとに分けて色差を数える。

1. 使った色の Y・Cb・Cr（JPEG の JFIF が使う BT.601 の式、0〜255）。
2. quality 100 で 4:4:4 と 4:2:0 にした時の、組ごとの ΔE00 が 5 以上の画素の割合（%）。
3. 4:2:0 で ΔE00 が 5 以上になった画素の、CIE Lab の L*（明るさ）の変化の平均。

出力は output/regions.txt。
"""

from common import de00, decode, encode_pillow, load, to_lab

COLORS = {
    "赤 (230, 30, 30)": (230, 30, 30),
    "青 (20, 60, 200)": (20, 60, 200),
    "白 (255, 255, 255)": (255, 255, 255),
}

# text.png の行の範囲（make_inputs.py の座標）
REGIONS = {
    "赤い文字・青い背景（16 px）": (0, 40),
    "赤い文字・青い背景（26 px）": (40, 100),
    "青い文字・赤い背景（16 px）": (100, 132),
    "白い文字・赤い背景（16 px）": (132, 170),
    "1 px の線・青い背景": (180, 230),
}


def ycbcr(rgb):
    r, g, b = rgb
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return y, cb, cr


def main():
    print("1. 色の Y・Cb・Cr")
    print("色\tY\tCb\tCr")
    for name, rgb in COLORS.items():
        y, cb, cr = ycbcr(rgb)
        print(f"{name}\t{y:.1f}\t{cb:.1f}\t{cr:.1f}")

    rgb = load("text")
    dec = {s: decode(encode_pillow(rgb, 100, s)) for s in ("4:4:4", "4:2:0")}
    d = {s: de00(rgb, v) for s, v in dec.items()}
    print()
    print("2. quality 100 で ΔE00 が 5 以上の画素の割合（%）")
    print("行\t4:4:4\t4:2:0")
    for name, (y0, y1) in REGIONS.items():
        print(f"{name}\t{(d['4:4:4'][y0:y1] >= 5).mean() * 100:.2f}\t{(d['4:2:0'][y0:y1] >= 5).mean() * 100:.2f}")
    print(f"全体\t{(d['4:4:4'] >= 5).mean() * 100:.2f}\t{(d['4:2:0'] >= 5).mean() * 100:.2f}")
    print(f"4:2:0 の ΔE00 の最大\t{d['4:2:0'].max():.1f}")
    m = d["4:2:0"] >= 5
    dl = to_lab(dec["4:2:0"])[..., 0] - to_lab(rgb)[..., 0]
    print()
    print("3. 4:2:0 で ΔE00 が 5 以上になった画素の L* の変化")
    print(f"画素数\t{m.sum()}\tL* の変化の平均\t{dl[m].mean():.2f}\tL* が下がった画素の割合（%）\t{(dl[m] < 0).mean() * 100:.1f}")


if __name__ == "__main__":
    main()
