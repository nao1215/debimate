"""Decompression Bomb のノートの図（WebP）を作る。

lab/output/ の測定結果（measure.py の出力）を読む。爆弾のファイルそのものは読まない。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/decompression-bomb/lab
    uv run python ../figures.py
"""

import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "lab" / "output"
IMG = HERE / "images"

INK, SUB, LINE = "#1f1f1f", "#666666", "#c8c8c8"
BLUE, RED, OCHRE, GREEN, GRAYC = "#2f5f8f", "#c0392b", "#b7791f", "#3d7a4f", "#8a8a8a"
PALE_BLUE, PALE_RED, PALE_OCHRE, PALE_GREEN = "#e3edf6", "#f8e3e0", "#f7ecd6", "#e3efe6"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MB = 1 << 20

plt.rcParams.update({
    "font.family": "Noto Sans CJK JP", "font.size": 10,
    "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff",
    "axes.edgecolor": SUB, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
})


def rows(name):
    """measure.py の出力をケース名ごとの {ファイル名: (大きさ, ピーク, 秒, 状態, 最後の行)} にする。"""
    res = {}
    for line in (OUT / name).read_text().splitlines():
        if line.startswith("#"):
            continue
        p = line.split("\t")
        if len(p) < 6:
            continue
        res.setdefault(p[0], {})[p[1]] = (int(p[2]), float(p[3]), float(p[4]), p[5], p[6] if len(p) > 6 else "")
    return res


def save_plot(fig, name):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor="#ffffff", bbox_inches="tight")
    plt.close(fig)
    Image.open(buf).convert("RGB").save(IMG / name, "WEBP", quality=90, method=6)
    print(name)


def human(n):
    if n >= MB:
        return f"{n / MB:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n} バイト"


LABELS = {
    "png_1bit_20000.png": "PNG 1 ビット\n20000×20000",
    "png_gray8_20000.png": "PNG グレー\n20000×20000",
    "png_rgba8_20000.png": "PNG RGBA\n20000×20000",
    "png_rgba8_13000.png": "PNG RGBA\n13000×13000",
    "jpeg_20000_progressive.jpg": "JPEG プログレッシブ\n20000×20000",
    "jpeg_20000_baseline.jpg": "JPEG ベースライン\n20000×20000",
    "webp_16383.webp": "WebP 可逆\n16383×16383",
}


def cover():
    """ファイルの大きさと、Pillow でデコードした時の RSS のピーク。印は既定の上限での結果。"""
    pil = rows("pillow.txt")
    extra = rows("extra.txt")
    unl = dict(pil["pillow_load_unlimited"])
    unl["webp_16383.webp"] = extra["pillow_load_unlimited_8g"]["webp_16383.webp"]
    default = pil["pillow_load_default"]
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    place = {  # ラベルの位置（点からのずれ、ポイント）と寄せ方
        "png_1bit_20000.png": (0, -12, "center", "top"),
        "png_gray8_20000.png": (0, -12, "center", "top"),
        "png_rgba8_20000.png": (-10, 0, "right", "center"),
        "png_rgba8_13000.png": (-10, 0, "right", "center"),
        "jpeg_20000_progressive.jpg": (-10, 0, "right", "center"),
        "jpeg_20000_baseline.jpg": (0, 12, "center", "bottom"),
        "webp_16383.webp": (10, 0, "left", "center"),
    }
    for f, label in LABELS.items():
        size, peak, *_ = unl[f]
        state = default[f][3]
        if state == "OK":
            peak = default[f][1]  # 既定の上限でもデコードされた画像は、既定のまま測った値
        warned = "Warning" in default[f][4]
        color, marker = (RED, "X") if state != "OK" else ((OCHRE, "o") if warned else (BLUE, "o"))
        ax.scatter(size, peak, s=70, color=color, marker=marker, zorder=3, edgecolor="white", linewidth=0.8)
        mem = f"{peak / 1024:.2f} GB" if peak >= 1024 else f"{peak:.0f} MB"
        dx, dy, ha, va = place[f]
        ax.annotate(f"{label.replace(chr(10), ' ')}\n{human(size)} → {mem}", (size, peak), xytext=(dx, dy),
                    textcoords="offset points", fontsize=7.8, color=INK, ha=ha, va=va)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(3e3, 2e7)
    ax.set_ylim(150, 8000)
    ax.set_yticks([200, 500, 1000, 2000, 4000], ["200", "500", "1,000", "2,000", "4,000"])
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel("ファイルの大きさ（バイト、対数）")
    ax.set_ylabel("デコードした時の RSS のピーク（MB、対数）")
    ax.grid(True, which="major", color="#eeeeee")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    h = [
        plt.Line2D([], [], marker="X", color=RED, ls="", markersize=8, label="既定の閾値では Image.open で止まる"),
        plt.Line2D([], [], marker="o", color=OCHRE, ls="", markersize=7, label="既定の閾値では警告だけでデコードされる"),
    ]
    ax.legend(handles=h, loc="upper right", fontsize=8, frameon=False)
    ax.set_title("Pillow 13.0.0 でデコードした時のメモリ（止まる画像は MAX_IMAGE_PIXELS = None で測った値）", fontsize=10, color=INK, loc="left")
    save_plot(fig, "cover.webp")


