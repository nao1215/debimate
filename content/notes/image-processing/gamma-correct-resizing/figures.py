"""Gamma-Correct Resizing のノートの図（WebP）を作る。

lab/output/ の結果（stripes.py・photo.py・survey.py・precision.py・text.py の出力）を読む。
画素を比べる図は、縮めずに最近傍で拡大して並べ、可逆の WebP で保存する。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/gamma-correct-resizing/lab
    uv run python stripes.py && uv run python photo.py photos/ojo.jpg 8
    uv run python precision.py && uv run python text.py
    uv run python survey.py 写真... > output/survey.txt
    uv run python ../figures.py
"""

import csv
import sys
import tempfile
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab"
OUT = LAB / "output"
IMG = HERE / "images"
sys.path.insert(0, str(LAB))
from srgb import to_linear, to_srgb  # noqa: E402

INK, SUB, GRID = "#1f1f1f", "#666666", "#d9d9d9"
BLUE, RED, OCHRE = "#4e79a7", "#e15759", "#d4a24c"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def font(size):
    return ImageFont.truetype(CJK, size)


def _style():
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10,
                         "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff"})


def _save(fig, name):
    fig.tight_layout()
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "fig.png"
        fig.savefig(png, dpi=200, facecolor="#ffffff")
        Image.open(png).convert("RGB").save(IMG / name, "WEBP", quality=90, method=6)
    plt.close(fig)
    print(name)


def _row(items, name, gap=28, label_h=0, sub_h=0, fs=26, sfs=22, lossless=True):
    """(画像, 見出し, 補足) を横 1 列に並べる。見出しは画像の上、補足は画像の下に書く。"""
    w = sum(im.width for im, _, _ in items) + gap * (len(items) - 1)
    h = max(im.height for im, _, _ in items)
    canvas = Image.new("RGB", (w + 16, label_h + h + sub_h + 16), "white")
    d = ImageDraw.Draw(canvas)
    x = 8
    for im, label, sub in items:
        cx = x + im.width / 2
        if label:
            d.text((cx, 8 + label_h / 2), label, font=font(fs), fill=INK, anchor="mm")
        canvas.paste(im.convert("RGB"), (int(x), 8 + label_h))
        d.rectangle([x - 1, 8 + label_h - 1, x + im.width, 8 + label_h + im.height], outline=GRID)
        if sub:
            d.text((cx, 8 + label_h + h + sub_h / 2), sub, font=font(sfs), fill=SUB, anchor="mm")
        x += im.width + gap
    if lossless:
        canvas.save(IMG / name, "WEBP", lossless=True, method=6)
    else:
        canvas.save(IMG / name, "WEBP", quality=92, method=6)
    print(name, canvas.size)


def _zoom(path, n=12, s=22):
    """縮める前の画像の左上 n×n 画素を s 倍に拡大する。"""
    im = Image.open(path).convert("RGB").crop((0, 0, n, n))
    return im.resize((n * s, n * s), Image.Resampling.NEAREST)


def _patch(path, size=264):
    px = Image.open(path).convert("RGB").getpixel((128, 128))
    return Image.new("RGB", (size, size), px), px


def _light(px):
    return to_linear(np.array(px)).mean()


def stripes_figure():
    """白黒 1 画素の縞と、2 通りで 1/2 にした結果の色。"""
    a, pa = _patch(OUT / "stripes_pillow_bilinear.png")
    b, pb = _patch(OUT / "stripes_linear_bilinear.png")
    items = [
        (_zoom(OUT / "stripes.png"), "白黒の縞（拡大）", "光量の平均 50.0%"),
        (a, "sRGB 値で平均", f"値 {pa[0]}、光量 {_light(pa):.1%}"),
        (b, "光量で平均", f"値 {pb[0]}、光量 {_light(pb):.1%}"),
    ]
    _row(items, "stripes.webp", label_h=48, sub_h=44, fs=24)


