#!/usr/bin/env python3
"""2026年の振り返り記事の「開発記録のループ」の図を描く。

OSS 開発 → weeknotes → 技術ノート → 記事 → エゴサ・不満 → 次の OSS 開発 を外へ広がる螺旋に並べ、
実際の例（rosier を作り、GUI のテストができない不満から kago を作った流れ）を、
番号と説明のカードで示す。次の周は点線と「……」で続ける。
段ごとに色を分け、見出しは太字にせず色の帯と大きさで区別する。
本文の幅（約 820px）に縮めて表示されるので、文字は縮小後に 14px 以上になる大きさにする。

使い方（debimate のルートで）:
    python3 scripts/yearly_review_loop.py \
        "content/post/ja/2026-12-31-2026年の振り返り/images/2026-dev-loop.webp"
"""

import io
import math
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from PIL import Image  # noqa: E402

plt.rcParams["font.family"] = "Noto Sans CJK JP"


INK = "#1f2933"
MUTED = "#52606d"
CARD_EDGE = "#d3dae3"
PATH = "#b8c4d3"
PATH_HEAD = "#7b8794"

# 段の色（帯と番号）
BLUE, GREEN, ORANGE, PURPLE, RED = "#2f6fb3", "#2e9d6b", "#dd8a1c", "#8457bf", "#d1504a"

# (番号, 段の名前, 色, 説明の 1 行目, 説明の 2 行目)。最後の段は次の周の始まり
STEPS = [
    ("1", "OSS 開発", BLUE, "画像・動画ビューアー", "rosier を作る"),
    ("2", "weeknotes", GREEN, "rosier の公開を", "weeknotes に書く"),
    ("3", "技術ノート", ORANGE, "シークの仕組みを", "Keyframe のノートに"),
    ("4", "記事", PURPLE, "紹介記事を書き", "AlternativeTo に載せる"),
    ("5", "エゴサ・不満", RED, "GUI のテストができない", "スクショで E2E したい"),
    ("6", "OSS 開発", BLUE, "GUI 向け E2E ツール", "kago を作る"),
]

STEP_ANGLE = 2 * math.pi / 5  # 1 周 5 段
R0, GROW = 3.4, 0.72          # 最初の段の半径と、1 段ごとに広がる量
STRETCH = 1.5                # 横に伸ばす倍率（カードが横長なので）
CARD_W = 5.4
HEAD_H = 0.85
TEXT_H = 1.45


def polar(t: float) -> tuple[float, float]:
    """螺旋上の点。t は最初の段から進んだ角度（時計回り）。"""
    r = R0 + GROW * t / STEP_ANGLE
    a = math.pi / 2 - t
    return r * math.cos(a) * STRETCH, r * math.sin(a)


CARD_H = HEAD_H + TEXT_H


def draw_card(ax, x, y, step, is_next):
    num, name, color, ex1, ex2 = step
    h = CARD_H
    left, top = x - CARD_W / 2, y + h / 2
    # 影、カード本体、色の帯
    ax.add_patch(FancyBboxPatch((left + 0.06, top - h - 0.07), CARD_W, h,
                                boxstyle="round,pad=0,rounding_size=0.16", facecolor="#000000", alpha=0.08, linewidth=0, zorder=3))
    ax.add_patch(FancyBboxPatch((left, top - h), CARD_W, h, boxstyle="round,pad=0,rounding_size=0.16",
                                facecolor="white", edgecolor=color if is_next else CARD_EDGE,
                                linewidth=2.2 if is_next else 1.2, zorder=4))
    ax.add_patch(FancyBboxPatch((left, top - HEAD_H), CARD_W, HEAD_H, boxstyle="round,pad=0,rounding_size=0.16",
                                facecolor=color, linewidth=0, zorder=5))
    ax.add_patch(plt.Rectangle((left, top - HEAD_H), CARD_W, HEAD_H / 2, facecolor=color, linewidth=0, zorder=5))
    # 番号の丸と段の名前
    ax.add_patch(plt.Circle((left + 0.55, top - HEAD_H / 2), 0.3, facecolor="white", linewidth=0, zorder=6))
    ax.text(left + 0.55, top - HEAD_H / 2, num, ha="center", va="center", fontsize=16, color=color, zorder=7)
    ax.text(left + 1.05, top - HEAD_H / 2, name, ha="left", va="center", fontsize=20, color="white", zorder=7)
    cursor = top - HEAD_H
    ax.text(x, cursor - TEXT_H * 0.32, ex1, ha="center", va="center", fontsize=16.5, color=INK, zorder=7)
    ax.text(x, cursor - TEXT_H * 0.72, ex2, ha="center", va="center", fontsize=16.5, color=MUTED, zorder=7)


def main() -> None:
    out = sys.argv[1]
    fig, ax = plt.subplots(figsize=(12, 12), dpi=150)
    ax.set_aspect("equal", adjustable="datalim")
    ax.axis("off")

    last = (len(STEPS) - 1) * STEP_ANGLE
    # 螺旋の道。太い淡色の帯にして、段と段の間に矢じりを置く。最後の段の先は点線で次の周へ
    ts = [k * last / 300 for k in range(301)]
    pts = [polar(t) for t in ts]
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=PATH, linewidth=9, solid_capstyle="round", zorder=1)
    for i in range(len(STEPS) - 1):
        a = polar(i * STEP_ANGLE + STEP_ANGLE * 0.5)
        b = polar(i * STEP_ANGLE + STEP_ANGLE * 0.53)
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=34, color=PATH_HEAD, linewidth=0, zorder=2))
    tail = [polar(last + k * STEP_ANGLE * 0.72 / 40) for k in range(41)]
    ax.plot([p[0] for p in tail], [p[1] for p in tail], color=PATH, linewidth=9, linestyle=(0, (0.6, 1.6)),
            dash_capstyle="round", zorder=1)
    tx, ty = tail[-1]
    ax.text(tx + 0.25, ty, "……", ha="left", va="center", fontsize=26, color=PATH_HEAD)

    ax.text(0, 0.45, "2026年後半の", ha="center", va="center", fontsize=19, color=MUTED)
    ax.text(0, -0.4, "開発記録のループ", ha="center", va="center", fontsize=28, color=INK)

    xs, ys = [], []
    for i, step in enumerate(STEPS):
        x, y = polar(i * STEP_ANGLE)
        draw_card(ax, x, y, step, is_next=(i == len(STEPS) - 1))
        h = CARD_H
        xs += [x - CARD_W / 2, x + CARD_W / 2]
        ys += [y - h / 2, y + h / 2]
    xs += [p[0] for p in tail] + [tx + 2.2]
    ys += [p[1] for p in tail]

    # 描いたものが収まる範囲だけを切り出す
    m = 0.25
    ax.set_xlim(min(xs) - m, max(xs) + m)
    ax.set_ylim(min(ys) - m, max(ys) + m)
    w, h = max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m
    fig.set_size_inches(12, 12 * h / w)
    fig.subplots_adjust(0, 0, 1, 1)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    Image.open(buf).save(out, "WEBP", quality=88)
    print(out)


if __name__ == "__main__":
    main()