def stages():
    """1 ビットの PNG が、ファイル → zlib で展開した行 → Pillow の画素の配列 と大きくなる段階。"""
    size = rows("pillow.txt")["pillow_open"]["png_1bit_20000.png"][0]
    raw = 20000 * (1 + 20000 // 8)  # 行ごとにフィルタの 1 バイトと、1 画素 1 ビットの 2,500 バイト
    pixels = 20000 * 20000  # Pillow のモード "1" は 1 画素を 1 バイトで持つ
    peak = rows("pillow.txt")["pillow_load_unlimited"]["png_1bit_20000.png"][1]
    fig, ax = plt.subplots(figsize=(7.6, 2.6))
    labels = ["PNG ファイル", "zlib で展開した行\n（1 画素 1 ビット）", "Pillow の画素配列\n（1 画素 1 バイト）"]
    vals = [size, raw, pixels]
    colors = [GRAYC, OCHRE, RED]
    y = [2, 1, 0]
    ax.barh(y, vals, color=colors, height=0.55)
    for yy, v in zip(y, vals):
        ax.text(v * 1.15, yy, human(v), va="center", fontsize=9, color=INK)
    ax.text(raw * 1.15, 1.42, f"× {raw / size:,.0f}", fontsize=8.5, color=SUB, va="center")
    ax.text(pixels * 1.15, 0.42, "× 8", fontsize=8.5, color=SUB, va="center")
    ax.set_yticks(y, labels)
    ax.set_xscale("log")
    ax.set_xlim(1e4, 4e9)
    ax.set_xlabel(f"大きさ（バイト、対数）。RSS のピークは {peak:.0f} MB")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("全ての画素が 0 の 20000×20000、1 ビットのグレーの PNG", fontsize=10, color=INK, loc="left")
    save_plot(fig, "stages.webp")


def progressive():
    """ベースラインとプログレッシブの JPEG の違い。左はデコードの順、右は RSS のピーク。"""
    pil = rows("pillow.txt")
    vips = rows("vips.txt")
    fig = plt.figure(figsize=(8.4, 3.6))
    ax0 = fig.add_axes([0.0, 0.0, 0.46, 1.0])
    ax0.set_xlim(0, 10)
    ax0.set_ylim(0, 8.6)
    ax0.axis("off")

    def grid(x0, y0, filled_rows, label, note, color):
        n, cell = 6, 0.55
        for r in range(n):
            for c in range(n):
                fc = color if r < filled_rows else "#ffffff"
                ax0.add_patch(plt.Rectangle((x0 + c * cell, y0 + (n - 1 - r) * cell), cell, cell,
                                            facecolor=fc, edgecolor=LINE, lw=0.6))
        ax0.text(x0 + n * cell / 2, y0 + n * cell + 0.35, label, ha="center", fontsize=9, color=INK)
        ax0.text(x0 + n * cell / 2, y0 - 0.55, note, ha="center", fontsize=8, color=SUB, va="top")

    grid(0.6, 3.4, 2, "ベースライン", "上の行から順に完成する。draft や\nthumbnail では縮小した行から捨てられる", PALE_BLUE)
    # プログレッシブは全てのブロックが少しずつ埋まる
    n, cell, x0, y0 = 6, 0.55, 5.6, 3.4
    for r in range(n):
        for c in range(n):
            ax0.add_patch(plt.Rectangle((x0 + c * cell, y0 + (n - 1 - r) * cell), cell, cell,
                                        facecolor=PALE_OCHRE, edgecolor=LINE, lw=0.6))
            ax0.add_patch(plt.Rectangle((x0 + c * cell, y0 + (n - 1 - r) * cell), cell, cell * 0.35,
                                        facecolor=OCHRE, edgecolor="none", alpha=0.6))
    ax0.text(x0 + n * cell / 2, y0 + n * cell + 0.35, "プログレッシブ", ha="center", fontsize=9, color=INK)
    ax0.text(x0 + n * cell / 2, y0 - 0.55, "1 回のスキャンが画像の全体に及ぶ。\n最後のスキャンまで全てのブロックを持つ",
             ha="center", fontsize=8, color=SUB, va="top")
    ax0.text(5, 0.5, "マスは 8×8 画素のブロック。色の付いた部分はデコード済みの係数", ha="center", fontsize=7.5, color=SUB)

    ax = fig.add_axes([0.56, 0.16, 0.42, 0.72])
    cases = [
        ("Pillow の load", pil["pillow_load_unlimited"]),
        ("Pillow の draft\n（1/8 でデコード）", pil["pillow_load_draft"]),
        ("libvips の\nthumbnail", vips["vips_thumbnail"]),
    ]
    xs = range(len(cases))
    w = 0.36
    for i, (name, d) in enumerate(cases):
        b = d["jpeg_20000_baseline.jpg"][1]
        p = d["jpeg_20000_progressive.jpg"][1]
        ax.bar(i - w / 2, b, w, color=BLUE)
        ax.bar(i + w / 2, p, w, color=OCHRE)
        ax.text(i - w / 2, b + 20, f"{b:.0f}", ha="center", fontsize=8, color=INK)
        ax.text(i + w / 2, p + 20, f"{p:.0f}", ha="center", fontsize=8, color=INK)
    ax.set_xticks(list(xs), [c[0] for c in cases], fontsize=8)
    ax.set_ylabel("RSS のピーク（MB）")
    ax.set_ylim(0, 1350)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE, label="ベースライン（4.5 MB）"),
                       plt.Rectangle((0, 0), 1, 1, color=OCHRE, label="プログレッシブ（1.5 MB）")],
              fontsize=8, frameon=False, loc="upper right")
    ax.set_title("20000×20000 のグレーの JPEG", fontsize=9.5, color=INK, loc="left")
    save_plot(fig, "progressive.webp")


