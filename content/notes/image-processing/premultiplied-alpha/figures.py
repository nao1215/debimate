"""Premultiplied Alpha のノートの図（WebP）を作る。

lab/photos/ の写真と lab/output/ の結果（fringe.py・precision.py・browser.py の出力）を読む。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/premultiplied-alpha/lab
    uv run python fringe.py > output/fringe.txt
    uv run python precision.py > output/precision.txt
    uv run python browser.py > output/browser.txt
    uv run python ../figures.py
"""

import io
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from scipy import ndimage  # noqa: E402

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab"
OUT = LAB / "output"
IMG = HERE / "images"
sys.path.insert(0, str(LAB))
from common import NAMES, bleed, composite, de00, fill_transparent, load  # noqa: E402
from fringe import premultiplied, straight  # noqa: E402

INK, SUB, LINE = "#1f1f1f", "#666666", "#c8c8c8"
BLUE, RED, OCHRE, GREEN, GRAYC = "#2f5f8f", "#c0392b", "#b7791f", "#3d7a4f", "#8a8a8a"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
S = 2  # 2 倍で描いて縮める
DARK = (24, 30, 48)
LABEL = {
    "dahlia": "ダリア",
    "bouquet": "花束",
    "cactus": "サボテンの花",
    "cake": "ケーキ",
    "raspberry": "ラズベリー",
    "sunflower": "ヒマワリ",
}


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else CJK, size * S)


