"""Image Upscaling のノートの図を作る。

lab/ で prepare.py・upscale.py・metrics.py を実行した後に、lab の環境で動かす。
  cd lab && uv run python ../figures.py
images/ に WebP を書き出す。
"""
import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
LAB = HERE / "lab"
WORK = LAB / "work"
OUT = HERE / "images"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

font_manager.fontManager.addfont(CJK)
plt.rcParams["font.family"] = "Noto Sans CJK JP"
plt.rcParams["font.size"] = 11

LABEL = {
    "gt": "元画像",
    "lr": "JPEG にした入力（1/4）",
    "bicubic": "バイキュービック",
    "lanczos": "Lanczos",
    "swinir": "SwinIR（classical）",
    "realesrnet": "Real-ESRNet",
    "realesrgan": "Real-ESRGAN",
    "swinir_gan": "SwinIR（GAN）",
}
INK = "#1f1f1f"
SUB = "#666666"


def save_webp(img, name):
    img.save(OUT / name, "WEBP", quality=90, method=6)


def save_fig(fig, name):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor="#ffffff", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    save_webp(Image.open(buf).convert("RGB"), name)


def src(name, method, cond="clean"):
    if method == "gt":
        p = WORK / "gt" / f"{name}.png"
    elif method == "lr":
        im = Image.open(WORK / "lr" / cond / f"{name}.png").convert("RGB")
        return im.resize((im.width * 4, im.height * 4), Image.Resampling.NEAREST)
    else:
        p = WORK / "sr" / cond / method / f"{name}.png"
    return Image.open(p).convert("RGB")


def font(size):
    return ImageFont.truetype(CJK, size)


def grid(rows, methods, zoom, label_w=0, row_labels=None, gap=12, label_h=44, top_labels=True):
    """rows: [(画像の名前, 切り出す箱, 条件)]。列は methods、行ごとに同じ範囲を並べる。"""
    cells = []
    for name, box, cond in rows:
        cells.append([src(name, m, cond).crop(box) for m in methods])
    w = max(c.width for r in cells for c in r) * zoom
    hs = [r[0].height * zoom for r in cells]
    W = label_w + len(methods) * w + (len(methods) - 1) * gap + 2 * gap
    H = (label_h if top_labels else 0) + sum(hs) + (len(rows) + 1) * gap
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    y = gap + (label_h if top_labels else 0)
    if top_labels:
        for j, m in enumerate(methods):
            x = gap + label_w + j * (w + gap)
            t = LABEL[m]
            tw = d.textlength(t, font=font(26))
            d.text((x + (w - tw) / 2, gap), t, font=font(26), fill=INK if m != "gt" else SUB)
    for i, r in enumerate(cells):
        if row_labels:
            d.text((gap, y + hs[i] / 2 - 16), row_labels[i], font=font(26), fill=SUB)
        for j, c in enumerate(r):
            x = gap + label_w + j * (w + gap)
            img.paste(c.resize((c.width * zoom, c.height * zoom), Image.Resampling.NEAREST), (x, y))
        y += hs[i] + gap
    return img