def thresholds():
    """Pillow の 2 段の閾値と、その前後の PNG をデコードした時の RSS のピーク。"""
    pil = rows("pillow.txt")
    default = pil["pillow_load_default"]
    unl = pil["pillow_load_unlimited"]
    warn, err = 89_478_485, 2 * 89_478_485
    fig, ax = plt.subplots(figsize=(7.6, 3.6))
    ax.axvspan(60, warn / 1e6, color=PALE_BLUE)
    ax.axvspan(warn / 1e6, err / 1e6, color=PALE_OCHRE)
    ax.axvspan(err / 1e6, 235, color=PALE_RED)
    ax.text(70, 920, "そのまま\nデコード", fontsize=8.5, color=BLUE, va="top")
    ax.text((warn + err) / 2e6, 920, "DecompressionBombWarning を出して\nデコードする", fontsize=8.5,
            color=OCHRE, ha="center", va="top")
    ax.text(207, 920, "Image.open で\nDecompressionBombError", fontsize=8.5, color=RED, ha="center", va="top")
    for side in (9000, 10000, 13000, 13400, 13500):
        f = f"png_rgba8_{side}.png"
        px = side * side / 1e6
        state, peak = default[f][3], default[f][1]
        if state == "OK":
            ax.scatter(px, peak, color=INK, s=36, zorder=3)
            dx, ha = (-8, "right") if side == 13000 else (6, "left")
            ax.annotate(f"{side}×{side}\n{peak:.0f} MB", (px, peak), xytext=(dx, -14), textcoords="offset points",
                        fontsize=7.8, ha=ha, va="top")
        else:
            ax.scatter(px, peak, color=RED, marker="X", s=50, zorder=3)
            ax.scatter(px, unl[f][1], facecolor="none", edgecolor=GRAYC, s=36, zorder=3)
    ax.text(207, 430, "13400×13400 と\n13500×13500\n\n× 止まった時の RSS\n○ MAX_IMAGE_PIXELS\n　 = None の時の RSS", fontsize=7.8,
            color=SUB, ha="center", va="center")
    ax.axvline(warn / 1e6, color=OCHRE, lw=1)
    ax.axvline(err / 1e6, color=RED, lw=1)
    ax.text(warn / 1e6 + 1, 790, f"MAX_IMAGE_PIXELS\n{warn:,}", fontsize=7.8, color=OCHRE, va="top")
    ax.text(err / 1e6 - 1, 790, f"2 × MAX_IMAGE_PIXELS\n{err:,}", fontsize=7.8, color=RED, va="top", ha="right")
    ax.set_xlim(60, 235)
    ax.set_ylim(0, 950)
    ax.set_xlabel("画素数（百万画素）")
    ax.set_ylabel("RSS のピーク（MB）")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("Pillow 13.0.0 の既定の MAX_IMAGE_PIXELS で RGBA の PNG を load した結果", fontsize=10, color=INK,
                 loc="left")
    save_plot(fig, "thresholds.webp")


