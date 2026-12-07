"""Chroma Subsampling のノートの図（WebP）を作る。

lab/inputs/ の入力画像と lab/output/ の結果（measure.py・sweep.py の出力）を読む。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/chroma-subsampling/lab
    uv run python make_inputs.py
    uv run python measure.py > output/measure.txt
    uv run python sweep.py > output/sweep.txt
    uv run python ../figures.py
"""

import csv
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
from common import de00, decode, encode_pillow, load, to_lab  # noqa: E402

INK, SUB, LINE = "#1f1f1f", "#666666", "#c8c8c8"
BLUE, RED, OCHRE, GREEN, GRAYC, PURPLE = "#2f5f8f", "#c0392b", "#b7791f", "#3d7a4f", "#8a8a8a", "#7b4f9d"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
S = 2  # 2 倍で描いて縮める
SAMPLING_COLOR = {"4:4:4": BLUE, "4:2:2": OCHRE, "4:2:0": RED}
LABEL = {"fox": "写真（キツネ）", "screenshot": "スクリーンショット", "text": "赤い文字と青い背景"}


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else CJK, size * S)


def save(canvas, name, exact=(), lossless=True):
    """2 倍で描いた図を縮めて保存する。

    exact の (画素の配列, x, y, 拡大率) は、縮めた後に最近傍で拡大し直して貼る。
    比べる画素を LANCZOS で縮めてぼかさないためである。比べる画像に非可逆の WebP
    （色差を 4:2:0 で持つ VP8）を重ねないよう、既定では可逆の WebP で保存する。
    """
    w, h = canvas.size
    out = canvas.resize((w // S, h // S), Image.Resampling.LANCZOS)
    for arr, x, y, zoom in exact:
        ph, pw = arr.shape[:2]
        out.paste(Image.fromarray(arr).resize((pw * zoom, ph * zoom), Image.Resampling.NEAREST), (x // S, y // S))
    if lossless:
        out.save(IMG / name, "WEBP", lossless=True, quality=100, method=6)
    else:
        out.save(IMG / name, "WEBP", quality=90, method=6)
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


def zoom_row(panels, titles, notes, name, zoom=4, gap=16):
    """同じ大きさの画像を横に並べ、上に見出しを付ける。拡大は最近傍で画素をそのまま見せる。"""
    h, w, _ = panels[0].shape
    pw, ph = w * zoom * S, h * zoom * S
    pad, head = 16 * S, 64 * S
    cw = pad * 2 + pw * len(panels) + gap * S * (len(panels) - 1)
    canvas = Image.new("RGB", (cw, head + ph + pad), "white")
    d = ImageDraw.Draw(canvas)
    exact = []
    for i, (p, t, n) in enumerate(zip(panels, titles, notes)):
        x = pad + i * (pw + gap * S)
        canvas.paste(Image.fromarray(p).resize((pw, ph), Image.Resampling.NEAREST), (x, head))
        exact.append((p, x, head, zoom))
        ctext(d, x + pw / 2, 6 * S, t, font(19))
        ctext(d, x + pw / 2, 34 * S, n, font(15), SUB)
    save(canvas, name, exact)


def kb(n):
    return f"{n / 1000:.0f} KB"


def cover():
    """赤い文字の画像を quality 100・4:2:0 と quality 90・4:4:4 で保存して拡大する。"""
    rgb = load("text")
    a = encode_pillow(rgb, 100, "4:2:0")
    b = encode_pillow(rgb, 90, "4:4:4")
    y0, y1, x0, x1 = 44, 160, 12, 170
    crop = lambda v: np.ascontiguousarray(v[y0:y1, x0:x1])  # noqa: E731
    zoom_row(
        [crop(rgb), crop(decode(a)), crop(decode(b))],
        ["元の PNG", "quality 100・色を間引く", "quality 90・色を間引かない"],
        ["", f"{kb(len(a))}、文字の縁がにじむ", f"{kb(len(b))}"],
        "cover.webp",
        zoom=3,
    )


def to_ycbcr(rgb):
    f = rgb.astype(np.float64)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return y, cb, cr


def gray(v):
    return np.repeat(np.clip(v + 0.5, 0, 255).astype(np.uint8)[..., None], 3, axis=2)


def planes():
    """赤い文字の画像を Y・Cb・Cr に分け、Cr を 4:2:0 と同じく縦横 1/2 にした様子を並べる。"""
    rgb = load("text")[40:170, 10:250]
    y, cb, cr = to_ycbcr(rgb)
    h, w = cr.shape
    half = cr[: h // 2 * 2, : w // 2 * 2].reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
    cr_half = np.repeat(np.repeat(half, 2, axis=0), 2, axis=1)
    panels = [rgb, gray(y), gray(cb), gray(cr), gray(cr_half)]
    titles = ["元の画像", "Y（明るさ）", "Cb（青みの差）", "Cr（赤みの差）", "Cr を縦横 1/2 に"]
    notes = ["", "赤い文字のコントラストが弱い", "", "", "縦横 2 画素ずつ平均した Cr"]
    zoom = 2
    pw, ph = w * zoom * S, h * zoom * S
    pad, head, gap = 16 * S, 64 * S, 14 * S
    cols = 3
    rows = 2
    canvas = Image.new("RGB", (pad * 2 + cols * pw + (cols - 1) * gap, head * rows + rows * ph + pad + gap), "white")
    d = ImageDraw.Draw(canvas)
    exact = []
    for i, (p, t, n) in enumerate(zip(panels, titles, notes)):
        r, c = divmod(i, cols)
        x = pad + c * (pw + gap)
        yy = r * (head + ph + gap)
        pp = np.ascontiguousarray(p[: h // 2 * 2, : w // 2 * 2])
        canvas.paste(Image.fromarray(pp).resize((pw, ph), Image.Resampling.NEAREST), (x, yy + head))
        exact.append((pp, x, yy + head, zoom))
        ctext(d, x + pw / 2, yy + 6 * S, t, font(19))
        ctext(d, x + pw / 2, yy + 34 * S, n, font(15), SUB)
    # 空いた 6 つ目の枠に読み方を書く
    x = pad + 2 * (pw + gap) + 10 * S
    yy = head + ph + gap + head
    for k, line in enumerate(["白いほど値が大きい", "Cb・Cr は 128 が無彩色", "赤: Y 90, Cb 94, Cr 228", "青: Y 64, Cb 205, Cr 97"]):
        d.text((x, yy + k * 30 * S), line, font=font(16), fill=SUB if k < 2 else INK)
    save(canvas, "planes.webp", exact)


def grid():
    """4:4:4・4:2:2・4:2:0 で、4×2 画素の中に色差の値がいくつ残るかを描く。"""
    patch = np.array(
        [
            [(230, 40, 40), (240, 140, 30), (40, 70, 210), (40, 190, 220)],
            [(220, 50, 60), (245, 245, 245), (50, 170, 70), (30, 60, 190)],
        ],
        dtype=np.float64,
    )
    y, cb, cr = to_ycbcr(patch)

    def chroma_color(cbv, crv):
        # Y を 150 に固定して、色差だけを色で見せる
        yy = 150.0
        r = yy + 1.402 * (crv - 128)
        g = yy - 0.344136 * (cbv - 128) - 0.714136 * (crv - 128)
        b = yy + 1.772 * (cbv - 128)
        return tuple(int(np.clip(v, 0, 255)) for v in (r, g, b))

    schemes = [("4:4:4", 1, 1), ("4:2:2", 2, 1), ("4:2:0", 2, 2)]
    cell = 52 * S
    gw, gh = cell * 4, cell * 2
    pad, colw = 30 * S, gw + 70 * S
    W = pad * 2 + colw * 3
    H = 500 * S
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    d.text((pad, 14 * S), "明るさ Y", font=font(17), fill=INK)
    d.text((pad, 196 * S), "色差 Cb・Cr", font=font(17), fill=INK)
    for k, (name, sx, sy) in enumerate(schemes):
        x0 = pad + k * colw
        ctext(d, x0 + gw / 2, 44 * S, name, font(22))
        top = 84 * S
        for r in range(2):
            for c in range(4):
                v = int(y[r, c])
                d.rectangle([x0 + c * cell, top + r * cell, x0 + (c + 1) * cell, top + (r + 1) * cell], fill=(v, v, v), outline="white", width=S)
        top2 = 236 * S
        for r in range(0, 2, sy):
            for c in range(0, 4, sx):
                cbv = cb[r : r + sy, c : c + sx].mean()
                crv = cr[r : r + sy, c : c + sx].mean()
                d.rectangle(
                    [x0 + c * cell, top2 + r * cell, x0 + (c + sx) * cell, top2 + (r + sy) * cell],
                    fill=chroma_color(cbv, crv),
                    outline="white",
                    width=2 * S,
                )
        n_c = (4 // sx) * (2 // sy)
        total = 8 + 2 * n_c
        ctext(d, x0 + gw / 2, top2 + gh + 18 * S, f"Cb・Cr を {n_c} 個ずつ", font(17))
        ctext(d, x0 + gw / 2, top2 + gh + 50 * S, f"値の数 8 + {n_c} × 2 = {total}", font(17))
        ctext(d, x0 + gw / 2, top2 + gh + 82 * S, f"4:4:4 の {round(total * 100 / 24)}%", font(17), SUB)
    d.text((pad, H - 40 * S), "4×2 画素のブロック。色差の行は Y を一定にして Cb・Cr だけを色で見せている", font=font(14), fill=SUB)
    save(canvas, "grid.webp")


def from_ycbcr(y, cb, cr):
    r = y + 1.402 * (cr - 128)
    g = y - 0.344136 * (cb - 128) - 0.714136 * (cr - 128)
    b = y + 1.772 * (cb - 128)
    return np.clip(np.round(np.stack([r, g, b], axis=-1)), 0, 255).astype(np.uint8)


def boundary():
    """青と赤の境目の 1 行 8 画素で、色差を 2 画素ずつ平均して戻すと何が起きるかを描く。"""
    px = np.array([(20, 60, 200)] * 3 + [(230, 30, 30)] * 5, dtype=np.uint8)[None]
    y, cb, cr = to_ycbcr(px)
    cb2 = np.repeat(cb.reshape(1, 4, 2).mean(axis=2), 2, axis=1)
    cr2 = np.repeat(cr.reshape(1, 4, 2).mean(axis=2), 2, axis=1)
    back = from_ycbcr(y, cb2, cr2)
    l0, l1 = to_lab(px)[0, :, 0], to_lab(back)[0, :, 0]
    cell = 64 * S
    labw, pad = 230 * S, 24 * S
    rows = [
        ("元の色", "swatch", px[0], None),
        ("Y（明るさ）", "num", y[0], None),
        ("Cr（赤みの差）", "num", cr[0], None),
        ("2 画素ずつ平均した Cr", "num", cr2[0], None),
        ("戻した色（Y は元のまま）", "swatch", back[0], None),
        ("L*（元 → 戻した後）", "lab", l0, l1),
    ]
    rh = 74 * S
    W = labw + pad * 2 + cell * 8
    H = pad + rh * len(rows) + 70 * S
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    for r, (label, kind, v, v2) in enumerate(rows):
        yy = pad + r * rh
        d.text((pad, yy + 18 * S), label, font=font(17), fill=INK)
        for i in range(8):
            x = labw + pad + i * cell
            changed = i in (2, 3)
            if kind == "swatch":
                d.rectangle([x, yy, x + cell - 4 * S, yy + cell - 4 * S], fill=tuple(int(c) for c in v[i]))
            elif kind == "num":
                ctext(d, x + cell / 2, yy + 16 * S, f"{v[i]:.0f}", font(18, mono=True), RED if (r == 3 and changed) else INK)
            else:
                same = abs(v[i] - v2[i]) < 0.05
                s_ = f"{v[i]:.0f}" if same else f"{v[i]:.0f}→{v2[i]:.0f}"
                ctext(d, x + cell / 2, yy + 16 * S, s_, font(15, mono=True), INK if same else RED)
        if r == 3:
            for k in range(4):
                x = labw + pad + k * 2 * cell
                d.line([x + 6 * S, yy + 52 * S, x + 2 * cell - 10 * S, yy + 52 * S], fill=LINE, width=2 * S)
    d.text((pad, H - 50 * S), "Cb も同じく 2 画素ずつ平均した（図では省略）。計算を簡単にするため、戻す時は 2 画素に同じ値を使った", font=font(14), fill=SUB)
    d.text((pad, H - 26 * S), "境目をまたぐ 3・4 画素目は、色差が青と赤の中間になり、戻した色はくすんで暗くなる", font=font(14), fill=SUB)
    save(canvas, "boundary.webp")


def mask():
    """赤い文字の画像で、ΔE00 が 5 以上になった画素を赤で塗る。"""
    rgb = load("text")
    a = encode_pillow(rgb, 100, "4:2:0")
    b = encode_pillow(rgb, 90, "4:4:4")
    panels, notes = [], []
    for data in (a, b):
        d = de00(rgb, decode(data))
        m = d >= 5
        g = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) * 0.35 + 165
        out = np.repeat(g[..., None], 3, axis=2).astype(np.uint8)
        out[m] = (200, 30, 30)
        panels.append(out)
        notes.append(f"ΔE00 が 5 以上の画素 {m.mean() * 100:.2f}%")
    zoom_row(panels, ["quality 100・4:2:0", "quality 90・4:4:4"], notes, "mask.webp", zoom=1)


def inputs():
    """実験に使った 7 枚を、同じ高さの縮小画像で 1 枚にまとめる。"""
    names = ["kingfisher", "fox", "salineras", "chipmunk", "text", "screenshot", "chart"]
    labels = ["カワセミ", "キツネ", "塩田", "シマリス", "赤い文字と青い背景", "スクリーンショット", "グラフ"]
    th = 150 * S
    tiles = []
    for n in names:
        im = Image.open(LAB / "inputs" / f"{n}.png").convert("RGB")
        w = round(im.width * th / im.height)
        tiles.append(im.resize((w, th), Image.Resampling.LANCZOS))
    pad, gap, head = 16 * S, 12 * S, 40 * S
    row1, row2 = tiles[:4], tiles[4:]
    w1 = sum(t.width for t in row1) + gap * 3
    w2 = sum(t.width for t in row2) + gap * 2
    W = pad * 2 + max(w1, w2)
    H = pad + (head + th) * 2 + gap + pad
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    k = 0
    for r, row in enumerate((row1, row2)):
        x = pad + (W - pad * 2 - (w1 if r == 0 else w2)) // 2
        y = pad + r * (head + th + gap)
        for t in row:
            ctext(d, x + t.width / 2, y + 4 * S, labels[k], font(17))
            canvas.paste(t, (x, y + head))
            d.rectangle([x, y + head, x + t.width - 1, y + head + th - 1], outline=LINE, width=S)
            x += t.width + gap
            k += 1
    save(canvas, "inputs.webp", lossless=False)


def read_measure():
    rows = list(csv.DictReader((OUT / "measure.txt").open(), delimiter="\t"))
    return rows


def rd():
    """容量と、ΔE00 が 5 以上の画素の割合を、サンプリングごとに quality を変えて結ぶ。"""
    rows = read_measure()
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.4))
    for ax, name in zip(axs, ["fox", "screenshot", "text"]):
        for s, c in SAMPLING_COLOR.items():
            r = [x for x in rows if x["name"] == name and x["sampling"] == s]
            xs = [int(x["bytes"]) / 1000 for x in r]
            ys = [float(x["ge5"]) for x in r]
            ax.plot(xs, ys, "o-", color=c, lw=1.6, ms=4, label=s)
            if s != "4:2:2":
                for x, yv, q in zip(xs, ys, [x["quality"] for x in r]):
                    if q in ("50", "90", "100"):
                        ax.annotate(q, (x, yv), textcoords="offset points", xytext=(3, 4), fontsize=7.5, color=c)
        ax.set_title(LABEL[name], fontsize=10.5)
        ax.set_xlabel("容量（KB）")
        ax.set_ylim(bottom=0)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axs[0].set_ylabel("ΔE00 が 5 以上の画素（%）")
    axs[2].legend(frameon=False, fontsize=9, loc="center right")
    fig.text(0.5, -0.04, "点の横の数字は quality（50・90・100 だけ表示）。左下ほど小さく、色の差が少ない", ha="center", fontsize=8.5, color=SUB)
    fig.tight_layout()
    save_plot(fig, "rd.webp")


def worst_window(a, b, win):
    d = de00(a, b)
    sm = ndimage.uniform_filter(d, size=win)
    h, w = d.shape
    sm[: win[0]] = 0
    sm[h - win[0] :] = 0
    sm[:, : win[1]] = 0
    sm[:, w - win[1] :] = 0
    y, x = np.unravel_index(np.argmax(sm), sm.shape)
    return y - win[0] // 2, x - win[1] // 2


def photo():
    """写真を quality 90 の 4:4:4 と 4:2:0 で保存し、差が最も大きい部分を拡大する。"""
    rgb = load("kingfisher")
    a = encode_pillow(rgb, 90, "4:4:4")
    b = encode_pillow(rgb, 90, "4:2:0")
    da, db = decode(a), decode(b)
    win = (70, 110)
    y0, x0 = worst_window(da, db, win)
    crop = lambda v: np.ascontiguousarray(v[y0 : y0 + win[0], x0 : x0 + win[1]])  # noqa: E731
    zoom_row(
        [crop(rgb), crop(da), crop(db)],
        ["元の画像", "quality 90・4:4:4", "quality 90・4:2:0"],
        ["", kb(len(a)), kb(len(b))],
        "photo.webp",
        zoom=4,
    )


def screen():
    """スクリーンショットを quality 90 の 4:4:4 と 4:2:0 で保存し、色の付いた文字を拡大する。"""
    rgb = load("screenshot")
    a = encode_pillow(rgb, 90, "4:4:4")
    b = encode_pillow(rgb, 90, "4:2:0")
    da, db = decode(a), decode(b)
    parts = [(68, 92, 28, 236), (220, 244, 28, 236)]  # バッジの行と、赤いエラー文の行
    pieces = [[np.ascontiguousarray(v[y0:y1, x0:x1]) for (y0, y1, x0, x1) in parts] for v in (da, db)]
    zoom = 4
    h, w, _ = pieces[0][0].shape
    pw, ph = w * zoom * S, h * zoom * S
    pad, head, gap = 16 * S, 64 * S, 12 * S
    canvas = Image.new("RGB", (pad * 2 + pw * 2 + gap * 2, head + ph * 2 + gap + pad), "white")
    d = ImageDraw.Draw(canvas)
    exact = []
    for c, (title, note, ps) in enumerate(zip(["quality 90・4:4:4", "quality 90・4:2:0"], [kb(len(a)), kb(len(b))], pieces)):
        x = pad + c * (pw + gap * 2)
        ctext(d, x + pw / 2, 6 * S, title, font(19))
        ctext(d, x + pw / 2, 34 * S, note, font(15), SUB)
        for r, p in enumerate(ps):
            canvas.paste(Image.fromarray(p).resize((pw, ph), Image.Resampling.NEAREST), (x, head + r * (ph + gap)))
            exact.append((p, x, head + r * (ph + gap), zoom))
    save(canvas, "screen.webp", exact)


def sweep():
    """quality を 1 ずつ上げた時の容量を、ツールごとに描く。4:4:4 に変わった点を塗る。"""
    rows = list(csv.reader((OUT / "sweep.txt").open(), delimiter="\t"))[1:]
    tools = [("Pillow", GRAYC), ("cjpeg", GREEN), ("libvips", BLUE), ("ImageMagick", PURPLE), ("Chrome", RED)]
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10})
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for tool, c in tools:
        r = [x for x in rows if x[0] == tool]
        qs = np.array([int(x[1]) for x in r])
        sz = np.array([int(x[3]) / 1000 for x in r])
        full = np.array([x[2] == "4:4:4" for x in r])
        label = "Chrome（toDataURL）" if tool == "Chrome" else tool
        ax.plot(qs, sz, "-", color=c, lw=1.5, label=label)
        ax.scatter(qs[~full], sz[~full], s=12, facecolors="white", edgecolors=c, zorder=3, lw=1)
        ax.scatter(qs[full], sz[full], s=14, color=c, zorder=3)
    ax.set_xlabel("quality（Chrome は 100 倍した値）")
    ax.set_ylabel("容量（KB）")
    ax.text(70.5, 205, "白い点は 4:2:0、塗った点は 4:4:4", fontsize=9, color=SUB)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, fontsize=9, loc="center left", bbox_to_anchor=(0.0, 0.62))
    save_plot(fig, "sweep.webp")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    cover()
    planes()
    grid()
    boundary()
    inputs()
    mask()
    rd()
    photo()
    screen()
    sweep()
