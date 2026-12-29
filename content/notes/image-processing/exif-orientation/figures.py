"""EXIF Orientation のノートの図（WebP）を作る。

lab/output/ の結果（samples.py・tools.py の出力）を読む。

実行（lab の環境で動かす）:
    cd content/notes/image-processing/exif-orientation/lab
    uv run python samples.py photos/owl.jpg && uv run python tools.py > output/tools.txt
    uv run python ../figures.py
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab"
OUT = LAB / "output"
IMG = HERE / "images"
sys.path.insert(0, str(LAB))
from orient import TO_STORED, apply  # noqa: E402
from tools import chrome  # noqa: E402

INK, SUB, LINE = "#1f1f1f", "#666666", "#c8c8c8"
BLUE, RED, OCHRE, PALE = "#2f5f8f", "#c0392b", "#b7791f", "#f4f1ea"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
S = 2  # 2 倍で描いて縮める


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else CJK, size * S)


def save(canvas, name):
    w, h = canvas.size
    canvas.resize((w // S, h // S), Image.Resampling.LANCZOS).save(IMG / name, "WEBP", quality=90, method=6)
    print(name, (w // S, h // S))


def fit(img, box):
    im = img.convert("RGB").copy()
    im.thumbnail((box, box), Image.Resampling.LANCZOS)
    return im


def ctext(d, x, y, s, f, fill=INK):
    """x を中心に、y を上端にして書く。"""
    w = d.textlength(s, font=f)
    d.text((x - w / 2, y), s, font=f, fill=fill)


def arrow(d, x0, y, x1, color=SUB):
    d.line((x0, y, x1 - 10 * S, y), fill=color, width=3 * S)
    d.polygon([(x1, y), (x1 - 14 * S, y - 8 * S), (x1 - 14 * S, y + 8 * S)], fill=color)


def shown(path):
    return ImageOps.exif_transpose(Image.open(path))


def cover():
    src = OUT / "owl_o6.jpg"
    items = [
        ("Chrome の img", "タグに従って回す", chrome(src), True),
        ("Pillow の Image.open", "画素をそのまま使う", Image.open(src), False),
        ("Pillow で縮小・保存", "保存でタグが消える", shown(OUT / "pillow_thumbnail.jpg"), False),
        ("exiftool -all=", "メタデータを全て消す", shown(OUT / "exiftool_all.jpg"), False),
        ("回した後に元の Exif", "タグが戻り 2 回回る", shown(OUT / "pillow_transpose_old_exif.jpg"), False),
    ]
    box, gap, pad = 230 * S, 24 * S, 24 * S
    W = pad * 2 + box * 5 + gap * 4
    H = pad + 74 * S + box + 12 * S + 40 * S + pad
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    for i, (title, note, img, ok) in enumerate(items):
        x = pad + i * (box + gap)
        cx = x + box / 2
        ctext(d, cx, pad, title, font(24))
        ctext(d, cx, pad + 38 * S, note, font(19), SUB)
        top = pad + 74 * S
        d.rectangle((x, top, x + box, top + box), fill=PALE)
        im = fit(img, box - 16 * S)
        c.paste(im, (int(cx - im.width / 2), int(top + (box - im.height) / 2)))
        ctext(d, cx, top + box + 12 * S, "正しい向き" if ok else ("時計回りに 90° 回転" if i == 4 else "反時計回りに 90° 回転"),
              font(21), BLUE if ok else RED)
    save(c, "cover.webp")


def stored():
    up = Image.open(OUT / "upright.png")
    st = apply(up, TO_STORED[6])
    pad = 28 * S
    a = fit(st, 300 * S)
    b = fit(up, 300 * S)
    mid = 320 * S
    W = pad * 2 + a.width + mid + b.width
    H = pad + 40 * S + max(a.height, b.height) + pad
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    top = pad + 40 * S
    ctext(d, pad + a.width / 2, pad, "ファイルの画素（1200×900）", font(22))
    c.paste(a, (pad, top + (b.height - a.height) // 2))
    bx = pad + a.width + mid
    ctext(d, bx + b.width / 2, pad, "表示（900×1200）", font(22))
    c.paste(b, (bx, top))
    # 真ん中にタグの箱と矢印
    mx0, mx1 = pad + a.width + 24 * S, bx - 24 * S
    cy = top + b.height / 2
    d.rounded_rectangle((mx0, cy - 92 * S, mx1, cy - 18 * S), radius=8 * S, fill=PALE, outline=OCHRE, width=2 * S)
    ctext(d, (mx0 + mx1) / 2, cy - 84 * S, "Exif の Orientation", font(19), SUB)
    ctext(d, (mx0 + mx1) / 2, cy - 56 * S, "6", font(26), OCHRE)
    arrow(d, mx0, cy + 10 * S, mx1)
    ctext(d, (mx0 + mx1) / 2, cy + 26 * S, "時計回りに 90° 回して", font(19))
    ctext(d, (mx0 + mx1) / 2, cy + 54 * S, "表示する", font(19))
    ctext(d, pad + a.width / 2, top + b.height - (b.height - a.height) // 2 + 12 * S,
          "ファイルに保存した画素", font(18), SUB)
    save(c, "stored.webp")


def hexdump():
    data = (OUT / "owl_o6.jpg").read_bytes()
    rows = [
        (0, 2, "画像の始まり（SOI）", SUB),
        (2, 20, "APP0（JFIF の情報）", SUB),
        (20, 24, "APP1 の始まりと長さ（0x22 = 34 バイト）", INK),
        (24, 30, "「Exif」と 0 が 2 つ", INK),
        (30, 34, "バイト順（MM は上位バイトが先）と 42（0x2A、TIFF の目印）", INK),
        (34, 38, "最初の IFD の位置（MM からカウントして 8 バイト目）", INK),
        (38, 40, "IFD に入っているエントリの数（1 個）", INK),
        (40, 42, "タグ番号 0x0112（Orientation）", OCHRE),
        (42, 44, "値の型 3（16 ビットの整数）", OCHRE),
        (44, 48, "値の個数 1", OCHRE),
        (48, 52, "値 6（4 バイトの枠の先頭 2 バイトに入る）", OCHRE),
        (52, 56, "次の IFD は無い", INK),
        (56, 60, "量子化テーブル（DQT）。ほかの表を挟んで符号化データが続く", SUB),
    ]
    pad, lh = 24 * S, 38 * S
    fm, fj = font(19, mono=True), font(19)
    head = 40 * S
    hexw = 3 * 20 * fm.getlength("0") / 2 + 40 * S
    W = int(pad * 2 + 110 * S + hexw + 600 * S)
    H = pad * 2 + head + lh * len(rows) + 10 * S
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    fh = font(16)
    d.text((pad, pad), "何バイト目", font=fh, fill=SUB)
    d.text((pad + 110 * S, pad), "バイト列（16 進数）", font=fh, fill=SUB)
    d.text((pad + 110 * S + hexw, pad), "意味", font=fh, fill=SUB)
    d.line((pad, pad + head - 10 * S, W - pad, pad + head - 10 * S), fill=LINE, width=S)
    for i, (a, b, label, color) in enumerate(rows):
        y = pad + head + i * lh
        if color == OCHRE:
            d.rectangle((pad - 8 * S, y - 4 * S, W - pad + 8 * S, y + lh - 8 * S), fill="#fbf3e2")
        d.text((pad, y), f"{a:>4}", font=fm, fill=SUB)
        chunk = data[a:b]
        s = " ".join(f"{x:02X}" for x in chunk[:8]) + (" …" if len(chunk) > 8 else "")
        d.text((pad + 110 * S, y), s, font=fm, fill=color if color != SUB else INK)
        d.text((pad + 110 * S + hexw, y + 1 * S), label, font=fj, fill=INK if color != SUB else SUB)
    save(c, "bytes.webp")


def eight():
    names = {
        1: "そのまま", 2: "左右反転", 3: "180° 回す", 4: "上下反転",
        5: "左右反転して\n反時計回りに 90°", 6: "時計回りに 90°", 7: "左右反転して\n時計回りに 90°",
        8: "反時計回りに 90°",
    }
    box, gap, pad = 190 * S, 22 * S, 24 * S
    W = pad * 2 + box * 4 + gap * 3
    rowh = 38 * S + box + 72 * S
    H = pad * 2 + rowh * 2
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    for v in range(1, 9):
        i = v - 1
        x = pad + (i % 4) * (box + gap)
        y = pad + (i // 4) * rowh
        cx = x + box / 2
        ctext(d, cx, y, f"Orientation = {v}", font(20), OCHRE if v == 6 else INK)
        top = y + 36 * S
        d.rectangle((x, top, x + box, top + box), fill=PALE)
        im = fit(Image.open(OUT / f"owl_o{v}.jpg"), box - 14 * S)
        c.paste(im, (int(cx - im.width / 2), int(top + (box - im.height) / 2)))
        for j, line in enumerate(names[v].split("\n")):
            ctext(d, cx, top + box + 8 * S + j * 27 * S, line, font(18), SUB)
    save(c, "eight.webp")


def browser():
    items = [
        ("デフォルト（from-image）", "同じオリジン", chrome(OUT / "owl_o6.jpg"), True),
        ("image-orientation: none", "同じオリジン", chrome(OUT / "owl_o6.jpg", "image-orientation:none"), False),
        ("image-orientation: none", "file:// で開く（別オリジン）",
         chrome(OUT / "owl_o6.jpg", "image-orientation:none", origin="file"), True),
    ]
    box, gap, pad = 240 * S, 26 * S, 24 * S
    W = pad * 2 + box * len(items) + gap * (len(items) - 1)
    H = pad + 74 * S + box + 12 * S + 40 * S + pad
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    for i, (title, note, img, ok) in enumerate(items):
        x = pad + i * (box + gap)
        cx = x + box / 2
        ctext(d, cx, pad, title, font(19))
        ctext(d, cx, pad + 36 * S, note, font(17), SUB)
        top = pad + 74 * S
        d.rectangle((x, top, x + box, top + box), fill=PALE)
        im = fit(img, box - 16 * S)
        c.paste(im, (int(cx - im.width / 2), int(top + (box - im.height) / 2)))
        ctext(d, cx, top + box + 12 * S, "回して表示" if ok else "回さずに表示", font(22), BLUE if ok else RED)
    save(c, "browser.webp")


def chunks():
    rows = [
        ("eXIf が IDAT の前（仕様どおり）", ["IHDR", "iCCP", "eXIf", "IDAT", "IEND"], 3, True),
        ("eXIf を IDAT の後段へ移した", ["IHDR", "iCCP", "IDAT", "eXIf", "IEND"], 2, False),
    ]
    bw, bh, gap, pad = 120 * S, 56 * S, 18 * S, 28 * S
    left = 300 * S
    W = pad * 2 + left + 5 * bw + 4 * gap + 40 * S
    rowh = 150 * S
    H = pad + 40 * S + rowh * 2
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    arrow(d, pad + left, pad + 14 * S, pad + left + 5 * bw + 4 * gap)
    d.text((pad, pad), "先頭から順に受け取る", font=font(17), fill=SUB)
    for r, (title, names, start, ok) in enumerate(rows):
        y = pad + 48 * S + r * rowh
        d.text((pad, y + 14 * S), title, font=font(18), fill=INK)
        for i, n in enumerate(names):
            x = pad + left + i * (bw + gap)
            fill = "#fbf3e2" if n == "eXIf" else ("#e8eef5" if n == "IDAT" else PALE)
            outline = OCHRE if n == "eXIf" else (BLUE if n == "IDAT" else LINE)
            d.rounded_rectangle((x, y, x + bw, y + bh), radius=6 * S, fill=fill, outline=outline, width=2 * S)
            ctext(d, x + bw / 2, y + 12 * S, n, font(19, mono=True), INK)
        # 表示を始める時点（IDAT を受け取り始めた所）
        xs = pad + left + start * (bw + gap) - gap / 2
        d.line((xs, y - 10 * S, xs, y + bh + 10 * S), fill=RED, width=3 * S)
        msg = ("赤い線（画像データの開始位置）より前に eXIf → Chrome は回して表示" if ok
               else "赤い線（画像データの開始位置）より後段に eXIf → Chrome は回さずに表示")
        d.text((pad + left, y + bh + 16 * S), msg, font=font(16), fill=BLUE if ok else RED)
    save(c, "chunks.webp")


def double():
    src = OUT / "owl_o6.jpg"
    up = ImageOps.exif_transpose(Image.open(src))
    steps = [
        ("① ファイル", "画素は横、タグ 6", Image.open(src)),
        ("② exif_transpose", "画素を回して Orientation を外す", up),
        ("③ save(exif=元の info[\"exif\"])", "回す前のタグ 6 が戻る", up),
        ("④ タグに従って直す", "Orientation 6 でもう 90° 回る", shown(OUT / "pillow_transpose_old_exif.jpg")),
    ]
    box, gap, pad = 240 * S, 56 * S, 24 * S
    W = pad * 2 + box * 4 + gap * 3
    H = pad + 72 * S + box + 50 * S + pad
    c = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(c)
    tags = ["Orientation 6", "Orientation なし", "Orientation 6", ""]
    for i, (title, note, img) in enumerate(steps):
        x = pad + i * (box + gap)
        cx = x + box / 2
        ctext(d, cx, pad, title, font(22), RED if i == 3 else INK)
        ctext(d, cx, pad + 36 * S, note, font(18), SUB)
        top = pad + 72 * S
        d.rectangle((x, top, x + box, top + box), fill=PALE)
        im = fit(img, box - 14 * S)
        c.paste(im, (int(cx - im.width / 2), int(top + (box - im.height) / 2)))
        if tags[i]:
            ctext(d, cx, top + box + 10 * S, tags[i], font(20), OCHRE if "6" in tags[i] else SUB)
        else:
            ctext(d, cx, top + box + 10 * S, "時計回りに 90° 回転", font(20), RED)
        if i < 3:
            arrow(d, x + box + 8 * S, top + box / 2, x + box + gap - 8 * S)
    save(c, "double.webp")


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    cover()
    stored()
    hexdump()
    eight()
    double()
    browser()
    chunks()