def stop():
    """メモリの上限を超えた時の止まり方。cgroup の上限と、アドレス空間の上限。"""
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.6, 4.6)
    ax.axis("off")

    def box(x, y, w, h, text, fc, ec=SUB, fs=8.6, color=INK):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color)

    def arrow(x0, y0, x1, y1, color=SUB):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops={"arrowstyle": "-|>", "color": color, "lw": 1.2})

    ax.text(0.1, 4.3, "cgroup の上限（systemd-run -p MemoryMax）", fontsize=9.5, color=INK)
    box(0.1, 2.9, 2.2, 1.0, "デコードが\n画素配列に書き込む", PALE_BLUE)
    box(3.0, 2.9, 2.6, 1.0, "使ったメモリが上限に届き\n回収しても収まらない", PALE_OCHRE)
    box(6.3, 2.9, 3.6, 1.0, "カーネルの OOM killer が\nSIGKILL で止める（例外は出ない）", PALE_RED, color=RED)
    arrow(2.3, 3.4, 3.0, 3.4)
    arrow(5.6, 3.4, 6.3, 3.4)

    ax.text(0.1, 2.0, "アドレス空間の上限（prlimit --as、setrlimit の RLIMIT_AS）", fontsize=9.5, color=INK)
    box(0.1, 0.6, 2.2, 1.0, "画素配列を\n確保しようとする", PALE_BLUE)
    box(3.0, 0.6, 2.6, 1.0, "確保すると上限を超えるので\nmalloc・mmap が失敗する", PALE_OCHRE)
    box(6.3, 0.6, 3.6, 1.0, "プロセスの中でエラーになる\n（Pillow は MemoryError）", PALE_GREEN, color=GREEN)
    arrow(2.3, 1.1, 3.0, 1.1)
    arrow(5.6, 1.1, 6.3, 1.1)
    ax.text(0.1, -0.05, "cgroup は実際に使ったメモリ、アドレス空間は確保した量（スレッドのスタックなど、まだ使っていない分も含む）で数える。\n回収は、カーネルがファイルのキャッシュなどを捨ててメモリを空けること",
            fontsize=7.6, color=SUB)
    save_plot(fig, "stop.webp")