def cover():
    methods = ["gt", "lanczos", "swinir", "realesrgan"]
    rows = [("text_en", (120, 128, 340, 168), "clean"), ("lynx", (212, 193, 322, 263), "clean")]
    # 文字は 2 倍、目は 4 倍で、幅を揃える
    a = grid(rows[:1], methods, 2, top_labels=True)
    b = grid(rows[1:], methods, 4, top_labels=False)
    W = max(a.width, b.width)
    img = Image.new("RGB", (W, a.height + b.height), "white")
    img.paste(a, ((W - a.width) // 2, 0))
    img.paste(b, ((W - b.width) // 2, a.height - 12))
    save_webp(img, "cover.webp")


def signal():
    """縮めると同じになる 3 つの信号と、その平均。"""
    rng = np.random.default_rng(3)
    n, k = 32, 4
    x = np.arange(n)
    base = 120 + 60 * np.sin(x / n * 2 * np.pi)
    cands = []
    for _ in range(400):
        # 4 画素ずつの平均が 0 になる細部を足す（縮めると消える）
        hf = rng.normal(0, 22, n).reshape(-1, k)
        hf = (hf - hf.mean(axis=1, keepdims=True)).ravel()
        cands.append(base + hf)
    cands = np.array(cands)
    lr = cands[0].reshape(-1, k).mean(axis=1)
    assert np.allclose(cands.reshape(len(cands), -1, k).mean(axis=2), lr)
    mean = cands.mean(axis=0)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.3), sharey=True)
    ax = axes[0]
    colors = ["#7aa6c2", "#d4a24c", "#8fae86"]
    for i in range(3):
        ax.plot(x, cands[i], color=colors[i], lw=1.6, label=f"大きい画像の候補 {i + 1}")
    ax.step(np.arange(0, n + 1, k), np.r_[lr, lr[-1]], where="post", color=INK, lw=2.2, label="縮小した画像（4 画素ずつの平均）")
    ax.set_title("縮小すると、どれも同じ画像になる", color=INK, fontsize=12)
    ax.legend(fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False)
    ax = axes[1]
    ax.plot(x, cands[1], color="#d4a24c", lw=1.6, label="候補の 1 つ（細部がある）")
    ax.plot(x, mean, color="#1f1f1f", lw=2.2, label="候補 400 個の平均（細部が消える）")
    ax.set_title("候補を平均すると、細部が打ち消し合う", color=INK, fontsize=12)
    ax.legend(fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, frameon=False)
    for ax in axes:
        ax.set_xlabel("画素の位置")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("明るさ")
    axes[0].set_ylim(0, 255)
    save_fig(fig, "signal.webp")


def tradeoff():
    rows = json.loads((LAB / "output" / "metrics.json").read_text())
    methods = ["bicubic", "lanczos", "swinir", "realesrnet", "realesrgan", "swinir_gan"]
    color = {"bicubic": "#999999", "lanczos": "#666666", "swinir": "#7aa6c2", "realesrnet": "#4f7f9c",
             "realesrgan": "#d4a24c", "swinir_gan": "#b07d26"}
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    offset = {"bicubic": (8, -30), "lanczos": (10, -6), "swinir": (8, -4), "realesrnet": (8, 4),
              "realesrgan": (-86, -4), "swinir_gan": (8, 4)}
    for m in methods:
        pts = {}
        for cond in ("clean", "jpeg"):
            rs = [r for r in rows if r["cond"] == cond and r["method"] == m]
            pts[cond] = (np.mean([r["psnr"] for r in rs]), np.mean([r["lpips"] for r in rs]))
        (x0, y0), (x1, y1) = pts["clean"], pts["jpeg"]
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="->", color=color[m], lw=1.0, alpha=0.9))
        ax.scatter([x0], [y0], s=70, color=color[m], zorder=3)
        ax.scatter([x1], [y1], s=70, facecolor="white", edgecolor=color[m], lw=1.6, zorder=3)
        if m == "bicubic":
            continue
        text = "バイキュービック（左）と Lanczos" if m == "lanczos" else LABEL[m]
        ax.annotate(text, (x0, y0), textcoords="offset points", xytext=offset[m], fontsize=10, color=INK)
    ax.invert_yaxis()
    ax.set_xlabel("PSNR（dB、右ほど元画像と画素の値が近い）")
    ax.set_ylabel("LPIPS（上ほど見た目が元画像に近い）")
    ax.scatter([], [], s=60, color=SUB, label="縮小しただけの入力")
    ax.scatter([], [], s=60, facecolor="white", edgecolor=SUB, label="JPEG で保存し直した入力")
    ax.legend(frameon=False, fontsize=9.5, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25)
    save_fig(fig, "tradeoff.webp")


