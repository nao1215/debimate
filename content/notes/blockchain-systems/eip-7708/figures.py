#!/usr/bin/env python3
"""EIP-7708 のノートの図を lab の実験結果から作る。

Run: python3 content/notes/blockchain-systems/eip-7708/figures.py
入力: lab/chain/output/results_{osaka,amsterdam}.json、lab/sepolia/output/share.json
出力: images/ の WebP。
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "images")
LAB = os.path.join(HERE, "lab")

JP = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
INK, SUB, LINE = "#1f1f1f", "#666666", "#bdbdbd"
FILL = "#f2f2f2"
RED, RED_PALE = "#d64545", "#fbe3e3"
BLUE, BLUE_PALE = "#2f6690", "#e2edf5"
GREEN, GREEN_PALE = "#3b7d4f", "#e3f1e6"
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


def chain(fork):
    d = json.load(open(os.path.join(LAB, "chain", "output", f"results_{fork}.json")))
    return {x["case"]: x for x in d["results"]}


def eth(wei):
    v = int(wei) / 10**18
    return f"{v:g} ETH"


# ---------------------------------------------------------------- 1. Wallet 経由の送金で出るログ

def calls_figure():
    W, H = 1000, 400
    c = Canvas(W, H)
    c.text(24, 16, "alice が Wallet（コントラクト）経由で bob に 1 ETH を送った時のログ", size=16)
    cols = [("EIP-7708 の前（osaka）", chain("osaka")["wallet"]),
            ("EIP-7708 の後（amsterdam）", chain("amsterdam")["wallet"])]
    for i, (title, r) in enumerate(cols):
        x = 24 + i * 490
        c.text(x, 56, title, size=15)
        # 呼び出しの流れ
        nodes = [("alice", x), ("Wallet", x + 165), ("bob", x + 330)]
        for name, nx in nodes:
            c.box(nx, 92, 120, 40, fill=FILL)
            c.text(nx + 60, 112, name, size=14, mono=True, anchor="mm")
        for k in range(2):
            x1 = nodes[k][1] + 122
            x2 = nodes[k + 1][1] - 2
            c.arrow(x1, 112, x2, 112, color=INK)
            c.text((x1 + x2) / 2, 96, "1 ETH", size=11, color=SUB, anchor="mb")
        c.text(x, 146, "トランザクションの value", size=11, color=SUB)
        c.text(x + 165, 146, "Wallet の中の CALL", size=11, color=SUB)
        # ログの一覧
        c.text(x, 184, "トランザクションレシート（receipt）に載るログ", size=13, color=SUB)
        y = 212
        for j, l in enumerate(r["logs"]):
            if l["kind"] == "ETH Transfer":
                c.box(x, y, 450, 40, fill=BLUE_PALE, outline=BLUE)
                c.text(x + 14, y + 20, str(j), size=13, mono=True, color=BLUE, anchor="lm")
                c.text(x + 40, y + 20, f'Transfer  {l["from"]} → {l["to"]}  {eth(l["wei"])}',
                       size=13, mono=True, anchor="lm")
            else:
                c.box(x, y, 450, 40, fill="#ffffff")
                c.text(x + 14, y + 20, str(j), size=13, mono=True, color=SUB, anchor="lm")
                c.text(x + 40, y + 20, "Executed", size=13, mono=True, anchor="lm")
                c.text(x + 130, y + 20, "（Wallet が出したイベント）", size=12, color=SUB, anchor="lm")
            y += 50
        if not any(l["kind"] == "ETH Transfer" for l in r["logs"]):
            c.text(x, y + 6, "ETH の 2 回の動きは、どちらもログに載らない。", size=13, color=RED)
            c.text(x, y + 28, "alice → Wallet は value で読める。Wallet → bob を見るには trace が要る。", size=13, color=RED)
    c.rect(24, H - 34, 16, 16, BLUE_PALE, outline=BLUE)
    c.text(48, H - 34, "SYSTEM_ADDRESS（0xff…fe）が出す ETH の Transfer ログ。左の数字は logIndex", size=12, color=SUB)
    save_webp(c.final(), "calls.webp")


# ---------------------------------------------------------------- 2. Sepolia の 200 ブロック

def sepolia_figure():
    d = json.load(open(os.path.join(LAB, "sepolia", "output", "share.json")))
    n = d["counts"]
    miss = d["value_tx_without_log"]
    W, H = 1000, 350
    c = Canvas(W, H)
    c.text(24, 16, f'Sepolia のブロック {d["from_block"]:,}〜{d["to_block"]:,}（{d["blocks"]} ブロック）', size=16)
    X, BW = 24, 952

    def bar(y, title, parts, total):
        c.text(X, y, title, size=14)
        x = X
        for label, v, fill, ink in parts:
            w = BW * v / total
            c.rect(x, y + 28, w, 40, fill, outline="#ffffff")
            x += w
        lx = X
        for label, v, fill, ink in parts:
            c.rect(lx, y + 80, 16, 16, fill, outline=ink)
            t = f"{label} {v:,}"
            c.text(lx + 22, y + 88, t, size=13, color=ink, anchor="lm")
            lx += 22 + c.width(t, 13) + 28

    bar(56, f'topics[0] が Transfer を表すログ {n["transfer_logs"]:,} 件', [
        ("トークンのコントラクト", n["token_transfer_logs"], FILL, INK),
        ("ETH（トランザクションの value）", n["eth_tx_level"], BLUE_PALE, BLUE),
        ("ETH（実行の途中の CALL など）", n["eth_internal"], "#a9c6dc", BLUE),
    ], n["transfer_logs"])
    bar(186, f'value が 0 でないトランザクション {n["value_txs"]:,} 件（その value に対応するログの有無）', [
        ("ログが出た", n["eth_tx_level"], BLUE_PALE, BLUE),
        ("失敗してログが出なかった", miss["failed"], RED_PALE, RED),
        ("自分宛てでログが出なかった", miss["self"], "#f3b9b9", RED),
    ], n["value_txs"])
    c.text(X, 320, "ETH のログは全て SYSTEM_ADDRESS（0xff…fe）が出したもの。濃い青は、以前は trace でしか見えなかった送金",
           size=12, color=SUB)
    save_webp(c.final(), "sepolia.webp")


# ---------------------------------------------------------------- 3. 残高の動きとログ

def balance_figure():
    r = chain("amsterdam")["wallet"]
    fee = int(r["fee_wei"])
    tip = int(r["coinbase_balance_change_wei"])
    burn = fee - tip
    W, H = 1000, 440
    c = Canvas(W, H)
    c.text(24, 16, "アカウントの残高を動かすもののうち、ETH の Transfer ログに載るもの", size=16)
    c.box(400, 180, 200, 70, fill=FILL)
    c.text(500, 215, "アカウント", size=15, anchor="mm")
    ins = [("トランザクションで受け取る", True, ""), ("コントラクトの CALL で受け取る", True, ""),
           ("ステーキングの引き出し（withdrawal）", False, ""),
           ("手数料の受取人として priority fee を受け取る", False, "")]
    outs = [("value で送る", True, f"alice: {eth(r['value_calls_in_trace'][0]['wei'])}"),
            ("手数料の基本料金（base fee、焼却される）", False, f"alice: {burn / 10**18:.8f} ETH"),
            ("手数料の priority fee（受取人へ）", False, f"alice: {tip / 10**18:.8f} ETH")]
    for i, (label, logged, _) in enumerate(ins):
        y = 64 + i * 86
        col, pale = (BLUE, BLUE_PALE) if logged else (RED, RED_PALE)
        c.box(24, y, 300, 56, fill=pale, outline=col)
        c.text(38, y + 18, label, size=13, anchor="lm")
        c.text(38, y + 40, "ログに載る" if logged else "ログに載らない", size=12, color=col, anchor="lm")
        c.arrow(326, y + 28, 398, 215, color=col)
    for i, (label, logged, note) in enumerate(outs):
        y = 106 + i * 92
        col, pale = (BLUE, BLUE_PALE) if logged else (RED, RED_PALE)
        c.box(676, y, 300, 56, fill=pale, outline=col)
        c.text(690, y + 18, label, size=13, anchor="lm")
        c.text(690, y + 40, ("ログに載る　" if logged else "ログに載らない　") + note, size=12, color=col, anchor="lm")
        c.arrow(602, 215, 674, y + 28, color=col)
    c.text(24, H - 34, "失敗した呼び出し・0 ETH・自分宛ての送金もログに載らない。右の金額はローカルの Anvil（amsterdam）で Wallet を呼んだ alice の支出",
           size=12, color=SUB)
    save_webp(c.final(), "balance.webp")


if __name__ == "__main__":
    calls_figure()
    sepolia_figure()
    balance_figure()
