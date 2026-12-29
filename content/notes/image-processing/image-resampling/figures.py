"""Image Resampling のノートの図（WebP）を作る。

lab/output/ の結果（zoneplate.py・photo.py・attack.py・upscale.py・speed.py の出力）を読み、
画素を比べる図は等倍で表示する前提の大きさに並べる。weights_figure() と kernels_figure() は
lab/resample.py のカーネルをそのまま描く。sweep_animation() は lab と同じ方法で縮小率ごとに縮める。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/image-resampling/lab
    uv run python zoneplate.py && uv run python photo.py photos/church.jpg
    uv run python attack.py && uv run python upscale.py && uv run python speed.py
    uv run python ../figures.py
"""

import csv
import sys
import tempfile
from pathlib import Path

import cv2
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
import resample  # noqa: E402
import zoneplate  # noqa: E402

INK, SUB, GRID = "#1f1f1f", "#666666", "#d9d9d9"
BLUE, BLUE_PALE = "#4e79a7", "#cfe0ea"
RED, OCHRE, GREEN, PURPLE = "#e15759", "#d4a24c", "#59a14f", "#8e6c8a"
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


def _panels(items, cols, name, gap=12, label_h=26, fs=14, lossless=False, scale=1):
    """(画像, ラベル) を cols 列に並べる。画素を比べる図なので、画像は縮めず scale 倍（最近傍）で置く。"""
    ims = [im.resize((im.width * scale, im.height * scale), Image.Resampling.NEAREST) for im, _ in items]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    W = cols * w + (cols - 1) * gap
    H = rows * (h + label_h) + (rows - 1) * gap
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    for i, (im, (_, label)) in enumerate(zip(ims, items)):
        r, c = divmod(i, cols)
        x, y = c * (w + gap), r * (h + label_h + gap)
        d.text((x + w / 2, y + label_h / 2), label, font=font(fs), fill=INK, anchor="mm")
        canvas.paste(im.convert("RGB"), (x, y + label_h))
    if lossless:
        canvas.save(IMG / name, "WEBP", lossless=True, method=6)
    else:
        canvas.save(IMG / name, "WEBP", quality=92, method=6)
    print(name, canvas.size)


def attack_figure():
    """縮める前の画像と、OpenCV・Pillow で 1/8 にした結果を並べる（表示用に Pillow の LANCZOS で縮める）。"""
    full = Image.open(OUT / "attack_full.png")
    size = (500, 333)
    items = [
        (full.resize(size, Image.Resampling.LANCZOS), "入力の 6000×4000（表示用に縮小）"),
        (Image.open(OUT / "attack_opencv_linear.png").resize(size, Image.Resampling.LANCZOS), "OpenCV INTER_LINEAR で 1/8"),
        (Image.open(OUT / "attack_pillow_bilinear.png").resize(size, Image.Resampling.LANCZOS), "Pillow BILINEAR で 1/8"),
    ]
    _panels(items, 3, "attack.webp", gap=24, label_h=52, fs=26)


def attack_zoom_figure():
    """8×8 画素の区切りに線を引き、塗り替えた 2×2 画素を囲む。"""
    x0, y0, cw, ch = 2400, 1504, 24, 16
    s = 32
    tort = Image.open(LAB / "photos/tortoise.jpg").convert("RGB").crop((x0, y0, x0 + cw, y0 + ch))
    att = Image.open(OUT / "attack_full.png").crop((x0, y0, x0 + cw, y0 + ch))
    out = []
    for im, mark in ((tort, False), (att, True)):
        big = im.resize((cw * s, ch * s), Image.Resampling.NEAREST)
        d = ImageDraw.Draw(big)
        for gx in range(0, cw + 1, 8):
            d.line([(gx * s, 0), (gx * s, ch * s)], fill="white", width=3)
        for gy in range(0, ch + 1, 8):
            d.line([(0, gy * s), (cw * s, gy * s)], fill="white", width=3)
        if mark:
            for by in range(0, ch, 8):
                for bx in range(0, cw, 8):
                    d.rectangle([((bx + 3) * s, (by + 3) * s), ((bx + 5) * s - 1, (by + 5) * s - 1)],
                                outline=RED, width=4)
        out.append(big)
    _panels([(out[0], "元の亀の写真"), (out[1], "赤枠の 2×2 画素だけをフクロウの色にした後")], 2,
            "attack_zoom.webp", gap=32, label_h=56, fs=28)