def _panel_box(ax, x, y, w, h, text, fc, ec=SUB, fs=8.4, color=INK, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc=fc, ec=ec, lw=1, ls=ls))
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color)


def formats():
    """ファイルに書かれた大きさと、ファイルに実際に入っているデータ。"""
    fig, axes = plt.subplots(1, 4, figsize=(9.2, 3.3))
    items = [
        ("GIF（35 バイト）", "論理画面 65535×65535", "フレームは 1×1 だけ"),
        ("SVG（140 バイト）", "width・height 100000", "10×10 の四角を 1 つ描く命令だけ"),
        ("PNG（74 バイト）", "ヘッダの幅と高さ 100000", "画素のデータはほぼ無い"),
        ("PNG（1.0 MB）", "画像は 1×1", "展開すると 1 GB になる zTXt"),
    ]
    for ax, (title, declared, actual) in zip(axes, items):
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        ax.axis("off")
        ax.text(5, 9.6, title, ha="center", fontsize=9.5, color=INK)
        if title.startswith("PNG（1.0"):
            _panel_box(ax, 1.0, 5.6, 1.2, 1.2, "", PALE_BLUE)
            ax.text(2.5, 6.2, "1×1 の画素", fontsize=7.8, color=SUB, va="center")
            _panel_box(ax, 1.0, 1.6, 8.0, 3.3, "テキストのチャンク\n（zTXt）", PALE_RED, color=RED)
            ax.text(5, 0.7, actual, ha="center", fontsize=7.8, color=RED)
            continue
        # 書かれた大きさの枠（破線）
        _panel_box(ax, 1.0, 1.6, 8.0, 7.0, "", "#ffffff", ec=GRAYC, ls="--")
        ax.text(5, 7.8, declared, ha="center", fontsize=7.8, color=SUB)
        if title.startswith("GIF"):
            _panel_box(ax, 1.2, 6.6, 0.5, 0.5, "", BLUE)
        elif title.startswith("SVG"):
            _panel_box(ax, 3.6, 3.6, 2.8, 2.6, "四角", PALE_BLUE, fs=8)
        else:
            ax.plot([1.0, 9.0], [7.2, 7.2], color=BLUE, lw=3)
        ax.text(5, 0.7, actual, ha="center", fontsize=7.8, color=INK)
    fig.text(0.5, 0.0, "破線の枠はファイルに書かれた大きさ。色の付いた部分がファイルに実際に入っているデータ（大きさは縮尺どおりではない）",
             ha="center", fontsize=7.8, color=SUB)
    save_plot(fig, "formats.webp")


def stream():
    """画像の全体を持つ処理と、数行ずつデコードして縮小する処理で、メモリに置く範囲の違い。"""
    fig, axes = plt.subplots(1, 3, figsize=(9.2, 3.6))
    titles = [
        ("Pillow の load", "デコードした行を全て持ち続ける。\nメモリは画素数に比例する"),
        ("libvips の thumbnail", "数行ずつデコードして縮小し、\n縮小した行から捨てる"),
        ("インターレースの PNG・\nプログレッシブの JPEG", "最後の回・スキャンまで揃わない行が\nあるので、thumbnail でも全体を持つ"),
    ]
    rows_n = 12
    for i, (ax, (title, note)) in enumerate(zip(axes, titles)):
        ax.set_xlim(0, 10)
        ax.set_ylim(-3.2, 13.5)
        ax.axis("off")
        ax.text(5, 13.3, title, ha="center", va="top", fontsize=9.5, color=INK)
        for r in range(rows_n):
            y = 11 - r * 0.85
            if i == 0:
                fc = PALE_RED if r < 8 else "#ffffff"
            elif i == 1:
                fc = "#eeeeee" if r < 6 else (PALE_GREEN if r < 8 else "#ffffff")
            else:
                fc = PALE_RED
            ax.add_patch(plt.Rectangle((1.5, y - 0.75), 7.0, 0.75, facecolor=fc, edgecolor=LINE, lw=0.6))
        if i == 1:
            ax.annotate("", (9.4, 11 - 6 * 0.85 - 0.4), (9.4, 11 - 7.6 * 0.85),
                        arrowprops={"arrowstyle": "<-", "color": GREEN, "lw": 1.2})
        ax.text(5, -0.9, note, ha="center", va="top", fontsize=8, color=SUB)
    h = [plt.Rectangle((0, 0), 1, 1, fc=PALE_RED, ec=LINE, label="メモリに置いている行"),
         plt.Rectangle((0, 0), 1, 1, fc=PALE_GREEN, ec=LINE, label="デコード中の数行"),
         plt.Rectangle((0, 0), 1, 1, fc="#eeeeee", ec=LINE, label="縮小して捨てた行"),
         plt.Rectangle((0, 0), 1, 1, fc="#ffffff", ec=LINE, label="まだデコードしていない行")]
    fig.legend(handles=h, loc="lower center", ncol=4, fontsize=8, frameon=False, bbox_to_anchor=(0.5, -0.04))
    save_plot(fig, "stream.webp")


