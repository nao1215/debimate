#!/usr/bin/env python3
"""アドレスポイズニングのノートの図を lab の実験結果から作る。

Run: python3 content/notes/blockchain-systems/address-poisoning/figures.py
入力: lab/vanity/output/（bench.json・runs.jsonl）、lab/chain/output/results.json
出力: images/ の WebP。
事件の時刻は Ethereum のブロックの時刻（UTC）。
"""
import json
import math
import os
import statistics

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "images")
LAB = os.path.join(HERE, "lab")

JP = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
INK, SUB, LINE = "#1f1f1f", "#666666", "#bdbdbd"
FILL, PALE = "#f2f2f2", "#eaf1f5"
RED, RED_PALE = "#d64545", "#fbe3e3"
GREEN, GREEN_PALE = "#3b7d4f", "#e3f1e6"
BLUE, BLUE_PALE = "#2f6690", "#e2edf5"
AMBER, AMBER_PALE = "#b7791f", "#fbf0dc"
GHOST = "#c8c8c8"
S = 2  # 2 倍で描いて縮める


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else JP, size * S)


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * S, h * S), "#ffffff")
        self.d = ImageDraw.Draw(self.im)

    def text(self, x, y, s, size=14, color=INK, mono=False, anchor="la"):
        self.d.text((x * S, y * S), s, font=font(size, mono), fill=rgb(color), anchor=anchor)

    def box(self, x, y, w, h, fill="#ffffff", outline=LINE, width=1, r=8):
        self.d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], radius=r * S,
                                 fill=rgb(fill) if fill else None,
                                 outline=rgb(outline) if outline else None, width=width * S)

    def rect(self, x, y, w, h, fill, outline=None):
        self.d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=rgb(fill),
                         outline=rgb(outline) if outline else None, width=S)

    def line(self, pts, color=SUB, width=2):
        self.d.line([(x * S, y * S) for x, y in pts], fill=rgb(color), width=width * S)

    def arrow(self, x1, y1, x2, y2, color=SUB, width=2):
        self.line([(x1, y1), (x2, y2)], color, width)
        if x2 != x1:
            k = 1 if x2 > x1 else -1
            self.d.polygon([(x2 * S, y2 * S), ((x2 - 9 * k) * S, (y2 - 5) * S), ((x2 - 9 * k) * S, (y2 + 5) * S)],
                           fill=rgb(color))
        else:
            k = 1 if y2 > y1 else -1
            self.d.polygon([(x2 * S, y2 * S), ((x2 - 5) * S, (y2 - 9 * k) * S), ((x2 + 5) * S, (y2 - 9 * k) * S)],
                           fill=rgb(color))

    def badge(self, x, y, n, color=RED):
        self.d.ellipse([(x - 11) * S, (y - 11) * S, (x + 11) * S, (y + 11) * S], fill=rgb(color))
        self.text(x, y + 1, str(n), size=13, color="#ffffff", anchor="mm")

    def final(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)




def save_webp(im, name):
    im.save(os.path.join(IMG, name), "WEBP", quality=90, method=6)


# ---------------------------------------------------------------- 1. 2 つの事件の時系列

CASES = [
    # (見出し, [(テスト送金からの秒, 時刻, 出来事, 色)])
    ("2024 年 5 月 3 日 WBTC（約 6,800 万ドル）", [
        (0, "09:14:47", "テスト送金 0.05 ETH", BLUE),
        (168, "09:17:35", "偽トークン「ETH」で 0.05", RED),
        (192, "09:17:59", "偽アドレスから 0 ETH", RED),
        (4608, "10:31:35", "1,155 WBTC を偽アドレスへ", INK),
    ]),
    ("2025 年 12 月 19 日 USDT（約 5,000 万ドル）", [
        (0, "15:06:47", "テスト送金 50 USDT", BLUE),
        (204, "15:10:11", "0 USDT の transferFrom", RED),
        (828, "15:20:35", "偽アドレスから 0.005 USDT", RED),
        (1572, "15:32:59", "49,999,950 USDT を偽アドレスへ", INK),
    ]),
]