def mapping_figure():
    """1/8 に縮める時の、出力画素と入力画素の位置の対応（横 1 行、番号は 0 から）。"""
    _style()
    fig, ax = plt.subplots(figsize=(8.4, 2.9))
    # 入力画素 16〜39
    for u in range(16, 40):
        fc = BLUE_PALE if 24 <= u <= 31 else "#f2f2f2"
        ec = RED if u in (27, 28) else SUB
        ax.add_patch(plt.Rectangle((u - 0.5, 0), 1, 1, fc=fc, ec=ec, lw=1.6 if u in (27, 28) else 0.6))
        if u % 2 == 0 or u in (27, 28):
            ax.text(u, -0.35, str(u), ha="center", va="center", fontsize=7.5, color=RED if u in (27, 28) else SUB)
    # 出力画素 2〜4（入力の 8 画素分の幅で描く）
    for v in (2, 3, 4):
        x0 = v * 8 - 0.5
        ax.add_patch(plt.Rectangle((x0, 2.2), 8, 1, fc="#fff4dc" if v == 3 else "#ffffff", ec=OCHRE, lw=1.4))
        ax.text(x0 + 4, 2.7, f"出力画素 {v}", ha="center", va="center", fontsize=9, color=INK)
        c = (v + 0.5) * 8 - 0.5
        ax.plot([c], [2.2], "v", color=INK, ms=5)
        if v == 3:
            ax.annotate("", (c, 1.05), (c, 2.15), arrowprops={"arrowstyle": "->", "color": INK, "lw": 1.2})
            ax.text(c + 0.4, 1.6, "中心は入力の座標で (3 + 0.5) × 8 − 0.5 = 27.5", fontsize=8.5, color=INK, va="center")
    ax.text(15.3, 0.5, "入力画素", ha="right", va="center", fontsize=9)
    ax.text(15.3, 2.7, "出力画素", ha="right", va="center", fontsize=9)
    ax.text(27.5, -0.85, "出力画素 3 が受け持つ 24〜31 の 8 画素（薄い青）。中心 27.5 に最も近い入力画素は、赤枠の 27 と 28",
            ha="center", va="center", fontsize=8.2, color=BLUE)
    ax.set_xlim(11.5, 40)
    ax.set_ylim(-1.1, 3.4)
    ax.axis("off")
    _save(fig, "mapping.webp")