def magick_flow():
    """Ubuntu の policy.xml の上限で、作ったファイルがどの段階で止まったか。"""
    mg = rows("magick.txt")["magick_resize"]
    fig, ax = plt.subplots(figsize=(9.2, 3.4))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 5)
    ax.axis("off")
    stages_ = [
        (0.2, "ヘッダの検査", "width・height の上限 32KP\nと PNG のヘッダの値", PALE_BLUE),
        (4.2, "ピクセルキャッシュの確保", "memory・map・area・disk\nの上限で置き場所を決める", PALE_BLUE),
        (8.2, "デコードと縮小", "", PALE_GREEN),
    ]
    for x, title, sub, fc in stages_:
        _panel_box(ax, x, 3.0, 3.6, 1.5, f"{title}\n{sub}" if sub else title, fc, fs=8.6)
    ax.annotate("", (4.2, 3.75), (3.8, 3.75), arrowprops={"arrowstyle": "-|>", "color": SUB})
    ax.annotate("", (8.2, 3.75), (7.8, 3.75), arrowprops={"arrowstyle": "-|>", "color": SUB})
    ax.text(2.0, 2.5, "SVG 100000×100000\n→ width or height exceeds limit\n\nPNG ヘッダだけ 100000×100000\n→ Invalid IHDR data",
            ha="center", va="top", fontsize=8, color=RED)
    ax.text(6.0, 2.5, "PNG・JPEG 20000×20000\n→ cache resources exhausted\n（グレーの PNG は 800 MB を\nディスクに置こうとして止まった。\n理由は確かめていない）",
            ha="center", va="top", fontsize=8, color=RED)
    w = mg["webp_16383.webp"]
    ax.text(10.0, 2.5, f"WebP 16383×16383 は通った\nピクセルキャッシュは 1.5 GB を\nディスクのファイルに割り当てた\nメモリマップに置き、\nコマンド全体で {w[2]:.1f} 秒、RSS {w[1] / 1024:.1f} GB",
            ha="center", va="top", fontsize=8, color=BLUE)
    ax.set_title("Ubuntu 26.04 の ImageMagick 7.1.2 で -resize 256x256 を実行した結果", fontsize=10, color=INK, loc="left")
    save_plot(fig, "magick_flow.webp")