def checker_figure():
    """赤と緑の市松模様と、2 通りで 1/2 にした結果の色。"""
    a, pa = _patch(OUT / "checker_pillow_bilinear.png")
    b, pb = _patch(OUT / "checker_linear_bilinear.png")
    items = [
        (_zoom(OUT / "checker.png"), "市松模様（拡大）", "(255, 0, 0) と (0, 255, 0)"),
        (a, "sRGB 値で平均", f"({pa[0]}, {pa[1]}, {pa[2]})"),
        (b, "光量で平均", f"({pb[0]}, {pb[1]}, {pb[2]})"),
    ]
    _row(items, "checker.webp", label_h=48, sub_h=44, fs=24)


def curve_figure():
    """sRGB の値と光量の対応。"""
    _style()
    v = np.arange(256)
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(v, to_linear(v), color=BLUE, lw=2, label="sRGB 値が表す光量")
    ax.plot([0, 255], [0, 1], color=SUB, lw=1, ls="--", label="値と光量が比例する場合")
    for code, color in ((128, RED), (188, OCHRE)):
        y = to_linear(code)
        ax.plot([code, code], [0, y], color=color, lw=1, ls=":")
        ax.plot([0, code], [y, y], color=color, lw=1, ls=":")
        ax.plot(code, y, "o", color=color)
        ax.annotate(f"値 {code} → 光量 {y:.1%}", (code, y), xytext=(-10, 10),
                    textcoords="offset points", ha="right", color=color)
    ax.set_xlim(0, 255)
    ax.set_ylim(0, 1)
    ax.set_xticks([0, 64, 128, 188, 255])
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("ファイルに入っている sRGB 値")
    ax.set_ylabel("光量（白を 100% とした線形値）")
    ax.grid(color=GRID, lw=0.6)
    ax.legend(loc="upper left", frameon=False)
    _save(fig, "curve.webp")


def ojo_figure():
    """光量で縮めた写真と、2 通りの差の地図。"""
    _style()
    a = np.asarray(Image.open(OUT / "ojo_srgb.png"), np.int16)
    b = np.asarray(Image.open(OUT / "ojo_linear.png"), np.int16)
    d = np.abs(b - a).max(axis=2)  # R・G・B のうち一番大きく違う色の差（本文の「差」と同じ）
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.5))
    axes[0].imshow(b.astype(np.uint8))
    axes[0].set_title("光量で 1/8 に縮小した写真", fontsize=10)
    im = axes[1].imshow(d, cmap="magma", vmin=0, vmax=25)
    axes[1].set_title("2 通りの差（sRGB 値、25 以上は同じ色）", fontsize=10)
    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(im, ax=axes[1], fraction=0.035, pad=0.02)
    _save(fig, "ojo_diff.webp")


def ojo_crop_figure():
    """2 通りで縮めた写真の、差が多い 120×80 画素を並べて 3 倍に拡大する。"""
    a = np.asarray(Image.open(OUT / "ojo_srgb.png"))
    b = np.asarray(Image.open(OUT / "ojo_linear.png"))
    d = np.abs(b.astype(np.int16) - a.astype(np.int16)).max(axis=2) >= 10
    win_h, win_w = 80, 120
    best, pos = -1, (0, 0)
    for y in range(0, d.shape[0] - win_h, 10):
        for x in range(0, d.shape[1] - win_w, 10):
            n = d[y:y + win_h, x:x + win_w].sum()
            if n > best:
                best, pos = n, (y, x)
    y, x = pos
    crops = [Image.fromarray(v[y:y + win_h, x:x + win_w]).resize((win_w * 3, win_h * 3), Image.Resampling.NEAREST)
             for v in (a, b)]
    _row([(crops[0], "sRGB 値のまま縮小した", ""), (crops[1], "光量に直して縮小した", "")],
         "ojo_crop.webp", label_h=44, fs=22)