def cases_figure():
    W, H = 1000, 470
    c = Canvas(W, H)
    c.text(24, 16, "2 つの事件で、テスト送金から被害までに起きたこと（時刻は UTC）", size=17)
    x0, x1, tmax = 60, 960, 80 * 60
    X = lambda t: x0 + (x1 - x0) * t / tmax
    for i, (title, ev) in enumerate(CASES):
        top = 62 + i * 190
        y = top + 50
        c.text(x0 - 20, top, title, size=15, color=INK)
        c.line([(x0, y), (x1, y)], LINE, 2)
        c.rect(X(0), y - 5, X(ev[1][0]) - X(0), 10, RED_PALE)
        for j, (t, hm, label, col) in enumerate(ev):
            x = X(t)
            # 重なる点は上下にずらす
            yy = y - 16 if (j % 2 and ev[j][0] - ev[j - 1][0] < 120) else y
            if j == 2 and i == 0:
                yy = y + 16
            c.badge(x, yy, j + 1, col)
        for j, (t, hm, label, col) in enumerate(ev):
            lx = x0 - 20 + (j % 2) * 460
            ly = y + 34 + (j // 2) * 28
            c.badge(lx + 10, ly + 10, j + 1, col)
            c.text(lx + 28, ly, f"{hm}  {label}", size=14, color=INK)
    yb = H - 40
    c.line([(x0, yb), (x1, yb)], LINE, 1)
    for m in range(0, 81, 10):
        c.line([(X(m * 60), yb - 5), (X(m * 60), yb + 5)], SUB, 1)
        c.text(X(m * 60), yb + 9, f"{m} 分", size=12, color=SUB, anchor="ma")
    c.text(x1, yb - 24, "テスト送金からの経過時間（上の 2 本の線と共通）", size=12, color=SUB, anchor="ra")
    save_webp(c.final(), "cases.webp")


# ---------------------------------------------------------------- 2. 一致させる桁数と探す時間

def human(sec):
    for unit, n in (("年", 365 * 86400), ("日", 86400), ("時間", 3600), ("分", 60), ("秒", 1)):
        if sec >= n:
            v = sec / n
            return f"{v:,.0f} {unit}" if v >= 10 else f"{v:.1f} {unit}"
    return f"{sec * 1000:.0f} ミリ秒"


def vanity_figure():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    font_manager.fontManager.addfont(JP)
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=JP).get_name()

    bench = [json.loads(l) for l in open(os.path.join(LAB, "vanity", "output", "bench.json"))]
    rate = next(b["per_second"] for b in bench if b["workers"] > 1)
    runs = [json.loads(l) for l in open(os.path.join(LAB, "vanity", "output", "runs.jsonl"))]
    many = [json.loads(l) for l in open(os.path.join(LAB, "vanity", "output", "runs_many.jsonl"))]
    gpu = 516_437_000  # 論文の Table 6、Profanity2 を RTX 8000 で動かした値

    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
    ds = list(range(4, 21))
    ax.plot(ds, [16 ** d / rate for d in ds], color=BLUE, lw=2, label=f"自分の CPU で 1 件を狙う（期待値、毎秒 {rate / 1e4:,.0f} 万個）")
    ax.plot(ds, [16 ** d / gpu for d in ds], color=AMBER, lw=2, ls="--", label="論文の GPU で 1 件を狙う（期待値、毎秒 5.2 億個）")
    ax.plot(ds, [16 ** d / 1e6 / rate for d in ds], color=GREEN, lw=2, label="自分の CPU で 100 万件のどれかを狙う（期待値）")
    for d in sorted({r["prefix"] + r["suffix"] for r in runs}):
        xs = [r["seconds"] for r in runs if r["prefix"] + r["suffix"] == d]
        ax.scatter([d] * len(xs), xs, s=14, color=BLUE, alpha=0.35, zorder=3)
    for d in sorted({r["prefix"] + r["suffix"] for r in many}):
        xs = [r["seconds"] for r in many if r["prefix"] + r["suffix"] == d]
        ax.scatter([d] * len(xs), xs, s=14, color=GREEN, alpha=0.5, zorder=3)
    ax.set_yscale("log")
    ticks = [1e-3, 1, 60, 3600, 86400, 365 * 86400, 1e3 * 365 * 86400, 1e6 * 365 * 86400, 1e9 * 365 * 86400]
    ax.set_yticks(ticks)
    ax.set_yticklabels(["1 ミリ秒", "1 秒", "1 分", "1 時間", "1 日", "1 年", "1,000 年", "100 万年", "10 億年"])
    ax.set_ylim(1e-4, 3e17)
    ax.set_xticks(ds)
    ax.set_xlabel("一致させる桁数（先頭と末尾の合計、0x を除く）")
    ax.set_ylabel("見つかるまでの時間")
    for d, label, y, ha in ((7, "USDT の事件\n先頭 3・末尾 4", 3e15, "right"),
                            (8, "MetaMask の判定\n先頭 4・末尾 4", 3e15, "left"),
                            (10, "WBTC の事件\n先頭 4・末尾 6", 3e12, "left")):
        ax.axvline(d, color=GHOST, lw=1, zorder=0)
        ax.text(d + (0.12 if ha == "left" else -0.12), y, label, fontsize=9, color=SUB, va="top", ha=ha)
    ax.grid(axis="y", color="#eeeeee")
    ax.legend(loc="lower right", fontsize=9, frameon=False)
    ax.set_title("偽アドレスが見つかるまでの時間。点は自分の PC での実測、線は期待値", fontsize=12, loc="left")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    png = os.path.join(IMG, "vanity.png")
    fig.savefig(png, dpi=200, facecolor="#ffffff")
    plt.close(fig)
    Image.open(png).convert("RGB").save(os.path.join(IMG, "vanity.webp"), "WEBP", quality=90, method=6)
    os.remove(png)


