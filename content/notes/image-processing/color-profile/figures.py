"""Color Profile のノートの図（WebP）を作る。

lab/photos/ の写真と lab/output/ の結果（strip.py の出力）を読む。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/color-profile/lab
    uv run python strip.py > output/strip.txt
    uv run python ../figures.py
"""

import io
import struct
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import colour  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageCms, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab"
PHOTOS = LAB / "photos"
OUT = LAB / "output"
IMG = HERE / "images"
sys.path.insert(0, str(LAB))
from common import array, as_srgb_numbers, de00, load, shown_lab, to_srgb, true_lab  # noqa: E402

INK, SUB, LINE = "#1f1f1f", "#666666", "#c8c8c8"
BLUE, RED, OCHRE, GREEN = "#2f5f8f", "#c0392b", "#b7791f", "#3d7a4f"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
S = 2  # 2 倍で描いて縮める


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


def pil(vimg):
    return Image.fromarray(array(vimg)[..., :3])


def pair(name, box=None):
    """写真をプロファイルに従って sRGB にしたものと、プロファイルを外して数値のまま見たもの。"""
    img = load(PHOTOS / f"{name}.jpg")
    if box:
        img = img.crop(*box)
    return pil(to_srgb(img)), pil(as_srgb_numbers(img))


def side_by_side(rows, name, width):
    """rows: [(左の画像, 右の画像, 左の見出し, 右の見出し, 左の注, 右の注)]"""
    pad, head = 24 * S, 76 * S
    w = width * S
    imgs = []
    for a, b, *labels in rows:
        h = round(a.height * w / a.width)
        imgs.append((a.resize((w, h), Image.Resampling.LANCZOS), b.resize((w, h), Image.Resampling.LANCZOS), labels, h))
    total_h = pad + sum(head + h + pad for *_, h in imgs)
    canvas = Image.new("RGB", (pad * 3 + w * 2, total_h), "white")
    d = ImageDraw.Draw(canvas)
    y = pad
    for a, b, (la, lb, na, nb), h in imgs:
        for i, (im, title, note, color) in enumerate(((a, la, na, BLUE), (b, lb, nb, RED))):
            x = pad + i * (w + pad)
            ctext(d, x + w / 2, y, title, font(22), color)
            ctext(d, x + w / 2, y + 36 * S, note, font(17), SUB)
            canvas.paste(im, (x, y + head))
        y += head + h + pad
    save(canvas, name)


def cover():
    a, b = pair("quebec", (1500, 0, 2340, 1430))
    side_by_side([(a, b, "プロファイルに従って表示", "プロファイルを外して表示",
                   "画素の数値を ProPhoto RGB の数値として解釈", "画素の数値を sRGB の数値とみなす")], "cover.webp", 600)


def pairs():
    rows = []
    for name, space, box in (("autumn", "Display P3", (0, 300, 1920, 900)), ("teal", "Adobe RGB", (0, 0, 1920, 900))):
        a, b = pair(name, box)
        rows.append((a, b, f"{space} の数値として解釈", "sRGB の数値とみなす", "プロファイルに従って表示", "プロファイルを外して表示"))
    side_by_side(rows, "pairs.webp", 520)


def numbers():
    """同じ R・G・B の数値を、4 つの色空間の数値として解釈した色。"""
    import pyvips
    spaces = [("sRGB", None), ("Display P3", "autumn"), ("Adobe RGB", "bali"), ("ProPhoto RGB", "quebec")]
    triples = [(230, 120, 40), (40, 160, 200)]
    sw, pad, gap, head, lab_h = 180 * S, 28 * S, 40 * S, 80 * S, 70 * S
    left = 230 * S
    canvas = Image.new("RGB", (left + len(spaces) * (sw + gap) + pad, pad + head + len(triples) * (sw + lab_h + gap)), "white")
    d = ImageDraw.Draw(canvas)
    for j, (label, _) in enumerate(spaces):
        ctext(d, left + j * (sw + gap) + sw / 2, pad, label, font(20))
        ctext(d, left + j * (sw + gap) + sw / 2, pad + 30 * S, "の数値として解釈", font(17), SUB)
    for i, rgb in enumerate(triples):
        y = pad + head + i * (sw + lab_h + gap)
        d.text((pad, y + sw / 2 - 40 * S), "画素の数値", font=font(19), fill=SUB)
        d.text((pad, y + sw / 2 - 6 * S), f"{rgb}", font=font(20, mono=True), fill=INK)
        base = pyvips.Image.black(1, 1, bands=3).new_from_image(list(rgb)).cast("uchar").copy(interpretation="srgb")
        as_srgb = shown_lab(base)
        for j, (label, src) in enumerate(spaces):
            img = base.copy()
            if src:
                img.set_type(pyvips.GValue.blob_type, "icc-profile-data",
                             Image.open(PHOTOS / f"{src}.jpg").info["icc_profile"])
            true = true_lab(img) if src else as_srgb
            shown = to_srgb(img) if src else base
            x = left + j * (sw + gap)
            d.rectangle((x, y, x + sw, y + sw), fill=tuple(int(v) for v in array(shown)[0, 0, :3]), outline=LINE, width=S)
            diff = de00(true, as_srgb).mean()
            ctext(d, x + sw / 2, y + sw + 8 * S, "基準" if not src else f"sRGB との差 {diff:.1f}", font(17), SUB)
    save(canvas, "numbers.webp")