def measure_region_figure():
    """偽の模様と、中心に残る縞を測る範囲。Pillow LANCZOS で 1/8 にした 256×256 に重ねる（2 倍で表示）。"""
    im = Image.open(OUT / "zp8_Pillow_LANCZOS.png").convert("RGB").resize((512, 512), Image.Resampling.NEAREST)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    c, k = 256, 2  # 中心と表示の倍率
    cut = 2048 / 16 / 8  # 出力の座標で、表せる縞の境目（入力の N/(2s) を s で割る）
    r_keep, r_in, r_out = 0.7 * cut * k, 1.3 * cut * k, 0.95 * 2048 / 2 / 8 * k
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out], fill=(225, 87, 89, 70))
    d.ellipse([c - r_in, c - r_in, c + r_in, c + r_in], fill=(0, 0, 0, 0))
    out = Image.alpha_composite(im.convert("RGBA"), ov)
    d = ImageDraw.Draw(out)
    d.ellipse([c - r_in, c - r_in, c + r_in, c + r_in], outline=(225, 87, 89, 255), width=2)
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out], outline=(225, 87, 89, 255), width=2)
    d.ellipse([c - r_keep, c - r_keep, c + r_keep, c + r_keep], outline=(78, 121, 167, 255), width=3)
    W = 512 + 300
    canvas = Image.new("RGB", (W, 512), "white")
    canvas.paste(out.convert("RGB"), (0, 0))
    dd = ImageDraw.Draw(canvas)
    # 中心を拡大した図を右上に置く
    z = out.convert("RGB").crop((c - 56, c - 56, c + 56, c + 56)).resize((240, 240), Image.Resampling.NEAREST)
    canvas.paste(z, (552, 30))
    dd.rectangle([552, 30, 792, 270], outline=SUB, width=1)
    dd.rectangle([c - 56, c - 56, c + 56, c + 56], outline=SUB, width=1)
    dd.text((672, 15), "中心の拡大", font=font(13), fill=SUB, anchor="mm")
    dd.rectangle([530, 300, 546, 316], fill=BLUE)
    dd.text((556, 308), "中心に残る縞を計測する円の内側", font=font(14), fill=INK, anchor="lm")
    dd.text((556, 330), "（出力でも表せる細かさ）", font=font(12), fill=SUB, anchor="lm")
    dd.rectangle([530, 362, 546, 378], fill=RED)
    dd.text((556, 370), "偽の模様を計測する赤い輪", font=font(14), fill=INK, anchor="lm")
    dd.text((556, 392), "（出力では表せない細かさの縞。", font=font(12), fill=SUB, anchor="lm")
    dd.text((556, 410), "残った濃淡の標準偏差を計測する）", font=font(12), fill=SUB, anchor="lm")
    dd.text((530, 450), "境目の付近と四隅は計測しない", font=font(13), fill=SUB, anchor="lm")
    canvas.save(IMG / "measure_region.webp", "WEBP", lossless=True, method=6)
    print("measure_region.webp", canvas.size)


def attack_window_figure():
    """出力画素 1 つを作るのに読む範囲。OpenCV の INTER_LINEAR は 2×2、広げたバイリニアは 16×16。"""
    s = 22
    n = 24  # 入力の 24×24 画素（8×8 のブロックが 3×3 個）
    W = n * s
    canvas = Image.new("RGB", (W * 2 + 40, W + 60), "white")
    d = ImageDraw.Draw(canvas)
    for i, (label, x0, y0, w) in enumerate((("OpenCV INTER_LINEAR が読む 4 画素", 11, 11, 2),
                                            ("Pillow BILINEAR が読む 16×16 画素", 4, 4, 16))):
        ox = i * (W + 40)
        d.text((ox + W / 2, 22), label, font=font(17), fill=INK, anchor="mm")
        for y in range(n):
            for x in range(n):
                painted = (x % 8 in (3, 4)) and (y % 8 in (3, 4))
                inside = x0 <= x < x0 + w and y0 <= y < y0 + w
                fc = "#7a8ea3" if painted else ("#e8dccb" if inside else "#f4f1ec")
                d.rectangle([ox + x * s, 50 + y * s, ox + (x + 1) * s - 1, 50 + (y + 1) * s - 1], fill=fc, outline="#ffffff")
        for g in range(0, n + 1, 8):
            d.line([(ox + g * s, 50), (ox + g * s, 50 + W)], fill=SUB, width=2)
            d.line([(ox, 50 + g * s), (ox + W, 50 + g * s)], fill=SUB, width=2)
        d.rectangle([ox + x0 * s, 50 + y0 * s, ox + (x0 + w) * s, 50 + (y0 + w) * s], outline=RED, width=4)
    canvas.save(IMG / "attack_window.webp", "WEBP", lossless=True, method=6)
    print("attack_window.webp", canvas.size)