def survey_figure():
    """52 枚の写真で、10 以上違う画素の割合。"""
    _style()
    with open(OUT / "survey.csv") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: float(r["over10"]))
    vals = [float(r["over10"]) * 100 for r in rows]
    colors = []
    for r in rows:
        if r["name"].startswith("Ojo_de_San_Pedro"):
            colors.append(RED)
        elif r["name"].startswith("Reformierte_Kirche"):
            colors.append(OCHRE)
        else:
            colors.append(BLUE)
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.bar(range(len(vals)), vals, color=colors, width=0.8)
    med = float(np.median(vals))
    ax.axhline(med, color=SUB, lw=1, ls="--")
    ax.text(1, med + 0.4, f"中央値 {med:.1f}%", color=SUB)
    i_ojo = next(i for i, r in enumerate(rows) if r["name"].startswith("Ojo_de_San_Pedro"))
    i_ch = next(i for i, r in enumerate(rows) if r["name"].startswith("Reformierte_Kirche"))
    ax.annotate("上の写真", (i_ojo, vals[i_ojo]), xytext=(-14, -4),
                textcoords="offset points", ha="right", color=RED)
    ax.annotate("教会", (i_ch, vals[i_ch]), xytext=(-8, 6),
                textcoords="offset points", ha="right", color=OCHRE)
    ax.set_xticks([])
    ax.set_xlabel(f"写真 {len(vals)} 枚（割合の小さい順）")
    ax.set_ylabel("値が 10 以上違う画素の割合（%）")
    ax.set_xlim(-1, len(vals))
    ax.grid(axis="y", color=GRID, lw=0.6)
    _save(fig, "survey.webp")


def precision_figure():
    """光量を 8 ビットで持つと、暗い側の階調が潰れる。"""
    _style()
    with open(OUT / "precision.csv") as f:
        rows = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(f)]
    v = np.array([r["srgb"] for r in rows])
    back8 = np.array([r["back8"] for r in rows])
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(9.6, 3.4), gridspec_kw={"width_ratios": [1, 1.25]})
    n = 64
    ax.plot(v[:n], v[:n], color=SUB, lw=1, ls="--", label="16 ビットで持った場合（元の値に戻る）")
    ax.step(v[:n], back8[:n], where="mid", color=RED, lw=1.6, label="8 ビットで持った場合")
    ax.set_xlim(0, n - 1)
    ax.set_ylim(0, n - 1)
    ax.set_xlabel("元の sRGB 値")
    ax.set_ylabel("光量を経て戻した値")
    ax.grid(color=GRID, lw=0.6)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.set_title("暗い側（0〜63）を拡大", fontsize=10)

    width = 512
    ramp = np.linspace(0, n - 1, width).round().astype(int)
    bars = np.vstack([np.tile(ramp, (40, 1)), np.full((8, width), -1), np.tile(back8[ramp], (40, 1))])
    img = np.where(bars < 0, 255, bars).astype(np.uint8)
    ax2.imshow(np.stack([img] * 3, axis=-1), aspect="auto", interpolation="nearest")
    ax2.set_yticks([20, 68])
    ax2.set_yticklabels(["元の画像", "8 ビットを経た画像"])
    ax2.set_xticks([0, width - 1])
    ax2.set_xticklabels(["値 0", f"値 {n - 1}"])
    ax2.set_title("値 0〜63 のグラデーション", fontsize=10)
    for s in ax2.spines.values():
        s.set_visible(False)
    _save(fig, "precision.webp")


def text_figure():
    """白地に黒・黒地に白の文字を 2 通りで 1/4 にした結果（左の 4 文字を 3 倍で表示）。"""
    box = (6, 2, 104, 38)
    items = []
    for color, ground in (("black", "白地に黒"), ("white", "黒地に白")):
        for tag, label in (("srgb", "sRGB 値で平均"), ("linear", "光量で平均")):
            im = Image.open(OUT / f"text_{color}_{tag}.png").crop(box)
            im = im.resize((im.width * 3, im.height * 3), Image.Resampling.NEAREST)
            items.append((im, f"{ground}・{label}", ""))
    _row(items[:2], "text_black.webp", label_h=44, fs=22)
    _row(items[2:], "text_white.webp", label_h=44, fs=22)
    rows = [Image.open(IMG / "text_black.webp"), Image.open(IMG / "text_white.webp")]
    canvas = Image.new("RGB", (rows[0].width, rows[0].height + rows[1].height + 12), "white")
    canvas.paste(rows[0], (0, 0))
    canvas.paste(rows[1], (0, rows[0].height + 12))
    canvas.save(IMG / "text.webp", "WEBP", lossless=True, method=6)
    (IMG / "text_black.webp").unlink()
    (IMG / "text_white.webp").unlink()
    print("text.webp", canvas.size)


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    stripes_figure()
    checker_figure()
    curve_figure()
    ojo_figure()
    ojo_crop_figure()
    survey_figure()
    precision_figure()
    text_figure()
