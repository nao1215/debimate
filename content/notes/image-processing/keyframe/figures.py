"""Keyframe のノートの図（WebP）を作る。

lab/output/ の結果と lab/clips/ の動画を読む。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/keyframe/lab
    uv run python make_clips.py
    uv run python measure.py > output/measure.txt
    uv run python gop.py > output/gop.txt
    uv run python trace.py > output/trace.txt
    uv run python cut.py > output/cut.txt
    uv run python ../figures.py
"""

import io
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab"
OUT = LAB / "output"
IMG = HERE / "images"
sys.path.insert(0, str(LAB))

INK, SUB, LINE, BG = "#1f1f1f", "#666666", "#c8c8c8", "#ffffff"
RED, BLUE, GRAY, OCHRE, GREEN = "#c0392b", "#2f5f8f", "#9a9a9a", "#b7791f", "#3d7a4f"
TYPE_COLOR = {"I": RED, "P": BLUE, "B": GRAY}
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
S = 2  # Pillow の図は 2 倍で描いて縮める
FPS = 24

font_manager.fontManager.addfont(CJK)
plt.rcParams.update({
    "font.family": font_manager.FontProperties(fname=CJK).get_name(),
    "font.size": 11,
    "axes.edgecolor": SUB,
    "axes.labelcolor": INK,
    "xtick.color": SUB,
    "ytick.color": SUB,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else CJK, size * S)


def save_plt(fig, name):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor=BG, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    Image.open(buf).convert("RGB").save(IMG / name, "WEBP", quality=90, method=6)


def save_pil(img, name):
    img = img.resize((img.width // S, img.height // S), Image.LANCZOS)
    img.save(IMG / name, "WEBP", quality=90, method=6)


def section(name):
    lines, on = [], False
    for line in (OUT / "measure.txt").read_text().splitlines():
        if line.startswith("#"):
            on = line.startswith(f"# {name}")
            continue
        if on:
            lines.append(line.split())
    return lines


FRAMES = [(int(n), t, k == "1", int(s)) for n, t, k, s in section("frames")]
KEYS = [n for n, _, k, _ in FRAMES if k]


def diff():
    """隣り合う 2 コマ（元の動画の 80 秒目、本記事の動画のコマ 480・481）と、その差。"""
    import av
    import numpy as np
    src = next((LAB / "source").glob("*.mov"))
    with av.open(str(src)) as c:
        s = c.streams.video[0]
        c.seek(int(79.5 / s.time_base), stream=s)
        fr = []
        for f in c.decode(s):
            if float(f.pts * s.time_base) >= 79.99:
                fr.append(f.to_ndarray(format="rgb24"))
            if len(fr) == 2:
                break
    a, b = (x.astype(int) for x in fr)
    dd = np.abs(a - b).mean(axis=2)
    small = (dd < 16).mean()
    diff_img = Image.fromarray(np.clip(dd * 4, 0, 255).astype(np.uint8)).convert("RGB")
    tw, gap = 290 * S, 16 * S
    th = int(tw * 720 / 1280)
    W, H = 3 * tw + 2 * gap + 48 * S, th + 110 * S
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    caps = ["あるコマ", "次のコマ（1/24 秒後）", "2 コマの差（4 倍に強めて表示）"]
    for i, im in enumerate([Image.fromarray(fr[0]), Image.fromarray(fr[1]), diff_img]):
        x = 24 * S + i * (tw + gap)
        img.paste(im.resize((tw, th), Image.LANCZOS), (x, 24 * S))
        d.text((x, 24 * S + th + 10 * S), caps[i], font=font(13), fill=INK)
    d.text((24 * S, 24 * S + th + 40 * S),
           f"黒い部分は 2 コマで色がほぼ同じ画素。差が 16 未満（0〜255 の中で）の画素は全体の {small * 100:.0f}%",
           font=font(12), fill=SUB)
    save_pil(img, "diff.webp")
    return small


def sizes():
    fig, ax = plt.subplots(figsize=(10, 3.6))
    for t in "BPI":
        xs = [n / FPS for n, tt, k, _ in FRAMES if tt == t and (t != "I" or k)]
        ys = [s / 1000 for _, tt, k, s in FRAMES if tt == t and (t != "I" or k)]
        label = {"I": "I フレーム（キーフレーム）", "P": "P フレーム", "B": "B フレーム"}[t]
        ax.bar(xs, ys, width=(4 if t == "I" else 1.4) / FPS, color=TYPE_COLOR[t], label=label)
    nk = [(n / FPS, s / 1000) for n, tt, k, s in FRAMES if tt == "I" and not k]
    ax.bar([x for x, _ in nk], [y for _, y in nk], width=4 / FPS, color="#f2b8b0", edgecolor=RED,
           linewidth=0.6, label="I フレーム（キーフレームでない）")
    ax.set_xlim(0, 60)
    ax.set_xlabel("動画の位置（秒）")
    ax.set_ylabel("1 コマのデータ量（KB）")
    h, lab = ax.get_legend_handles_labels()
    order_ = [2, 3, 1, 0]
    ax.legend([h[i] for i in order_], [lab[i] for i in order_], frameon=False, loc="lower right",
              bbox_to_anchor=(1, 1.0), ncol=4, fontsize=10)
    save_plt(fig, "sizes.webp")


def box(d, x, y, w, h, fill, outline, text, f, color=INK):
    d.rounded_rectangle((x, y, x + w, y + h), radius=6 * S, fill=fill, outline=outline, width=2 * S)
    tw = d.textlength(text, font=f)
    d.text((x + (w - tw) / 2, y + h / 2), text, font=f, fill=color, anchor="lm")


def arrow(d, x0, y0, x1, y1, color, width=2):
    d.line((x0, y0, x1, y1), fill=color, width=width * S)
    import math
    a = math.atan2(y1 - y0, x1 - x0)
    L = 9 * S
    pts = [(x1, y1), (x1 - L * math.cos(a - 0.45), y1 - L * math.sin(a - 0.45)),
           (x1 - L * math.cos(a + 0.45), y1 - L * math.sin(a + 0.45))]
    d.polygon(pts, fill=color)


def curve(d, xa, xb, y, up, color):
    """xa から xb へ、上（up）か下に膨らむ曲線の矢印。"""
    import math
    hgt = (28 + abs(xb - xa) / S * 0.18) * S * (-1 if up else 1)
    pts = []
    for i in range(41):
        t = i / 40
        x = xa + (xb - xa) * t
        pts.append((x, y + hgt * 4 * t * (1 - t)))
    d.line(pts, fill=color, width=2 * S)
    (xp, yp), (xq, yq) = pts[-3], pts[-1]
    a = math.atan2(yq - yp, xq - xp)
    L = 9 * S
    d.polygon([(xq, yq), (xq - L * math.cos(a - 0.45), yq - L * math.sin(a - 0.45)),
               (xq - L * math.cos(a + 0.45), yq - L * math.sin(a + 0.45))], fill=color)


def refs():
    """表示順に並べた先頭 9 コマと、参照するコマへの矢印。"""
    types = [t for _, t, _, _ in FRAMES[:9]]
    W, H = 900 * S, 400 * S
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    fill = {"I": "#f6dcd8", "P": "#dbe5f0", "B": "#ececec"}
    x0, y, w, h, gap = 70 * S, 170 * S, 72 * S, 60 * S, 18 * S
    cx = []
    for i, t in enumerate(types):
        x = x0 + i * (w + gap)
        box(d, x, y, w, h, fill[t], TYPE_COLOR[t], f"{t}{i}", font(18, mono=True))
        cx.append(x + w / 2)
    anchors = [i for i, t in enumerate(types) if t in "IP"]
    for i, t in enumerate(types):
        if t == "P":
            prev = max(a for a in anchors if a < i)
            curve(d, cx[i] - 6 * S, cx[prev] + 6 * S, y - 4 * S, True, BLUE)
        if t == "B" and i in (2, 6):
            prev = max(a for a in anchors if a < i)
            nxt = min(a for a in anchors if a > i)
            curve(d, cx[i] - 4 * S, cx[prev] + 4 * S, y + h + 4 * S, False, GRAY)
            curve(d, cx[i] + 4 * S, cx[nxt] - 4 * S, y + h + 4 * S, False, GRAY)
    d.text((24 * S, 22 * S), "参照の模式例。表示する順に並べたコマと、デコードに使うコマ（矢印の先）", font=font(15), fill=INK)
    d.text((24 * S, 56 * S), "I：1 コマだけでデコードできる　P：前の I・P との差　B：前後の I・P との差",
           font=font(13), fill=SUB)
    d.text((24 * S, 346 * S), "下の矢印は B2・B6 の例。ほかの B も同じように前後の I・P を参照する", font=font(11), fill=SUB)
    d.text((24 * S, 368 * S), "実際にどのコマを参照するかはエンコーダーが選び、B が別の B を参照することもある",
           font=font(11), fill=SUB)
    save_pil(img, "refs.webp")


def idr():
    """キーフレーム（IDR）の I と、キーフレームでない I の違い。"""
    W, H = 900 * S, 430 * S
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    fill = {"I": "#f6dcd8", "P": "#dbe5f0", "B": "#ececec"}
    w, h, gap = 66 * S, 50 * S, 14 * S
    rows = [("キーフレームの I（IDR）", 140 * S, False), ("キーフレームでない I", 320 * S, True)]
    seq = ["P", "B", "P", "I", "B", "B", "P"]
    d.text((24 * S, 20 * S), "I より後ろのコマが、I より前のコマを参照できるか（表示する順に並べた）", font=font(15), fill=INK)
    for name, y, ok in rows:
        d.text((24 * S, y + h / 2), name, font=font(14), fill=INK, anchor="lm")
        x0 = 250 * S
        cx = []
        for i, t in enumerate(seq):
            x = x0 + i * (w + gap)
            box(d, x, y, w, h, fill[t], TYPE_COLOR[t], t, font(17, mono=True))
            cx.append(x + w / 2)
        # 後ろの B（5 番目）から、I より前の P（3 番目）へ
        color = BLUE if ok else GRAY
        curve(d, cx[5], cx[2], y - 4 * S, True, color)
        mid = (cx[5] + cx[2]) / 2
        if ok:
            d.text((mid, y - 90 * S), "参照できる", font=font(13), fill=BLUE, anchor="mm")
            d.text((x0, y + h + 22 * S), "この I から始めると、矢印の先のコマが無いので後ろの B を作れない",
                   font=font(12), fill=SUB)
        else:
            d.text((mid, y - 58 * S), "×", font=font(22), fill=RED, anchor="mm")
            d.text((mid + 20 * S, y - 76 * S), "参照できない", font=font(13), fill=RED, anchor="lm")
            d.text((x0, y + h + 22 * S), "この I から始めれば、後ろのコマは全て作れる", font=font(12), fill=SUB)
    save_pil(img, "idr.webp")


def order():
    """ファイルに並ぶ順（デコードする順）と表示する順。"""
    pk = [(int(p), int(dd)) for p, dd, _, _ in section("packets")][:9]
    types = {n: t for n, t, _, _ in FRAMES}
    W, H = 900 * S, 300 * S
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    fill = {"I": "#f6dcd8", "P": "#dbe5f0", "B": "#ececec"}
    x0, w, h, gap = 170 * S, 64 * S, 52 * S, 14 * S
    y_file, y_show = 70 * S, 200 * S
    d.text((24 * S, y_file + h / 2), "ファイルの順", font=font(14), fill=INK, anchor="lm")
    d.text((24 * S, y_file + h / 2 + 22 * S), "（デコードする順）", font=font(11), fill=SUB, anchor="lm")
    d.text((24 * S, y_show + h / 2), "表示する順", font=font(14), fill=INK, anchor="lm")
    show_x = {}
    for i in range(9):
        x = x0 + i * (w + gap)
        show_x[i] = x + w / 2
        box(d, x, y_show, w, h, fill[types[i]], TYPE_COLOR[types[i]], f"{types[i]}{i}", font(15, mono=True))
    for i, (pts, _) in enumerate(pk):
        x = x0 + i * (w + gap)
        box(d, x, y_file, w, h, fill[types[pts]], TYPE_COLOR[types[pts]], f"{types[pts]}{pts}", font(15, mono=True))
        if pts in show_x:
            arrow(d, x + w / 2, y_file + h + 4 * S, show_x[pts], y_show - 6 * S, LINE if pts == i else SUB)
    d.text((x0, 22 * S), "P4 は B1〜B3 より先にファイルに入る。B1〜B3 は P4 を参照するので、P4 を先にデコードする",
           font=font(12), fill=SUB)
    save_pil(img, "order.webp")


def sawtooth():
    rows = [list(map(float, r)) for r in section("seek")]
    xs = [r[0] / FPS for r in rows]
    fig, ax = plt.subplots(figsize=(10, 3.8))
    for k in KEYS:
        ax.axvline(k / FPS, color=RED, lw=0.8, ls=(0, (2, 3)), alpha=0.7)
    ax.plot(xs, [r[3] for r in rows], color=BLUE, lw=1.6, label="正確なシーク（目的のコマまでデコード）")
    ax.plot(xs, [r[5] for r in rows], color=OCHRE, lw=1.6, label="キーフレームへのシーク")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, None)
    ax.set_xlabel("シーク先の位置（秒）。赤い点線はキーフレームの位置")
    ax.set_ylabel("目的のコマを受け取るまで（ms）")
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    save_plt(fig, "sawtooth.webp")


GOP_LABEL = {"1": "毎コマ", "12": "0.5 秒", "24": "1 秒", "48": "2 秒", "120": "5 秒", "240": "10 秒", "480": "20 秒"}


def gop():
    rows = [r.split() for r in (OUT / "gop.txt").read_text().splitlines() if not r.startswith("#")]
    rows = [r for r in rows if r[0] != "default"]
    labels = [GOP_LABEL[r[0]] for r in rows]
    size = [int(r[1]) / 1e6 for r in rows]
    mean = [float(r[2]) for r in rows]
    mx = [float(r[3]) for r in rows]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8))
    xs = range(len(rows))
    a1.bar(xs, size, color=BLUE)
    for x, v in zip(xs, size):
        a1.text(x, v + 0.8, f"{v:.1f}", ha="center", fontsize=9, color=INK)
    a1.set_xticks(list(xs), labels)
    a1.set_xlabel("キーフレームの間隔")
    a1.set_ylabel("ファイルの大きさ（MB）")
    a1.set_title("容量", loc="left", color=INK, fontsize=12)
    a2.plot(xs, mx, color=RED, marker="o", lw=1.6, label="最も遅いシーク先")
    a2.plot(xs, mean, color=BLUE, marker="o", lw=1.6, label="平均")
    a2.set_xticks(list(xs), labels)
    a2.set_xlabel("キーフレームの間隔")
    a2.set_ylabel("正確なシークの時間（ms）")
    a2.set_title("正確なシーク", loc="left", color=INK, fontsize=12)
    a2.legend(frameon=False, loc="upper left")
    fig.tight_layout(w_pad=3)
    save_plt(fig, "gop.webp")