def mipmap_figure():
    """ミップマップ: 前もって 1/2・1/4・1/8 に平均して縮めた画像を用意し、描く大きさに近い段から読む。"""
    src = Image.open(LAB / "photos/church.jpg").convert("RGB")
    base = src.resize((320, 214), Image.Resampling.BOX)
    k = 2  # 2 倍で描いて縮める
    W, H = 960 * k, 300 * k
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    x, bottom = 20 * k, 262 * k
    centers = []
    for i, label in enumerate(("原寸", "1/2", "1/4", "1/8")):
        w, h = 320 >> i, 214 >> i
        im = base.resize((w, h), Image.Resampling.BOX).resize((w * k, h * k), Image.Resampling.NEAREST)
        canvas.paste(im, (x, bottom - h * k))
        d.rectangle([x, bottom - h * k, x + w * k, bottom], outline=SUB, width=k)
        d.text((x + w * k / 2, bottom + 14 * k), f"{label}（{w}×{h}）", font=font(13 * k), fill=INK, anchor="mm")
        centers.append((x, w, h))
        x += w * k + 46 * k
    # 描く大きさ（1/4 と 1/8 の間）
    tw, th = 56, 37
    tx = x + 70 * k
    d.rectangle([tx, bottom - th * k, tx + tw * k, bottom], outline=RED, width=3 * k)
    d.text((tx + tw * k / 2, bottom + 14 * k), f"描く大きさ（{tw}×{th}）", font=font(13 * k), fill=RED, anchor="mm")
    x4, w4, h4 = centers[2]
    x8, w8, h8 = centers[3]
    for (xx, ww, hh) in ((x4, w4, h4), (x8, w8, h8)):
        d.line([(xx + ww * k / 2, bottom - hh * k - 6 * k), (xx + ww * k / 2, 40 * k), (tx + tw * k / 2, 40 * k), (tx + tw * k / 2, bottom - th * k - 6 * k)], fill=RED, width=2 * k)
    d.polygon([(tx + tw * k / 2 - 6 * k, bottom - th * k - 14 * k), (tx + tw * k / 2 + 6 * k, bottom - th * k - 14 * k), (tx + tw * k / 2, bottom - th * k - 4 * k)], fill=RED)
    d.text((tx + tw * k / 2 + 10 * k, 24 * k), "各段をバイリニアで補間し、2 段の結果を混ぜる", font=font(13 * k), fill=RED, anchor="rm")
    d.text((20 * k, 24 * k), "前もって平均して縮小しておく", font=font(13 * k), fill=SUB, anchor="lm")
    canvas = canvas.resize((W // k, H // k), Image.Resampling.LANCZOS)
    canvas.save(IMG / "mipmap.webp", "WEBP", quality=90, method=6)
    print("mipmap.webp", canvas.size)


def weights_figure():
    """1/8 に縮める時、出力の 1 画素がどの入力の画素をどの重みで混ぜるか。"""
    cases = [("nearest", False, "ニアレストネイバー（本記事の numpy の実装）"),
             ("bilinear", False, "バイリニア（カーネルを広げない）"),
             ("bilinear", True, "バイリニア（縮小率に合わせて 8 倍に広げる）"),
             ("lanczos3", True, "Lanczos3（縮小率に合わせて 8 倍に広げる）")]
    src, dst, v = 64, 8, 3
    center = (v + 0.5) * src / dst - 0.5
    _style()
    fig, axes = plt.subplots(4, 1, figsize=(8.2, 6.4), sharex=True)
    for ax, (k, widen, title) in zip(axes, cases):
        w = resample.weights(src, dst, k, widen)[v]
        idx = np.arange(src)
        ax.axvspan(8 * v - 0.5, 8 * v + 7.5, color=BLUE_PALE, alpha=0.6, lw=0)
        ax.bar(idx, np.where(w > 0, w, 0), color=BLUE, width=0.8)
        ax.bar(idx, np.where(w < 0, w, 0), color=RED, width=0.8)
        ax.axhline(0, color=SUB, lw=0.8)
        ax.axvline(center, color=INK, lw=0.9, ls="--")
        n = int(np.count_nonzero(np.abs(w) > 1e-12))
        ax.set_title(f"{title}: {n} 画素を混ぜる", loc="left", fontsize=10)
        ax.set_ylabel("重み")
        ax.set_xlim(-0.5, 55.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].annotate("出力の画素の中心（入力の 27.5 の位置）", (center, 0.85), (center + 2, 0.85),
                     fontsize=8.5, color=INK, va="center")
    axes[0].annotate("この出力画素が受け持つ 8 画素", (8 * v - 0.5, 0.5), (8 * v - 2, 0.5), fontsize=8.5,
                     color=BLUE, ha="right", va="center", arrowprops={"arrowstyle": "->", "color": BLUE})
    axes[-1].set_xlabel("入力の画素の番号（横 1 行）")
    _save(fig, "weights.webp")


def kernels_figure():
    """4 つのカーネルの形。横軸は入力の画素の間隔で測った距離。"""
    def cubic(x, a=-0.5):
        x = abs(x)
        if x < 1:
            return (a + 2) * x**3 - (a + 3) * x**2 + 1
        if x < 2:
            return a * x**3 - 5 * a * x**2 + 8 * a * x - 4 * a
        return 0.0

    ks = [("ニアレストネイバー（幅 0.5）", resample.box), ("バイリニア（幅 1）", resample.linear),
          ("バイキュービック（幅 2、a=-0.5）", cubic), ("Lanczos3（幅 3）", resample.lanczos3)]
    xs = np.linspace(-3.5, 3.5, 1401)
    _style()
    fig, axes = plt.subplots(1, 4, figsize=(9.2, 2.5), sharey=True)
    for ax, (title, f) in zip(axes, ks):
        ys = np.array([f(x) for x in xs])
        ax.fill_between(xs, ys, 0, where=ys >= 0, color=BLUE_PALE)
        ax.fill_between(xs, ys, 0, where=ys < 0, color="#f4c7c3")
        ax.plot(xs, ys, color=BLUE, lw=1.6)
        ax.axhline(0, color=SUB, lw=0.8)
        ax.set_title(title, fontsize=9.5)
        ax.set_xticks([-3, -2, -1, 0, 1, 2, 3])
        ax.set_ylim(-0.25, 1.1)
        ax.set_xlabel("距離（画素）", fontsize=8.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].set_ylabel("重み")
    _save(fig, "kernels.webp")


def alias_figure():
    """細かい波を、出力の画素の間隔で拾うと、ゆっくりした別の波に見える。"""
    _style()
    fig, ax = plt.subplots(figsize=(8.2, 2.6))
    f = 0.875  # 出力の 1 画素あたり 0.875 周期（表せるのは 0.5 周期まで）
    xs = np.linspace(0, 16, 2000)
    ax.plot(xs, np.cos(2 * np.pi * f * xs), color="#b0b0b0", lw=1.0, label="入力の細かい縞（1 画素あたり 0.875 周期）")
    n = np.arange(0, 17)
    ax.plot(xs, np.cos(2 * np.pi * (1 - f) * xs), color=RED, lw=1.6, ls="--",
            label="拾った値をつなぐと見える縞（1 画素あたり 0.125 周期）")
    ax.plot(n, np.cos(2 * np.pi * f * n), "o", color=INK, ms=5, label="出力の画素の位置で拾った値")
    ax.set_xlabel("出力の画素の位置")
    ax.set_yticks([-1, 0, 1], ["暗", "", "明"])
    ax.set_xlim(-0.3, 16.3)
    ax.set_ylim(-1.25, 1.9)
    ax.legend(loc="upper center", ncol=3, fontsize=7.6, frameon=False)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    _save(fig, "alias.webp")


def zoneplate_figure():
    vals = {r[0]: float(r[1]) for r in csv.reader(open(OUT / "zoneplate_8.csv")) if r[0] != "方法"}
    names = ["OpenCV INTER_LINEAR", "OpenCV INTER_CUBIC", "OpenCV INTER_LANCZOS4",
             "OpenCV INTER_AREA", "Pillow BILINEAR", "Pillow LANCZOS"]
    items = [(Image.open(OUT / f"zp8_{n.replace(' ', '_')}.png"), f"{n}（{vals[n]:.3f}）") for n in names]
    _panels(items, 3, "zoneplate.webp", lossless=True, fs=13)


def zoneplate_source_figure():
    """入力のゾーンプレートの左上 1/4 を、等倍で切り出す（外側ほど縞が細かい）。"""
    zp = Image.open(OUT / "zoneplate.png")
    crop = zp.crop((1024 - 780, 1024 - 260, 1024, 1024))
    crop.save(IMG / "zoneplate_source.webp", "WEBP", lossless=True, method=6)
    print("zoneplate_source.webp", crop.size)


def sweep_figure():
    rows = list(csv.reader(open(OUT / "sweep.csv")))
    head, data = rows[0], np.array(rows[1:], dtype=float)
    r = data[:, 0]
    col = {h: data[:, i] for i, h in enumerate(head)}
    lines = [("自作 nearest", "ニアレストネイバー（numpy）", SUB, "-"),
             ("OpenCV INTER_LINEAR", "OpenCV INTER_LINEAR（広げない）", RED, "-"),
             ("OpenCV INTER_AREA", "OpenCV INTER_AREA（面積の平均）", OCHRE, "-"),
             ("Pillow BILINEAR", "Pillow BILINEAR（広げる）", BLUE, "-"),
             ("自作 lanczos3（広げる）", "Lanczos3（numpy、広げる）", GREEN, "--")]
    _style()
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    for key, label, color, ls in lines:
        ax.plot(r, col[key], color=color, ls=ls, lw=1.8, label=label)
    ax.set_xlabel("縮小率（入力の幅 ÷ 出力の幅）")
    ax.set_ylabel("偽の模様（灰色であるべき所の濃淡）")
    ax.set_ylim(0, 0.4)
    ax.set_xlim(1.5, 10)
    ax.grid(color=GRID, lw=0.6)
    ax.legend(fontsize=8, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    _save(fig, "sweep.webp")


def church_figure():
    box = (255, 205, 375, 295)
    items = [(Image.open(OUT / f"church8_{n}.png").crop(box), label) for n, label in
             (("opencv_linear", "OpenCV INTER_LINEAR"), ("pillow_lanczos", "Pillow LANCZOS"))]
    _panels(items, 2, "church.webp", scale=3, gap=16, fs=14, lossless=True)


def upscale_figure():
    names = ["NEAREST", "BILINEAR", "BICUBIC", "LANCZOS"]
    items = [(Image.open(OUT / f"up8_{n}.png").crop((49, 141, 241, 285)), f"Pillow {n}") for n in names]
    _panels(items, 2, "upscale.webp", gap=12, fs=14, scale=2, lossless=True)


def step_figure():
    _style()
    fig, ax = plt.subplots(figsize=(8.2, 3.0))
    styles = {"NEAREST": (SUB, "-"), "BILINEAR": (BLUE, "-"), "BICUBIC": (OCHRE, "-"), "LANCZOS": (RED, "-")}
    for name, (color, ls) in styles.items():
        row = np.loadtxt(OUT / f"step_{name}.txt")
        x = (np.arange(len(row)) + 0.5) / 8 - 0.5  # 入力の画素の座標に戻す
        ax.plot(x, row, color=color, ls=ls, lw=1.6, label=f"Pillow {name}（最小 {int(row.min())}、最大 {int(row.max())}）")
    ax.axhline(64, color=GRID, lw=0.8)
    ax.axhline(192, color=GRID, lw=0.8)
    ax.set_xlim(3.5, 11.5)
    ax.set_xlabel("入力の画素の位置（7 と 8 の間が段差）")
    ax.set_ylabel("明るさ（0〜255）")
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    _save(fig, "step.webp")


def speed_figure():
    fake = {r[0]: float(r[1]) for r in csv.reader(open(OUT / "zoneplate_8.csv")) if r[0] != "方法"}
    lines = (OUT / "speed.txt").read_text().splitlines()[2:]
    ms = {ln.rsplit(",", 1)[0]: float(ln.rsplit(",", 1)[1]) for ln in lines}
    _style()
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    offsets = {"Pillow NEAREST": (8, -10), "OpenCV INTER_NEAREST": (8, 4), "OpenCV INTER_LINEAR": (8, 0),
               "OpenCV INTER_CUBIC": (8, 0), "OpenCV INTER_LANCZOS4": (8, 0), "OpenCV INTER_AREA": (8, 2),
               "Pillow BILINEAR": (-8, 0), "Pillow BICUBIC": (8, 4), "Pillow LANCZOS": (8, -8),
               "Pillow LANCZOS（reducing_gap=2）": (-8, 0)}
    for name, t in ms.items():
        color = BLUE if name.startswith("Pillow") else OCHRE
        ax.scatter(t, fake[name], color=color, s=36, zorder=3)
        dx, dy = offsets[name]
        ax.annotate(name, (t, fake[name]), xytext=(dx, dy), textcoords="offset points", fontsize=7.6,
                    ha="right" if dx < 0 else "left", va="center", color=INK)
    ax.set_yscale("log")
    ax.set_xscale("log")
    ax.set_xlabel("1/8 に縮小する時間（ミリ秒、対数目盛り。5017×3345 の写真、1 スレッド）")
    ax.set_ylabel("偽の模様（ゾーンプレート、対数目盛り）")
    ax.set_xlim(0.08, 600)
    ax.set_ylim(0.004, 0.6)
    ax.grid(color=GRID, lw=0.6)
    ax.scatter([], [], color=BLUE, label="Pillow")
    ax.scatter([], [], color=OCHRE, label="OpenCV")
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    _save(fig, "speed.webp")


def sweep_animation():
    """ゾーンプレート（600×600）を、縮小率 2 から 8 まで 0.5 ずつ変えて縮める。1 コマ 0.6 秒ずつ表示。"""
    n = 600
    zp = (zoneplate.zone_plate(n) * 255).round().astype(np.uint8)
    pil = Image.fromarray(zp)
    box, gap, top, bottom = 300, 24, 84, 40
    W, H = box * 2 + gap, top + box + bottom
    frames, durs = [], []
    ratios = np.arange(2.0, 8.01, 0.5)
    for r in ratios:
        m = int(round(n / r))
        a = Image.fromarray(cv2.resize(zp, (m, m), interpolation=cv2.INTER_LINEAR))
        b = pil.resize((m, m), Image.Resampling.BILINEAR)
        fr = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(fr)
        d.text((W / 2, 18), f"縮小率 {n / m:.2f}（{n}×{n} → {m}×{m}）", font=font(18), fill=INK, anchor="mm")
        # 縮小率の帯
        x0, x1, y = 90, W - 90, 46
        d.rectangle([x0, y - 4, x1, y + 4], fill="#e6e6e6")
        p = x0 + (x1 - x0) * (r - 2) / 6
        d.rectangle([x0, y - 4, p, y + 4], fill=BLUE)
        d.text((x0 - 8, y), "2", font=font(13), fill=SUB, anchor="rm")
        d.text((x1 + 8, y), "8", font=font(13), fill=SUB, anchor="lm")
        for i, (im, label) in enumerate(((a, "OpenCV INTER_LINEAR"), (b, "Pillow BILINEAR"))):
            bx = i * (box + gap)
            d.text((bx + box / 2, top - 12), label, font=font(15), fill=INK, anchor="mm")
            d.rectangle([bx, top, bx + box - 1, top + box - 1], outline=GRID)
            fr.paste(im.convert("RGB"), (bx + (box - m) // 2, top + (box - m) // 2))
        d.text((W / 2, H - 18), "縮小率を 0.6 秒ずつ 0.5 刻みで変える（最後で 3 秒止まる）", font=font(13), fill=SUB, anchor="mm")
        frames.append(fr)
        durs.append(600)
    durs[-1] = 3000
    frames[0].save(IMG / "sweep_animation.webp", "WEBP", save_all=True, append_images=frames[1:],
                   duration=durs, loop=0, quality=85, method=6)
    print("sweep_animation.webp", (W, H), sum(durs) / 1000, "秒", (IMG / "sweep_animation.webp").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    attack_figure()
    attack_zoom_figure()
    mapping_figure()
    measure_region_figure()
    attack_window_figure()
    mipmap_figure()
    weights_figure()
    kernels_figure()
    alias_figure()
    zoneplate_source_figure()
    zoneplate_figure()
    sweep_figure()
    sweep_animation()
    church_figure()
    upscale_figure()
    step_figure()
    speed_figure()