# ---------------------------------------------------------------- 3. 冒頭の送金履歴（lab/chain の結果から）

def chain():
    return json.load(open(os.path.join(LAB, "chain", "output", "results.json")))


def short(a, head=4, tail=4):
    return a[: 2 + head] + "…" + a[-tail:]


def history_rows(r):
    """ログの行とトランザクションの行を、ウォレットの履歴の形に直す（新しい順）。"""
    V = r["V"].lower()
    name = {st["block"]: st["name"] for st in r["steps"]}
    rows = []
    for lg in r["log_rows"]:
        out = lg["from"].lower() == V
        other = lg["to"] if out else lg["from"]
        amt = lg["value"] / 1e6
        rows.append((lg["block"], name.get(lg["block"]), out, other, f"{amt:,.6f}".rstrip("0").rstrip(".") + " USDC"))
    for t in r["tx_rows"]:
        if t["from"].lower() == V:
            continue  # V が送ったトークンの移転のトランザクションは、上のログの行と重なる
        if t["value_wei"] == 0 and t["input"] == "0x":
            rows.append((t["block"], name.get(t["block"]), False, t["from"], "0 ETH"))
        elif t["input"] == "0x":
            rows.append((t["block"], name.get(t["block"]), False, t["from"], f"{t['value_wei']} wei"))
    rows.sort(key=lambda x: -x[0])
    return rows


def checksum_of(r, a):
    for k in ("V", "F", "A", "L"):
        if r[k].lower() == a.lower():
            return r[k]
    return a


def history_figure():
    r = chain()
    rows = [x for x in history_rows(r) if x[1] != "eth1"]
    W, H = 760, 90 + 64 * len(rows)
    c = Canvas(W, H)
    c.text(24, 18, "ある利用者の取引履歴（新しい順、相手は先頭 4 桁・末尾 4 桁で表示）", size=16)
    for i, (blk, nm, out, other, amt) in enumerate(rows):
        y = 64 + i * 64
        c.box(24, y, W - 48, 54, fill="#ffffff", outline=LINE)
        col = BLUE if out else GREEN
        c.d.ellipse([44 * S, (y + 13) * S, 72 * S, (y + 41) * S], fill=rgb(BLUE_PALE if out else GREEN_PALE))
        c.text(58, y + 27, "↑" if out else "↓", size=16, color=col, anchor="mm")
        c.text(88, y + 8, "送金" if out else "受け取り", size=14, color=INK)
        c.text(88, y + 29, "宛先" if out else "送り主", size=12, color=SUB)
        c.text(140, y + 29, short(checksum_of(r, other)), size=13, color=SUB, mono=True)
        c.text(W - 44, y + 18, ("-" if out else "+") + amt, size=15, color=INK, anchor="ra")
        c.text(W - 44, y + 38, f"ブロック {blk}", size=11, color=SUB, anchor="ra")
    save_webp(c.final(), "history.webp")


# ---------------------------------------------------------------- 4. 偽アドレスの並び