def save(canvas, name):
    w, h = canvas.size
    canvas.resize((w // S, h // S), Image.Resampling.LANCZOS).save(IMG / name, "WEBP", quality=90, method=6)
    print(name, (w // S, h // S))


def save_plot(fig, name):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor="#ffffff", bbox_inches="tight")
    plt.close(fig)
    Image.open(buf).convert("RGB").save(IMG / name, "WEBP", quality=90, method=6)
    print(name)


def ctext(d, x, y, s, f, fill=INK):
    w = d.textlength(s, font=f)
    d.text((x - w / 2, y), s, font=f, fill=fill)


def to8(rgb01):
    return (np.clip(rgb01, 0, 1) * 255 + 0.5).astype(np.uint8)


def worst_window(a, b, win):
    """2 枚の差が最も大きい窓の左上（端は避ける）。"""
    d = de00(a, b)
    sm = ndimage.uniform_filter(d, size=win)
    h, w = d.shape
    sm[: win[0] // 2] = 0
    sm[h - win[0] // 2 :] = 0
    sm[:, : win[1] // 2] = 0
    sm[:, w - win[1] // 2 :] = 0
    y, x = np.unravel_index(np.argmax(sm), sm.shape)
    return y - win[0] // 2, x - win[1] // 2


def zoom_row(panels, titles, notes, name, zoom=5, gap=16):
    """同じ大きさの画像を横に並べ、上に見出しを付ける。"""
    h, w, _ = panels[0].shape
    pw, ph = w * zoom * S // 2, h * zoom * S // 2
    pad, head = 16 * S, 64 * S
    cw = pad * 2 + pw * len(panels) + gap * S * (len(panels) - 1)
    canvas = Image.new("RGB", (cw, head + ph + pad), "white")
    d = ImageDraw.Draw(canvas)
    for i, (p, t, n) in enumerate(zip(panels, titles, notes)):
        x = pad + i * (pw + gap * S)
        canvas.paste(Image.fromarray(p).resize((pw, ph), Image.Resampling.NEAREST), (x, head))
        ctext(d, x + pw / 2, 6 * S, t, font(19))
        ctext(d, x + pw / 2, 34 * S, n, font(15), SUB)
    save(canvas, name)


def cover():
    src = load("bouquet")
    cs, cp = composite(straight(src), DARK), composite(premultiplied(src), DARK)
    win = (60, 90)
    y0, x0 = worst_window(cs, cp, win)
    crop = lambda c: to8(c[y0 : y0 + win[0], x0 : x0 + win[1]])  # noqa: E731
    zoom_row(
        [crop(cs), crop(cp)],
        ["RGB をそのまま平均して縮小", "RGB に α を掛けてから縮小"],
        ["縁に明るい灰色の線が出る", "縁に線が出ない"],
        "cover.webp",
        zoom=8,
    )


def hidden():
    """6 枚の写真を、背景に重ねた見た目と、α を捨てた RGB の 2 段で並べる。"""
    tw = 220 * S
    pad, head, gap = 14 * S, 48 * S, 10 * S
    names = list(NAMES)
    tiles = []
    for n in names:
        im = Image.open(LAB / "photos" / NAMES[n]).convert("RGBA")
        im.thumbnail((tw, tw), Image.Resampling.NEAREST)  # NEAREST で透明な画素の RGB をそのまま残す
        tiles.append(np.asarray(im))
    rowh = tw
    labw = 150 * S
    cw = labw + pad + len(names) * (tw + gap)
    canvas = Image.new("RGB", (cw, head + rowh * 2 + gap + 56 * S), "white")
    d = ImageDraw.Draw(canvas)
    for i, (n, t) in enumerate(zip(names, tiles)):
        x = labw + pad + i * (tw + gap)
        h, w, _ = t.shape
        ox, oy = x + (tw - w) // 2, head + (rowh - h) // 2
        # 1 段目: 市松模様に重ねた見た目
        yy, xx = np.mgrid[0:h, 0:w]
        checker = np.where(((yy // (12 * S)) + (xx // (12 * S))) % 2 == 0, 235, 205)[..., None].repeat(3, 2)
        a = t[..., 3:4] / 255
        shown = (a * t[..., :3] + (1 - a) * checker).astype(np.uint8)
        canvas.paste(Image.fromarray(shown), (ox, oy))
        # 2 段目: α を捨てた RGB
        canvas.paste(Image.fromarray(np.ascontiguousarray(t[..., :3])), (ox, oy + rowh + gap))
        ctext(d, x + tw / 2, 2 * S, LABEL[n], font(26))
    d.text((pad, head + rowh / 2 - 30 * S), "見た目", font=font(26), fill=INK)
    d.text((pad, head + rowh / 2 + 6 * S), "市松模様が透明", font=font(18), fill=SUB)
    d.text((pad, head + rowh + gap + rowh / 2 - 30 * S), "α を捨てた", font=font(26), fill=INK)
    d.text((pad, head + rowh + gap + rowh / 2 + 6 * S), "R・G・B", font=font(26), fill=INK)
    # 下の注記: 透明な画素の RGB
    desc = {
        "dahlia": "透明部分は黒 (0,0,0)",
        "bouquet": "元の背景の白",
        "cactus": "元の背景が残る",
        "cake": "元の背景が残る",
        "raspberry": "透明部分は白 (255,255,255)",
        "sunflower": "元の背景が残る",
    }
    for i, n in enumerate(names):
        x = labw + pad + i * (tw + gap)
        ctext(d, x + tw / 2, head + rowh * 2 + gap + 10 * S, desc[n], font(22), SUB)
    save(canvas, "hidden.webp")


def swatch_box(d, x, y, size, rgb, alpha, back=(128, 128, 128)):
    """背景（灰色）に重ねた色の四角。"""
    c = tuple(int(round(alpha * v + (1 - alpha) * b)) for v, b in zip(rgb, back))
    d.rectangle([x, y, x + size, y + size], fill=c, outline=LINE, width=S)


def average():
    """2 つの画素の平均を、ストレートアルファと乗算済みアルファで比べる図。"""
    W, H = 900 * S, 470 * S
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    sz = 70 * S
    rows = [
        (
            "ストレートアルファのまま平均",
            [((220, 40, 40), 1.0, "(220, 40, 40)", "α 1"), ((255, 255, 255), 0.0, "(255, 255, 255)", "α 0")],
            ((238, 148, 148), 0.5, "(238, 148, 148)", "α 0.5"),
            "透明な画素の白が混ざる",
            RED,
        ),
        (
            "RGB に α を掛けてから平均",
            [((220, 40, 40), 1.0, "(220, 40, 40)", "α 1"), ((0, 0, 0), 0.0, "(0, 0, 0)", "α 0")],
            ((110, 20, 20), 0.5, "(110, 20, 20)", "α 0.5"),
            "α で割ると (220, 40, 40)",
            BLUE,
        ),
    ]
    y = 30 * S
    for title, pair, avg, note, color in rows:
        d.text((30 * S, y), title, font=font(19), fill=color)
        yy = y + 44 * S
        xs = [40 * S, 270 * S]
        for (rgb, a, lab, al), x in zip(pair, xs):
            show = rgb if title.startswith("スト") else (pair[0][0] if a > 0 else (255, 255, 255))
            swatch_box(d, x, yy, sz, show, a)
            d.text((x + sz + 12 * S, yy + 4 * S), lab, font=font(14, mono=True), fill=INK)
            d.text((x + sz + 12 * S, yy + 30 * S), al, font=font(14), fill=SUB)
        ctext(d, 248 * S, yy + 20 * S, "+", font(26))
        d.text((480 * S, yy + 18 * S), "→ 平均", font=font(18), fill=INK)
        x = 580 * S
        if title.startswith("スト"):
            swatch_box(d, x, yy, sz, avg[0], avg[1])
        else:
            swatch_box(d, x, yy, sz, (220, 40, 40), 0.5)
        d.text((x + sz + 12 * S, yy + 4 * S), avg[2], font=font(14, mono=True), fill=INK)
        d.text((x + sz + 12 * S, yy + 30 * S), avg[3], font=font(14), fill=SUB)
        d.text((580 * S, yy + sz + 12 * S), note, font=font(15), fill=color)
        y += 210 * S
    d.text((30 * S, H - 30 * S), "四角は灰色 (128, 128, 128) の背景に重ねた見た目。乗算済みの行の数値は α を掛けた後の値", font=font(13), fill=SUB)
    save(canvas, "average.webp")


def fringe_plot():
    rows = [l.split("\t") for l in (OUT / "fringe.txt").read_text().splitlines()[2:]]
    names = [r[0] for r in rows]
    variants = ["元のまま", "黒", "白", "近い画素の色"]
    colors = [GRAYC, INK, OCHRE, GREEN]
    vals = np.array([[float(c.split("/")[0]) for c in r[1:5]] for r in rows])
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    x = np.arange(len(names))
    bw = 0.2
    for i, (v, c) in enumerate(zip(variants, colors)):
        ax.bar(x + (i - 1.5) * bw, vals[:, i], bw, color=c, label=f"透明な画素の RGB: {v}")
    ax.text(len(names) - 0.5, 5.4, "RGB に α を掛けてから縮小すると\nどの RGB でも 0", color=BLUE, ha="right", fontsize=8.5)
    ax.set_xticks(x, [LABEL[n] for n in names])
    ax.set_ylabel("乗算済みで縮小した結果との ΔE00（平均）")
    ax.set_ylim(0, max(10, vals.max() * 1.15))
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    save_plot(fig, "fringe.webp")


def edges():
    """花束で、透明な画素を黒にした入力と、近い画素の色で埋めた入力を白い背景で比べる。"""
    src = load("bouquet")
    black = fill_transparent(src, (0, 0, 0))
    bg = (255, 255, 255)
    a = composite(straight(black), bg)
    b = composite(straight(bleed(src)), bg)
    c = composite(premultiplied(src), bg)
    win = (60, 90)
    y0, x0 = worst_window(a, b, win)  # 黒と近い画素の色の差が大きい部分
    crop = lambda v: to8(v[y0 : y0 + win[0], x0 : x0 + win[1]])  # noqa: E731
    zoom_row(
        [crop(a), crop(b), crop(c)],
        ["透明な画素を黒にした", "透明な画素を近い画素の色で埋めた", "RGB に α を掛けてから縮小"],
        ["そのまま縮小", "そのまま縮小", "透明な画素の RGB によらない"],
        "edges.webp",
        zoom=7,
    )


def precision_plot():
    lines = (OUT / "precision.txt").read_text().split("\n\n")[1].splitlines()[1:]
    alpha = np.array([int(l.split("\t")[0]) for l in lines])
    kinds = np.array([int(l.split("\t")[1]) for l in lines])
    canvas_pts = []
    sec = (OUT / "browser.txt").read_text().split("2. ")[1].splitlines()[2:]
    for l in sec:
        c = l.split("\t")
        if len(c) >= 2 and c[0].isdigit():
            canvas_pts.append((int(c[0]), int(c[1])))
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.plot(alpha, kinds, color=BLUE, lw=2, label="8 ビットの乗算済みに直して戻した時の計算")
    cx, cy = zip(*canvas_pts)
    ax.scatter(cx, cy, color=RED, zorder=3, s=26, label="Chrome の Canvas に書き込んで取り出した値")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    ticks = [1, 2, 4, 8, 16, 32, 64, 128, 255]
    ax.set_xticks(ticks, [str(t) for t in ticks])
    ax.set_yticks([2, 4, 8, 16, 32, 64, 128, 256], ["2", "4", "8", "16", "32", "64", "128", "256"])
    ax.set_xlabel("α（8 ビットの値、0〜255）")
    ax.set_ylabel("R で残る値の種類（元は 256）")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    save_plot(fig, "precision.webp")


def profile():
    """ダリアと花束で、透明な部分から花の内側へ向かう 1 列の α を並べる。"""
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    for name, color in (("dahlia", BLUE), ("bouquet", RED)):
        a = load(name)[..., 3].astype(int)
        h, w = a.shape
        row = a[h // 2]
        start = int(np.argmax(row > 0))  # 左から見て最初に α > 0 になる画素
        seg = row[start - 5 : start + 40]
        ax.plot(np.arange(-5, 40), seg, color=color, lw=2, drawstyle="steps-mid", label=LABEL[name])
    ax.axvspan(-5, -0.5, color="#eeeeee")
    ax.text(-4.5, 236, "α が 0", color=SUB, fontsize=9)
    ax.axhline(128, color=LINE, lw=1, ls="--")
    ax.set_xlabel("最初に α > 0 になる画素からの距離（縮小する前の画素）")
    ax.set_ylabel("α（8 ビットの値、0〜255）")
    ax.set_ylim(0, 262)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    save_plot(fig, "profile.webp")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    targets = sys.argv[1:] or ["cover", "hidden", "average", "fringe_plot", "edges", "precision_plot", "profile"]
    for t in targets:
        globals()[t]()