def rss_animation():
    """同じ PNG を Pillow の load と libvips の thumbnail で処理した時の RSS（10 ms ごとの実測を 0.25 倍速）。"""
    S = 2
    W, H = 900, 430
    jp = lambda size: ImageFont.truetype(CJK, int(size * S), index=0)  # noqa: E731
    f_big, f_mid, f_small = jp(17), jp(14), jp(12.5)
    hexc = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    series = []
    for name, label, color in [
        ("series_pillow.tsv", "Pillow の load（アドレス空間の上限 3GB）", BLUE),
        ("series_vips.tsv", "libvips の thumbnail", GREEN),
        ("series_pillow_as1g.tsv", "Pillow の load（アドレス空間の上限 1GB）", RED),
    ]:
        pts = [tuple(map(float, x.split("\t"))) for x in (OUT / name).read_text().splitlines()]
        series.append((label, hexc(color), pts))
    end = {}
    for label, _, pts in series:
        end[label] = pts[-1][0]
    res = rows("series.txt")
    status = {
        series[0][0]: f"終了（ピーク {res['series_pillow_load']['png_rgba8_20000.png'][1]:,.0f} MB）",
        series[1][0]: f"終了（ピーク {res['series_vips_thumbnail']['png_rgba8_20000.png'][1]:,.0f} MB）",
        series[2][0]: "MemoryError で止まった",
    }
    tmax = max(end.values())
    T1 = 3.4
    ink, sub, grey = hexc(INK), hexc(SUB), hexc("#bbbbbb")
    px0, px1, py0, py1 = 90, 600, 95, 375  # グラフの枠
    ymax = 1700.0

    def X(t):
        return px0 + (px1 - px0) * t / T1

    def Y(v):
        return py1 - (py1 - py0) * v / ymax

    times = [round(0.05 * i, 2) for i in range(int(T1 / 0.05) + 1)]
    frames, durs = [], []
    for t in times:
        im = Image.new("RGB", (W * S, H * S), "white")
        d = ImageDraw.Draw(im)

        def T(xy, s, font, fill=ink, anchor="la"):
            d.text((xy[0] * S, xy[1] * S), s, font=font, fill=fill, anchor=anchor)

        T((20, 14), f"経過 {t:.2f} 秒", f_big)
        T((160, 18), "（10 ms ごとに測った RSS を 0.25 倍速で再生）", f_small, sub)
        T((20, 46), "20000×20000、RGBA の PNG（1.5 MB）を処理する", f_mid)
        # 時間の帯
        d.line([(px0 * S, 80 * S), (px1 * S, 80 * S)], fill=grey, width=3 * S)
        d.line([(px0 * S, 80 * S), (X(min(t, tmax)) * S, 80 * S)], fill=ink, width=3 * S)
        # 軸
        d.line([(px0 * S, py1 * S), (px1 * S, py1 * S)], fill=sub, width=S)
        d.line([(px0 * S, py0 * S), (px0 * S, py1 * S)], fill=sub, width=S)
        for v in (0, 500, 1000, 1500):
            d.line([(px0 * S, Y(v) * S), (px1 * S, Y(v) * S)], fill=hexc("#eeeeee"), width=S)
            T((px0 - 8, Y(v)), f"{v}", f_small, sub, anchor="rm")
        for s_ in (0, 1, 2, 3):
            T((X(s_), py1 + 8), f"{s_} 秒", f_small, sub, anchor="ma")
        T((24, py0 - 20), "RSS（MB）", f_small, sub)
        # 線
        for i, (label, col, pts) in enumerate(series):
            shown = [(X(a), Y(b)) for a, b in pts if a <= t and b > 0]
            if len(shown) >= 2:
                d.line([(x * S, y * S) for x, y in shown], fill=col, width=3 * S)
            ly = 130 + i * 78
            T((630, ly), label, f_small, col)
            cur = [b for a, b in pts if a <= t]
            if t >= end[label]:
                T((630, ly + 22), status[label], f_mid, col)
            elif cur:
                T((630, ly + 22), f"{cur[-1]:,.0f} MB", f_mid, col)
            else:
                T((630, ly + 22), "起動中", f_mid, sub)
        frames.append(im.resize((W, H), Image.LANCZOS))
        durs.append(200)
    durs[-1] = 3000
    frames[0].save(IMG / "rss_animation.webp", "WEBP", save_all=True, append_images=frames[1:],
                   duration=durs, loop=0, quality=75, method=6, minimize_size=True)
    print("rss_animation.webp", len(frames), sum(durs) / 1000, "s")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    cover()
    stages()
    progressive()
    thresholds()
    formats()
    stream()
    magick_flow()
    stop()
    rss_animation()