def gamut(with_photo=False):
    """4 つの色空間の範囲。with_photo なら Adobe RGB の写真（teal）の画素の色度も重ねる。"""
    img = load(PHOTOS / "teal.jpg")
    img = img.resize(400 / img.width)
    ref = true_lab(img)
    outside = de00(ref, shown_lab(to_srgb(img))) > 1
    xyz = array(ref.colourspace("xyz")).reshape(-1, 3).astype(float)
    s = xyz.sum(axis=1)
    keep = s > 1
    xy = xyz[keep, :2] / s[keep, None]
    out = outside.reshape(-1)[keep]
    rng = np.random.default_rng(0)
    idx = rng.choice(len(xy), size=min(12000, len(xy)), replace=False)
    xy, out = xy[idx], out[idx]

    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, ax = plt.subplots(figsize=(6.2, 6.4))
    cmfs = colour.MSDS_CMFS["CIE 1931 2 Degree Standard Observer"]
    locus = colour.XYZ_to_xy(cmfs.values)
    ax.plot(np.r_[locus[:, 0], locus[0, 0]], np.r_[locus[:, 1], locus[0, 1]], color="#999999", lw=1)
    ax.text(0.02, 0.86, "人の目に見える色の範囲", color=SUB, fontsize=9)
    styles = [("sRGB", "sRGB", INK, "-"), ("Display P3", "Display P3", GREEN, "--"),
              ("Adobe RGB (1998)", "Adobe RGB", BLUE, "-."), ("ProPhoto RGB", "ProPhoto RGB", OCHRE, ":")]
    for key, label, color, ls in styles:
        p = colour.RGB_COLOURSPACES[key].primaries
        ax.plot(np.r_[p[:, 0], p[0, 0]], np.r_[p[:, 1], p[0, 1]], color=color, ls=ls, lw=1.6, label=label)
    if with_photo:
        ax.scatter(xy[~out, 0], xy[~out, 1], s=2, color="#b0b0b0", alpha=0.6, linewidths=0,
                   label="写真の画素（sRGB への変換で ΔE00 が 1 以下）")
        ax.scatter(xy[out, 0], xy[out, 1], s=2, color=RED, alpha=0.6, linewidths=0,
                   label="写真の画素（sRGB への変換で ΔE00 が 1 を超える）")
    ax.set_xlim(0, 0.8)
    ax.set_ylim(0, 0.9)
    ax.set_xlabel("x（色度）")
    ax.set_ylabel("y（色度）")
    ax.set_aspect("equal")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=8, markerscale=4, frameon=False)
    ax.grid(color="#eeeeee", lw=0.6)
    save_plot(fig, "gamut_photo.webp" if with_photo else "gamut.webp")


def strip_chart():
    rows = []
    for line in (OUT / "strip.txt").read_text().splitlines()[1:]:
        cols = line.split("  ")
        name, prof = cols[0], cols[1]
        stripped = float(cols[4].split(" / ")[0])
        converted = float(cols[5].split(" / ")[0])
        rows.append((name, prof.replace(" (1998)", "").replace(" IEC61966-2.1", ""), stripped, converted))
    labels = {"canna": "カンナの花", "autumn": "秋の人物", "canyon": "グランドキャニオン", "bali": "山と青空",
              "fishing": "夕方の釣り", "teal": "青緑の空と人物", "quebec": "夕方の港"}
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    y = np.arange(len(rows))[::-1]
    ax.barh(y + 0.2, [r[2] for r in rows], height=0.38, color=RED, label="プロファイルを外した")
    ax.barh(y - 0.2, [r[3] for r in rows], height=0.38, color=BLUE, label="sRGB に変換した")
    for yy, r in zip(y, rows):
        ax.text(r[2] + 0.15, yy + 0.2, f"{r[2]:.2f}", va="center", fontsize=8, color=RED)
        ax.text(r[3] + 0.15, yy - 0.2, f"{r[3]:.2f}", va="center", fontsize=8, color=BLUE)
    ax.set_yticks(y, [f"{labels[r[0]]}（{r[1]}）" for r in rows])
    ax.set_xlabel("本来の色との色差（ΔE00 の平均）")
    ax.set_xlim(0, 11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    save_plot(fig, "strip.webp")


def convert_map():
    """青緑の空の写真を sRGB に変換した時に、色が動いた画素の位置と大きさ。"""
    img = load(PHOTOS / "teal.jpg")
    img = img.resize(900 / img.width)
    diff = de00(true_lab(img), shown_lab(to_srgb(img)))
    shown = pil(to_srgb(img))
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.6))
    axes[0].imshow(shown)
    axes[0].set_title("sRGB に変換した写真", fontsize=10)
    im = axes[1].imshow(diff, cmap="Reds", vmin=0, vmax=5)
    axes[1].set_title(f"変換で動いた色の大きさ（ΔE00、1 を超える画素 {(diff > 1).mean() * 100:.0f}%）", fontsize=10)
    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(im, ax=axes[1], fraction=0.03, pad=0.02)
    save_plot(fig, "convert.webp")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    for f in (cover, pairs, numbers, gamut, lambda: gamut(True), strip_chart, convert_map):
        f()
