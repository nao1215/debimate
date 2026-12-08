#!/usr/bin/env python3
"""Flaky Test のノートの図を lab の実験結果から作る。

Run: python3 content/notes/software-testing/flaky-test/figures.py
入力: lab/output/select.tsv、lab/output/timeline.json
出力: images/ の WebP。
"""
import csv
import re
import statistics
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "images")
OUT = os.path.join(HERE, "lab", "output")

JP = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
INK, SUB, LINE = "#1f1f1f", "#666666", "#bdbdbd"
FILL = "#f2f2f2"
RED, RED_PALE = "#d64545", "#fbe3e3"
BLUE, BLUE_PALE = "#2f6690", "#e2edf5"
GREEN, GREEN_PALE = "#3b7d4f", "#e3f1e6"
S = 2  # 2 倍で描いて縮める


FONT_SCALE = 1.2  # 本文の幅（約 820px）に縮めて表示されるので、文字を大きめに描く


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else JP, round(size * FONT_SCALE * S))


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

    def width(self, s, size=14, mono=False):
        return self.d.textlength(s, font=font(size, mono)) / S

    def box(self, x, y, w, h, fill="#ffffff", outline=LINE, width=1, r=8):
        self.d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], radius=r * S,
                                 fill=rgb(fill) if fill else None,
                                 outline=rgb(outline) if outline else None, width=width * S)

    def rect(self, x, y, w, h, fill, outline=None):
        self.d.rectangle([x * S, y * S, (x + w) * S, (y + h) * S], fill=rgb(fill),
                         outline=rgb(outline) if outline else None, width=S)

    def line(self, pts, color=SUB, width=2):
        self.d.line([(x * S, y * S) for x, y in pts], fill=rgb(color), width=width * S)

    def dot(self, x, y, r, fill, outline=None):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=rgb(fill),
                       outline=rgb(outline) if outline else None, width=S)

    def arrow(self, x1, y1, x2, y2, color=SUB, width=2):
        self.line([(x1, y1), (x2, y2)], color, width)
        k = 1 if x2 > x1 else -1
        self.d.polygon([(x2 * S, y2 * S), ((x2 - 9 * k) * S, (y2 - 5) * S), ((x2 - 9 * k) * S, (y2 + 5) * S)],
                       fill=rgb(color))

    def final(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)


def save_webp(im, name):
    os.makedirs(IMG, exist_ok=True)
    im.save(os.path.join(IMG, name), "WEBP", quality=90, method=6)