def text():
    methods = ["gt", "bicubic", "swinir", "realesrnet", "realesrgan", "swinir_gan"]
    en = [grid([("text_en", (12, 12, 412, 168), "clean")], [m], 1, top_labels=False, gap=6) for m in methods]
    ja = [grid([("text_ja", (12, 76, 352, 170), "clean")], [m], 1, top_labels=False, gap=6) for m in methods]
    label_w = 230
    rh = max(e.height for e in en)
    W = label_w + en[0].width + ja[0].width + 20
    img = Image.new("RGB", (W, rh * len(methods) + 10), "white")
    d = ImageDraw.Draw(img)
    for i, m in enumerate(methods):
        y = 5 + i * rh
        d.text((14, y + rh / 2 - 16), LABEL[m], font=font(26), fill=SUB if m == "gt" else INK)
        img.paste(en[i], (label_w, y))
        img.paste(ja[i], (label_w + en[0].width + 10, y))
        if i:
            d.line([(10, y), (W - 10, y)], fill="#dddddd", width=2)
    save_webp(img, "text.webp")


def eyes():
    methods = ["gt", "lanczos", "swinir", "realesrgan", "swinir_gan"]
    rows = [("lynx", (231, 203, 303, 263), "clean"), ("fox", (170, 220, 242, 280), "clean"),
            ("face3", (220, 236, 292, 296), "clean")]
    save_webp(grid(rows, methods, 3), "eyes.webp")


def ui():
    methods = ["gt", "lanczos", "swinir", "realesrnet", "realesrgan"]
    rows = [("ui_icons", (8, 4, 172, 36), "clean"), ("ui_icons", (8, 52, 172, 124), "clean"),
            ("ui_icons", (254, 294, 346, 386), "clean")]
    save_webp(grid(rows, methods, 2), "ui.webp")


def jpeg():
    methods = ["gt", "lr", "lanczos", "swinir", "realesrnet", "realesrgan"]
    a = grid([("text_en", (12, 128, 172, 168), "jpeg")], methods, 2)
    b = grid([("fox", (160, 205, 240, 265), "jpeg")], methods, 4, top_labels=False)
    img = Image.new("RGB", (max(a.width, b.width), a.height + b.height - 12), "white")
    img.paste(a, (0, 0))
    img.paste(b, (0, a.height - 12))
    save_webp(img, "jpeg.webp")


def iris_fig():
    """虹彩を測った輪と、方法ごとの平均色。"""
    import sys

    sys.path.insert(0, str(LAB))
    import iris as ir
    from skimage.color import deltaE_ciede2000

    methods = ["gt", "bicubic", "lanczos", "swinir", "realesrnet", "realesrgan", "swinir_gan"]
    z = 6
    cx, cy = ir.CENTER
    box = (cx - 22, cy - 18, cx + 22, cy + 18)
    eye = src("lynx", "gt").crop(box)
    eye = eye.resize((eye.width * z, eye.height * z), Image.Resampling.NEAREST)
    d = ImageDraw.Draw(eye)
    ox, oy = (cx - box[0]) * z, (cy - box[1]) * z
    for r in (ir.R_IN, ir.R_OUT):
        d.ellipse((ox - r * z, oy - r * z, ox + r * z, oy + r * z), outline="white", width=3)
    g = ir.lab(ir.ring_mean(WORK / "gt" / "lynx.png"))
    sw, gap = 196, 14
    W = eye.width + 40 + len(methods) * (sw + gap)
    H = 80 + sw + 70
    img = Image.new("RGB", (W, H), "white")
    img.paste(eye, (12, 12))
    x0 = eye.width + 40
    for i, m in enumerate(methods):
        p = WORK / "gt" / "lynx.png" if m == "gt" else WORK / "sr" / "clean" / m / "lynx.png"
        c = ir.ring_mean(p)
        de = deltaE_ciede2000(g[None, None, :], ir.lab(c)[None, None, :])[0, 0]
        x = x0 + i * (sw + gap)
        dd = ImageDraw.Draw(img)
        dd.text((x, 30), LABEL[m], font=font(24), fill=SUB if m == "gt" else INK)
        dd.rectangle((x, 80, x + sw, 80 + sw), fill=tuple(int(round(v)) for v in c), outline="#cccccc")
        dd.text((x, 80 + sw + 16), "基準" if m == "gt" else f"ΔE00 {de:.1f}", font=font(30), fill=SUB if m == "gt" else INK)
    save_webp(img, "iris.webp")


def main():
    OUT.mkdir(exist_ok=True)
    iris_fig()
    cover()
    signal()
    tradeoff()
    text()
    eyes()
    ui()
    jpeg()


if __name__ == "__main__":
    main()