def seek_animation():
    lines = (OUT / "trace.txt").read_text().splitlines()
    key_ms = float(lines[0].split("ms=")[1])
    trace = [(int(a), int(b), float(c)) for a, b, c in (ln.split() for ln in lines[2:])]
    first, target = trace[0][1], trace[-1][1]
    total = trace[-1][2]
    SLOW = 20  # 実時間の 1/20 の速さで再生する
    W, H = 900 * S, 380 * S
    f_title, f_lab, f_small, f_num = font(19), font(16), font(14), font(20, mono=True)
    x0, x1 = 180 * S, 870 * S
    span = target - first + 1
    cw = (x1 - x0) / span

    def draw(now):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.text((24 * S, 18 * S), f"コマ {target}（{target / FPS:.2f} 秒）へシークする。直前のキーフレームはコマ {first}",
               font=f_title, fill=INK)
        # 経過時間の帯
        bx0, bx1, by = 180 * S, 870 * S, 66 * S
        d.rectangle((bx0, by, bx1, by + 12 * S), fill="#eeeeee")
        tmax = total * 1.05
        d.rectangle((bx0, by, bx0 + (bx1 - bx0) * min(now, tmax) / tmax, by + 12 * S), fill="#9db7d1")
        d.text((24 * S, by + 6 * S), "経過時間", font=f_lab, fill=INK, anchor="lm")
        d.text((bx1, by + 22 * S), f"{now:6.1f} ms（実時間の 1/{SLOW} の速さで再生）", font=f_small, fill=SUB, anchor="ra")
        lanes = [("キーフレームへの", "シーク", 136 * S), ("正確なシーク", "", 250 * S)]
        for i, (a, b, y) in enumerate(lanes):
            d.text((24 * S, y + 10 * S), a, font=f_lab, fill=INK, anchor="lm")
            if b:
                d.text((24 * S, y + 30 * S), b, font=f_lab, fill=INK, anchor="lm")
            for j in range(span):
                x = x0 + j * cw
                d.rectangle((x, y, x + cw - 1, y + 40 * S), fill="#f3f3f3")
            if i == 0:
                if now >= key_ms:
                    d.rectangle((x0, y, x0 + cw, y + 40 * S), fill=RED)
                    d.text((x0, y + 48 * S), f"{key_ms:.0f} ms でコマ {first} を受け取る（目的の位置より "
                           f"{(target - first) / FPS:.1f} 秒前）", font=f_small, fill=INK)
            else:
                done = [t for t in trace if t[2] <= now]
                for _, n, _ in done:
                    x = x0 + (n - first) * cw
                    d.rectangle((x, y, x + cw - 1, y + 40 * S), fill=RED if n == first else BLUE)
                if done and done[-1][1] == target:
                    d.text((x0, y + 50 * S), f"{total:.0f} ms でコマ {target} を受け取る（{len(trace)} コマを受け取り、"
                           f"使うのは最後の 1 コマ）", font=f_small, fill=INK)
                elif done:
                    d.text((x0, y + 50 * S), f"受け取ったコマ {len(done)}", font=f_small, fill=SUB)
        d.text((x0, 356 * S), f"コマ {first}", font=f_small, fill=SUB, anchor="lm")
        d.text((x1, 356 * S), f"コマ {target}", font=f_small, fill=SUB, anchor="rm")
        return img.resize((W // S, H // S), Image.LANCZOS)

    step = 4.0  # ms（実時間）。1/20 の速さで 80ms ごとのコマになる
    frames, t = [], 0.0
    while t < total + step:
        frames.append(draw(min(t, total)))
        t += step
    durations = [int(step * SLOW)] * len(frames)
    durations[-1] = 3500
    frames.insert(0, draw(0.0))
    durations.insert(0, 1000)
    frames[0].save(IMG / "seek.webp", "WEBP", save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, quality=80, method=6)


def cut():
    """-c copy で切った動画に入ったコマ。元の動画のコマの番号で示す。"""
    import av
    W, H = 900 * S, 420 * S
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    first_key, start, end_copy = 271, 288, 385
    x0, x1 = 60 * S, 860 * S
    lo, hi = 260, 300
    cw = (x1 - x0) / (hi - lo)
    keys = set(KEYS)
    d.text((24 * S, 18 * S), "12 秒（コマ 288）から -c copy で切り出した動画に入ったコマ（コマ 260〜299 を拡大）",
           font=font(14), fill=INK)
    rows = [("元の動画", 70 * S), ("-c copy で切った動画", 160 * S)]
    for name, y in rows:
        d.text((x0, y - 8 * S), name, font=font(12), fill=INK, anchor="lb")
        for n in range(lo, hi):
            x = x0 + (n - lo) * cw
            if name == "元の動画":
                c = RED if n in keys else "#dddddd"
            elif n < first_key:
                c = "#ffffff"
            elif n < start:
                c = "#f0b8b0" if n == first_key else "#e8cfa0"
            else:
                c = BLUE
            d.rectangle((x + 1, y, x + cw - 1, y + 30 * S), fill=c, outline="#bbbbbb" if c == "#ffffff" else None)
    xs = x0 + (start - lo) * cw
    xk = x0 + (first_key - lo) * cw
    d.line((xs, 50 * S, xs, 200 * S), fill=INK, width=2 * S)
    d.text((xs + 4 * S, 200 * S), "指定した開始位置（コマ 288）", font=font(11), fill=INK)
    d.text((xk, 200 * S), "キーフレーム（コマ 271）", font=font(11), fill=RED, anchor="ra")
    d.text((x0, 228 * S), "薄い赤の 271 と黄色の 272〜287 は、288 をデコードするために入る。MP4 の edit list で「再生は 288 から」と指定される",
           font=font(11), fill=SUB)
    # edit list に従うプレーヤーと無視するプレーヤーが最初に出す絵
    with av.open(str(LAB / "clips" / "cut_copy.mp4"), options={"ignore_editlist": "1"}) as c:
        ign = next(c.decode(video=0)).to_image()
    with av.open(str(LAB / "clips" / "cut_copy.mp4")) as c:
        hon = next(c.decode(video=0)).to_image()
    tw = 380 * S
    for i, (im, cap) in enumerate([(hon, "edit list に従う：最初の絵はコマ 288"),
                                   (ign, "edit list を無視する：最初の絵はコマ 271")]):
        th = im.resize((tw, int(tw * im.height / im.width)), Image.LANCZOS)
        th = th.crop((0, 0, tw, 130 * S))
        x = 60 * S + i * (tw + 40 * S)
        img.paste(th, (x, 262 * S))
        d.text((x, 398 * S), cap, font=font(12), fill=INK)
    save_pil(img, "cut.webp")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    print("diff: under 16 =", diff())
    sizes()
    refs()
    idr()
    order()
    sawtooth()
    gop()
    seek_animation()
    cut()