def select_rows():
    rows = {}
    with open(os.path.join(OUT, "select.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            rows.setdefault(r["condition"], []).append(int(r["wrong"]))
    return rows


# ---------------------------------------------------------------- 1. select の測定（表紙）

SELECT_CONDS = [
    ("plain", "そのまま", "go test"),
    ("race", "データ競合検出を付ける", "go test -race"),
    ("shared", "CPU を取り合う", "1 つの CPU に負荷 3 個"),
    ("shared_race", "CPU を取り合う＋データ競合検出", "上の 2 つを両方"),
    ("after_shared_race", "直した後の関数", "CPU を取り合う＋データ競合検出"),
]


def select_figure():
    rows = select_rows()
    W, H = 1000, 430
    c = Canvas(W, H)
    c.text(24, 16, "止める合図を閉じた後に pauseBefore を 200,000 回呼び、「まだ動いている」と答えた回数", size=16)
    c.text(24, 42, "条件ごとに 20 回の実行。点 1 つが 1 回の実行", size=12, color=SUB)
    X0, X1 = 300, 870
    vmax = 160
    top, rowh = 90, 56

    def xof(v):
        return X0 + (X1 - X0) * v / vmax

    for v in range(0, vmax + 1, 20):
        c.line([(xof(v), top - 10), (xof(v), top + rowh * len(SELECT_CONDS) - 16)], color="#e6e6e6", width=1)
        c.text(xof(v), top + rowh * len(SELECT_CONDS) - 8, str(v), size=11, color=SUB, anchor="mt")
    c.text((X0 + X1) / 2, top + rowh * len(SELECT_CONDS) + 14, "誤って true を返した回数（200,000 回のうち）",
           size=12, color=SUB, anchor="mt")
    for i, (key, name, note) in enumerate(SELECT_CONDS):
        y = top + i * rowh + 14
        after = key.startswith("after")
        c.text(24, y - 10, name, size=14, color=GREEN if after else INK)
        c.text(24, y + 10, note, size=11, color=SUB)
        vals = rows[key]
        seen = {}
        for v in sorted(vals):
            k = seen.get(v, 0)
            seen[v] = k + 1
            c.dot(xof(v), y + (k % 3 - 1) * 6, 4.5, GREEN_PALE if after else RED_PALE,
                  outline=GREEN if after else RED)
        med = statistics.median(vals)
        c.text(X1 + 12, y, f"中央値 {med:g}", size=12, color=GREEN if after else RED, anchor="lm")
    save_webp(c.final(), "select.webp")


# ---------------------------------------------------------------- 2. select が選ぶ順番

def select_timeline_figure():
    W, H = 1000, 330
    c = Canvas(W, H)
    c.text(24, 16, "止める合図が閉じた後に pauseBefore を呼んだ時、select が見る状態", size=16)
    X0 = 330
    scale = 10.5  # 1µs あたりの px

    def lane(y, title, sub, delay_us, result, good):
        c.text(24, y + 6, title, size=14)
        c.text(24, y + 28, sub, size=11, color=SUB)
        # 時間軸
        c.line([(X0, y + 48), (X0 + 40 * scale, y + 48)], color=LINE, width=1)
        for us in (0, 20, 40):
            c.text(X0 + us * scale, y + 54, f"{us}µs", size=10, color=SUB, anchor="mt")
        # タイマーを作った時刻と、鳴る時刻
        c.line([(X0, y + 4), (X0, y + 48)], color=INK, width=2)
        c.text(X0 + 4, y - 2, "NewTimer", size=11, mono=True, color=INK)
        c.line([(X0 + 20 * scale, y + 4), (X0 + 20 * scale, y + 48)], color=BLUE, width=2)
        c.text(X0 + 20 * scale + 4, y - 2, "timer.C の準備ができる", size=11, color=BLUE)
        # select を始めた時刻
        sx = X0 + delay_us * scale
        c.rect(X0 + 2, y + 22, sx - X0 - 2 if sx > X0 + 2 else 2, 14, FILL)
        c.box(sx - 4, y + 14, 8, 30, fill=RED if not good else GREEN, outline=None, r=3)
        c.text(sx + (10 if delay_us < 30 else -10), y + 29, "select", size=11, mono=True,
               color=RED if not good else GREEN, anchor="lm" if delay_us < 30 else "rm")
        col = GREEN if good else RED
        c.box(X0 + 40 * scale + 30, y + 4, 190, 44, fill=GREEN_PALE if good else RED_PALE, outline=col)
        c.text(X0 + 40 * scale + 125, y + 26, result, size=13, color=col, anchor="mm")

    lane(70, "すぐに select へ進んだ", "準備ができているのは stop だけ", 1, "stop を選ぶ → false", True)
    lane(190, "select の前で 20µs 以上待たされた", "stop も timer.C も準備ができている", 33,
         "どちらかをランダムに選ぶ", False)
    c.text(24, H - 28, "灰色の帯は、ゴルーチンが CPU を待たされた時間。stop は最初から閉じている", size=12, color=SUB)
    save_webp(c.final(), "select_timeline.webp")


# ---------------------------------------------------------------- 4. 再試行と確率（計算だけ）

def retry_figure():
    W, H = 1000, 425
    c = Canvas(W, H)
    # 左: 1 回で落ちる確率 q と、CI が OK になる確率 1 - q^(r+1)
    c.text(24, 16, "1 回の実行で落ちる確率と、CI が OK になる確率", size=15)
    L, T, PW, PH = 80, 84, 360, 270

    def lx(q):
        return L + PW * q

    def ly(p):
        return T + PH * (1 - p)

    for v in (0, 0.25, 0.5, 0.75, 1):
        c.line([(lx(v), T), (lx(v), T + PH)], color="#eeeeee", width=1)
        c.line([(L, ly(v)), (L + PW, ly(v))], color="#eeeeee", width=1)
        c.text(lx(v), T + PH + 8, f"{int(v * 100)}%", size=11, color=SUB, anchor="mt")
        c.text(L - 8, ly(v), f"{int(v * 100)}%", size=11, color=SUB, anchor="rm")
    c.line([(L, T), (L, T + PH), (L + PW, T + PH)], color=SUB, width=1)
    c.text(L + PW / 2, T + PH + 30, "1 回の実行で落ちる確率 q", size=12, color=SUB, anchor="mt")
    curves = [(0, INK, "再試行なし"), (1, BLUE, "再試行 1 回"), (5, RED, "再試行 5 回")]
    for r, col, label in curves:
        pts = [(lx(i / 200), ly(1 - (i / 200) ** (r + 1))) for i in range(201)]
        c.line(pts, color=col, width=2)
    for k, (r, col, label) in enumerate(curves):
        c.line([(L + 16, T + PH - 86 + k * 22), (L + 40, T + PH - 86 + k * 22)], color=col, width=2)
        c.text(L + 48, T + PH - 86 + k * 22, label, size=12, color=col, anchor="lm")
    q = 0.5
    c.dot(lx(q), ly(1 - q ** 6), 5, RED_PALE, outline=RED)
    c.text(24, 40, f"赤い点: 再試行 5 回なら、q = 50% でも {(1 - q ** 6) * 100:.1f}% が OK", size=12, color=SUB)

    # 右: まれな揺れを 1 回でも見るのに要る実行の回数
    X0 = 540
    c.text(X0, 16, "落ちるのを 1 回は見るのに必要な実行の回数", size=15)
    c.text(X0, 40, "95% の確率で見る回数", size=12, color=SUB)
    R, RW = X0 + 70, 360
    ps = [1e-1, 1e-2, 1e-3, 1e-4]

    def rx(p):
        return R + RW * (-math.log10(p) - 1) / 3

    def ry(n):
        return T + PH * (1 - (math.log10(n)) / 5)

    for p in ps:
        c.line([(rx(p), T), (rx(p), T + PH)], color="#eeeeee", width=1)
        c.text(rx(p), T + PH + 8, f"{p * 100:g}%", size=11, color=SUB, anchor="mt")
    for e in range(0, 6):
        c.line([(R, ry(10 ** e)), (R + RW, ry(10 ** e))], color="#eeeeee", width=1)
        c.text(R - 8, ry(10 ** e), f"{10 ** e:,}", size=11, color=SUB, anchor="rm")
    c.line([(R, T), (R, T + PH), (R + RW, T + PH)], color=SUB, width=1)
    c.text(R + RW / 2, T + PH + 30, "1 回の実行で落ちる確率 q（対数）", size=12, color=SUB, anchor="mt")

    def need(p):
        return math.log(0.05) / math.log(1 - p)

    pts = []
    for i in range(0, 301):
        p = 10 ** (-1 - 3 * i / 300)
        pts.append((rx(p), ry(need(p))))
    c.line(pts, color=BLUE, width=2)
    for p in (1e-2, 1e-3):
        n = math.ceil(need(p))
        c.dot(rx(p), ry(n), 5, BLUE_PALE, outline=BLUE)
        c.text(rx(p) - 10, ry(n) - 6, f"{p * 100:g}% なら {n:,.0f} 回", size=12, color=BLUE, anchor="rb")
    save_webp(c.final(), "retry.webp")


# ---------------------------------------------------------------- 3. 打った Enter が消える（動く図）

QUERY = "\x1b[14t"


class MiniTerm:
    """REPL の出力を、行の書き換えだけを真似る小さな端末で画面に直す（色などの指定は無視する）。"""

    def __init__(self):
        self.lines, self.line, self.col = [], [], 0

    def feed(self, s):
        i = 0
        while i < len(s):
            ch = s[i]
            if ch == "\x1b":
                m = re.match(r"\x1b\[([0-9;?]*)([A-Za-z])", s[i:])
                if m:
                    arg, cmd = m.group(1), m.group(2)
                    if cmd == "K":
                        del self.line[self.col:]
                    elif cmd == "C":
                        self.col += int(arg or 1)
                    i += m.end()
                    continue
            elif ch == "\r":
                self.col = 0
            elif ch == "\n":
                self.lines.append("".join(self.line))
                self.line, self.col = [], 0
            else:
                while len(self.line) < self.col:
                    self.line.append(" ")
                if self.col < len(self.line):
                    self.line[self.col] = ch
                else:
                    self.line.append(ch)
                self.col += 1
            i += 1

    def screen(self):
        return (self.lines + ["".join(self.line)])[-2:]


def parse_timeline(events):
    """出力の時刻から、画面・大きさの返事を待つ区間・入力の時刻を取り出す。"""
    screens, windows, inputs = [], [], []
    term = MiniTerm()
    open_at = None
    for e in events:
        t = e["t_ms"]
        if "in" in e:
            inputs.append((t, "Enter" if e["in"] == "\r" else e["in"]))
            continue
        out = e["out"]
        if open_at is not None:
            windows.append((open_at, t))
            open_at = None
        # 問い合わせの直前に行を消すので、消す前の画面を記録する
        cut = out.rfind("\r\x1b[K") if out.endswith(QUERY) else -1
        head, tail = (out[:cut], out[cut:]) if cut > 0 else (out, "")
        term.feed(head)
        # 描き直しの途中で行を消しただけの画面は飛ばす
        if term.screen()[-1] or "\n" in head:
            screens.append((t, term.screen()))
        term.feed(tail)
        if out.endswith(QUERY):
            open_at = t
    return screens, windows, inputs


def keystroke_animation():
    data = json.load(open(os.path.join(OUT, "timeline.json")))
    lanes = [("repl-v0.0.13", "prompt v0.0.13"), ("repl-v0.0.14", "prompt v0.0.14")]
    parsed = {k: parse_timeline(data[k]) for k, _ in lanes}
    END = 900  # ms
    SPEED = 0.25
    STEP = 30   # 1 コマが進める実時間（ms）
    W, H = 1000, 400
    X0, X1 = 230, 970

    def tx(t):
        return X0 + (X1 - X0) * t / END

    frames = []
    times = list(range(0, END + 1, STEP))
    for now in times:
        c = Canvas(W, H)
        c.text(24, 14, "疑似端末で hello を書き、300ms 後に Enter を書く", size=16)
        c.text(24, 40, f"実測の時刻を {SPEED:g} 倍速で再生", size=12, color=SUB)
        # 時間の帯
        c.rect(X0, 74, X1 - X0, 10, FILL)
        c.rect(X0, 74, tx(now) - X0, 10, "#9a9a9a")
        for t in range(0, END + 1, 100):
            c.line([(tx(t), 84), (tx(t), 88)], color=SUB, width=1)
            c.text(tx(t), 90, f"{t}", size=10, color=SUB, anchor="mt")
        c.text(X0 - 10, 79, f"{now:4d} ms", size=13, mono=True, anchor="rm")
        for i, (key, name) in enumerate(lanes):
            screens, windows, inputs = parsed[key]
            y = 130 + i * 130
            c.text(24, y + 4, name, size=14)
            # 画面に見えている行
            shown = ["", "$ "]
            for t, scr in screens:
                if t <= now:
                    shown = scr
            c.box(24, y + 30, 180, 56, fill="#1f1f1f", outline=None, r=4)
            for k, ln in enumerate(([""] + shown)[-2:]):
                c.text(34, y + 46 + k * 22, ln, size=13, mono=True, color="#ffffff", anchor="lm")
            # 返事を待つ区間
            for a, b in windows:
                if a > now:
                    continue
                c.rect(tx(a) + 1, y + 10, max(tx(min(b, now)) - tx(a) - 2, 1), 26, RED_PALE)
            # 入力
            for t, label in inputs:
                if t > now:
                    continue
                lost = label == "Enter" and any(a <= t <= b for a, b in windows)
                col = RED if lost else BLUE
                c.line([(tx(t), y + 4), (tx(t), y + 44)], color=col, width=2)
                c.text(tx(t) + 4, y + 48, label + ("（返事の一部として読まれる）" if lost else ""), size=12, color=col)
            c.line([(tx(now), y + 2), (tx(now), y + 40)], color=SUB, width=1)
            if now >= 700:
                done = any(scr and scr[0].startswith("got:") for t, scr in screens if t <= now)
                c.text(tx(470), y + 78, "Enter を受け取り、行を実行した" if done else "hello は表示されたが、Enter は行入力に渡らない",
                       size=13, color=BLUE if done else RED)
        c.rect(24, H - 30, 16, 14, RED_PALE)
        c.text(46, H - 30, "画面の大きさを問い合わせ、返事を待って入力を読む区間（疑似端末は返事をしない）", size=12, color=SUB)
        frames.append(c.final())
    durations = [int(STEP / SPEED)] * len(frames)
    durations[-1] = 3000
    os.makedirs(IMG, exist_ok=True)
    frames[0].save(os.path.join(IMG, "keystroke.webp"), "WEBP", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, quality=80, method=6)


# ---------------------------------------------------------------- 5. 有効期限を丸める幅の境目（概念図）

def ttl_figure():
    W, H = 1000, 310
    c = Canvas(W, H)
    c.text(24, 16, "有効期限を一定の幅に丸めて署名する URL に、2 回続けてリクエストを送る", size=16)
    X0, X1 = 200, 960
    n = 4
    cw = (X1 - X0) / n

    def lane(y, title, t1, t2):
        c.text(24, y + 14, title, size=14)
        for k in range(n):
            c.rect(X0 + k * cw, y, cw, 30, FILL if k % 2 == 0 else "#e6e6e6")
        for k in range(n + 1):
            c.line([(X0 + k * cw, y - 6), (X0 + k * cw, y + 36)], color=SUB, width=1)
        for t, name in ((t1, "1 回目"), (t2, "2 回目")):
            x = X0 + cw * t
            c.line([(x, y - 10), (x, y + 40)], color=BLUE, width=2)
            c.text(x, y + 46, name, size=12, color=BLUE, anchor="mt")
        same = int(t1) == int(t2)
        col = GREEN if same else RED
        c.text(X1, y + 64, "同じ URL" if same else "expires が違い、URL が変わる", size=13, color=col, anchor="rt")

    for k in range(n):
        c.text(X0 + k * cw + cw / 2, 56, f"この幅のリクエストは expires = {k + 1}", size=10, color=SUB, anchor="mm")
    lane(80, "幅の中で 2 回", 1.35, 1.6)
    lane(190, "区切りをまたいで 2 回", 1.85, 2.1)
    c.text(24, H - 26, "縦の線は丸める幅の区切り。2 回の間隔が同じでも、区切りに当たるかで結果が変わる", size=12, color=SUB)
    save_webp(c.final(), "ttl.webp")


if __name__ == "__main__":
    if os.path.exists(os.path.join(OUT, "timeline.json")):
        keystroke_animation()
    select_figure()
    select_timeline_figure()
    retry_figure()
    ttl_figure()