PAIRS = [
    ("ローカルの実験", None, None),  # 実行時に lab/chain の F と L を入れる
    ("WBTC の事件", "0xd9a1b0b1e1ae382dbdc898ea68012ffcb2853a91", "0xd9a1c3788d81257612e2581a6ea0ada244853a91"),
    ("USDT の事件", "0xbaf4b1af7e3b560d937da0458514552b6495f8b5", "0xBaFF2F13638C04B10F8119760B2D2aE86b08f8b5"),
]


def match_len(a, b):
    a, b = a.lower()[2:], b.lower()[2:]
    p = 0
    while p < 40 and a[p] == b[p]:
        p += 1
    s = 0
    while s < 40 and a[39 - s] == b[39 - s]:
        s += 1
    return p, s


def similar_figure():
    r = chain()
    pairs = [(PAIRS[0][0], r["F"], r["L"])] + PAIRS[1:]
    W, H = 1000, 80 + 128 * len(pairs)
    c = Canvas(W, H)
    c.text(24, 16, "本物の送金先（上）と偽アドレス（下）。緑は両端から連続して一致する桁。小文字で表示し、0x を除いてカウントする", size=16)
    cw = 19
    x0 = 180
    for i, (title, real, fake) in enumerate(pairs):
        y = 64 + i * 128
        p, s = match_len(real, fake)
        c.text(24, y + 4, title, size=14)
        c.text(24, y + 26, f"先頭 {p}・末尾 {s}", size=13, color=SUB)
        for row, addr in enumerate((real, fake)):
            yy = y + row * 40
            c.text(x0, yy + 4, "0x", size=17, color=SUB, mono=True)
            body = addr[2:].lower()
            for k, ch in enumerate(body):
                x = x0 + 26 + k * cw
                same = (k < p) or (k >= 40 - s)
                if same:
                    c.rect(x - 1, yy, cw - 2, 32, GREEN_PALE)
                c.text(x + cw / 2 - 1, yy + 16, ch, size=17, color=GREEN if same else INK, mono=True, anchor="mm")
    save_webp(c.final(), "similar.webp")


# ---------------------------------------------------------------- 5. 被害者のアドレスがどこに載るか

def where_figure():
    W, H = 1000, 330
    c = Canvas(W, H)
    c.text(24, 16, "被害者のアドレス（V）が、トランザクションとログのどこに載るか", size=16)
    cols = [
        ("0 トークンの移転", [("送り主", "A（攻撃者）", False), ("宛先", "USDC のコントラクト", False)],
         [("from", "V（被害者）", True), ("to", "L（偽アドレス）", False), ("額", "0", False)]),
        ("0 ETH の送金", [("送り主", "L（偽アドレス）", False), ("宛先", "V（被害者）", True)], None),
    ]
    for i, (title, tx, log) in enumerate(cols):
        x = 24 + i * 490
        c.text(x, 56, title, size=15)
        c.box(x, 88, 210, 150, fill=FILL)
        c.text(x + 14, 98, "トランザクション", size=13, color=SUB)
        for j, (k, v, hit) in enumerate(tx):
            y = 130 + j * 46
            if hit:
                c.rect(x + 8, y - 6, 194, 36, AMBER_PALE)
            c.text(x + 16, y, k, size=12, color=SUB)
            c.text(x + 16, y + 14, v, size=13, color=INK)
        c.arrow(x + 218, 163, x + 262, 163)
        if log:
            c.box(x + 268, 88, 200, 190, fill=BLUE_PALE, outline=BLUE)
            c.text(x + 282, 98, "ログ（Transfer）", size=13, color=BLUE)
            for j, (k, v, hit) in enumerate(log):
                y = 130 + j * 46
                if hit:
                    c.rect(x + 276, y - 6, 184, 36, AMBER_PALE)
                c.text(x + 284, y, k, size=12, color=SUB)
                c.text(x + 284, y + 14, v, size=13, color=INK)
        else:
            c.box(x + 268, 88, 200, 150, fill="#ffffff", outline=LINE)
            c.text(x + 368, 163, "ログは出ない", size=14, color=SUB, anchor="mm")
    c.rect(24, 296, 18, 18, AMBER_PALE)
    c.text(50, 296, "被害者のアドレスが載る所。ここで V を引いた履歴に、その行が入る", size=13, color=SUB)
    save_webp(c.final(), "where.webp")


if __name__ == "__main__":
    cases_figure()
    vanity_figure()
    history_figure()
    similar_figure()
    where_figure()
