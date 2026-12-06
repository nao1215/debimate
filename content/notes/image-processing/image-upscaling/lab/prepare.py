"""元の画像（512×512）と、それを 1/4 に縮めた入力（128×128）を作る。

uv run python prepare.py
  photos/ の写真から元の画像を切り出し、文字と UI の画像は描いて作る。
  work/gt/<名前>.png に元の画像、work/lr/<条件>/<名前>.png に入力を書き出す。
  条件は clean（縮めただけ）と jpeg（縮めた後に JPEG の品質 60 で保存し直した）の 2 つ。
"""
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).parent
WORK = HERE / "work"
SIZE = 512
SCALE = 4
JPEG_QUALITY = 60

SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

# 名前: (写真のファイル名, 元の写真に掛ける倍率, 倍率を掛けた後で切り出す左上)
PHOTOS = {
    "fox": ("Alaska_Red_Fox_(Vulpes_vulpes).jpg", 0.25, (276, 69)),
    "lynx": ("Lynx_kitten.jpg", 0.5, (264, 44)),
    "salt": ("Salineras_de_Maras,_Maras,_Perú,_2015-07-30,_DD_12.JPG", 0.25, (644, 219)),
    "face1": ("Glasses_in_the_city.jpg", 0.5, (259, 44)),
    "face2": ("Lakeside_portrait.jpg", 0.5, (204, 24)),
    "face3": ("Short_hair_portrait.jpg", 0.45, (158, 32)),
}

# OCR で比べる英語の行（text_en の画像に描く文字列と同じ）
TEXT_EN = [
    (34, "Invoice No. 3815-6027"),
    (34, "Total: $1,284.90"),
    (26, "Ship to: 42 Maple Street"),
    (26, "Deliver by 2026-12-18"),
    (20, "Call 090-4417-8352 if late"),
    (20, "Thank you for your order!"),
    (16, "Ref: QX7-B8R-Z25-H0O"),
    (16, "Items: lamp, cable, 3 bolts"),
]


def font(path, size):
    return ImageFont.truetype(path, size)


def photo(name):
    file, scale, (x, y) = PHOTOS[name]
    im = ImageOps.exif_transpose(Image.open(HERE / "photos" / file)).convert("RGB")
    w, h = round(im.width * scale), round(im.height * scale)
    im = im.resize((w, h), Image.Resampling.LANCZOS, reducing_gap=3.0)
    return im.crop((x, y, x + SIZE, y + SIZE))


def text_en():
    im = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(im)
    y = 18
    for size, line in TEXT_EN:
        d.text((20, y), line, font=font(SANS, size), fill="black")
        y += int(size * 1.75)
    return im


def text_ja():
    im = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(im)
    lines = [
        (40, "画像を拡大する"),
        (32, "東京都千代田区丸の内"),
        (32, "営業時間 9時〜18時"),
        (24, "本日の特売は鶏肉と玉ねぎ"),
        (24, "ご予約は前日までにお願いします"),
        (20, "駐車場は建物の裏にあります"),
        (20, "問い合わせ 03-5210-7781"),
        (16, "雨天の場合は中止になることがあります"),
    ]
    y = 16
    for size, line in lines:
        d.text((20, y), line, font=font(CJK, size), fill="black")
        y += int(size * 1.6)
    return im


def text_code():
    im = Image.new("RGB", (SIZE, SIZE), (250, 250, 250))
    d = ImageDraw.Draw(im)
    lines = [
        "def resize(img, w, h):",
        "    if w <= 0 or h <= 0:",
        "        raise ValueError(w, h)",
        "    scale = min(w / img.w,",
        "                h / img.h)",
        "    out = Image.new(img.mode,",
        "                    (w, h))",
        "    for y in range(h):",
        "        for x in range(w):",
        "            u = (x + 0.5) / scale",
        "            v = (y + 0.5) / scale",
        "            out[x, y] = img[u, v]",
        "    return out  # 0O1lI|",
    ]
    colors = [(0, 0, 160), (150, 0, 0), (0, 110, 0), (40, 40, 40)]
    for i, line in enumerate(lines):
        d.text((14, 12 + i * 37), line, font=font(MONO, 22), fill=colors[i % 4])
    return im


def ui_form():
    im = Image.new("RGB", (SIZE, SIZE), (246, 247, 249))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, SIZE, 44), fill=(36, 41, 47))
    d.text((16, 12), "Settings", font=font(SANS, 18), fill="white")
    f = font(SANS, 15)
    y = 64
    for label, value in [("Name", "Aki Tanaka"), ("Email", "aki@example.com"), ("Port", "8080")]:
        d.text((24, y), label, font=f, fill=(60, 60, 60))
        d.rounded_rectangle((120, y - 6, 480, y + 24), radius=4, outline=(180, 186, 194), fill="white")
        d.text((130, y), value, font=f, fill=(20, 20, 20))
        y += 48
    for i, (label, on) in enumerate([("Enable cache", True), ("Send reports", False), ("Dark mode", True)]):
        yy = y + i * 34
        d.rectangle((24, yy, 40, yy + 16), outline=(90, 90, 90), fill=(30, 110, 230) if on else "white")
        if on:
            d.line([(27, yy + 8), (31, yy + 13), (38, yy + 3)], fill="white", width=2)
        d.text((52, yy), label, font=f, fill=(30, 30, 30))
    y += 118
    for i, (v, sel) in enumerate([("Small", False), ("Medium", True), ("Large", False)]):
        cx = 32 + i * 120
        d.ellipse((cx - 8, y, cx + 8, y + 16), outline=(90, 90, 90), fill="white")
        if sel:
            d.ellipse((cx - 4, y + 4, cx + 4, y + 12), fill=(30, 110, 230))
        d.text((cx + 14, y), v, font=f, fill=(30, 30, 30))
    y += 44
    d.rounded_rectangle((24, y, 140, y + 36), radius=6, fill=(30, 110, 230))
    d.text((52, y + 9), "Save", font=font(SANS, 16), fill="white")
    d.rounded_rectangle((156, y, 272, y + 36), radius=6, outline=(160, 160, 160), fill="white")
    d.text((180, y + 9), "Cancel", font=font(SANS, 16), fill=(40, 40, 40))
    d.text((24, y + 56), "Last saved 2026-12-06 14:32", font=font(SANS, 12), fill=(110, 110, 110))
    return im


def ui_table():
    im = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(im)
    f = font(SANS, 14)
    d.text((16, 14), "Orders", font=font(SANS, 20), fill=(20, 20, 20))
    cols = [16, 96, 236, 336, 430]
    head = ["ID", "Customer", "Status", "Amount"]
    y = 56
    d.rectangle((8, y - 6, 504, y + 22), fill=(238, 241, 245))
    for x, h in zip(cols, head):
        d.text((x, y), h, font=f, fill=(70, 70, 70))
    rows = [
        ("1042", "Sato", "Paid", "12,800"),
        ("1043", "Kim", "Pending", "3,450"),
        ("1044", "Garcia", "Paid", "980"),
        ("1045", "Novak", "Refund", "7,120"),
        ("1046", "Ito", "Paid", "15,300"),
        ("1047", "Chen", "Pending", "2,260"),
        ("1048", "Silva", "Paid", "640"),
    ]
    status_color = {"Paid": (20, 130, 60), "Pending": (190, 120, 0), "Refund": (190, 30, 30)}
    for r in rows:
        y += 34
        d.line([(8, y - 8), (504, y - 8)], fill=(225, 228, 232))
        for i, (x, v) in enumerate(zip(cols, r)):
            d.text((x, y), v, font=f, fill=status_color.get(v, (30, 30, 30)) if i == 2 else (30, 30, 30))
    # 棒グラフ
    y0 = 360
    d.text((16, y0 - 22), "Weekly sales", font=font(SANS, 13), fill=(70, 70, 70))
    for i, v in enumerate([40, 72, 55, 90, 64, 30, 81]):
        x = 30 + i * 66
        d.rectangle((x, y0 + 120 - v, x + 36, y0 + 120), fill=(70, 130, 220))
        d.text((x + 8, y0 + 126), "MTWTFSS"[i], font=font(SANS, 12), fill=(90, 90, 90))
    d.line([(20, y0 + 120), (492, y0 + 120)], fill=(120, 120, 120))
    return im


def ui_icons():
    im = Image.new("RGB", (SIZE, SIZE), (250, 250, 250))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, SIZE, 40), fill=(232, 234, 237))
    for i in range(8):
        x = 12 + i * 40
        d.rounded_rectangle((x, 8, x + 24, 32), radius=4, outline=(80, 80, 80), width=2)
        d.line([(x + 6, 20), (x + 18, 20)], fill=(80, 80, 80), width=2)
        if i % 2:
            d.line([(x + 12, 14), (x + 12, 26)], fill=(80, 80, 80), width=2)
    # ファイルの一覧
    f = font(SANS, 14)
    names = ["report_2026.pdf", "photo_0412.jpg", "notes.txt", "backup.tar.gz", "index.html", "data_v2.csv"]
    sizes = ["1.2 MB", "3.8 MB", "4 KB", "220 MB", "18 KB", "640 KB"]
    for i, (n, s) in enumerate(zip(names, sizes)):
        y = 60 + i * 36
        d.rectangle((16, y, 34, y + 22), outline=(100, 100, 100), fill=(255, 255, 255))
        d.polygon([(28, y), (34, y + 6), (28, y + 6)], fill=(180, 180, 180))
        d.text((46, y + 3), n, font=f, fill=(30, 30, 30))
        d.text((400, y + 3), s, font=f, fill=(100, 100, 100))
    # 細い線の図形
    y = 300
    for i in range(12):
        d.line([(16 + i * 8, y), (16 + i * 8, y + 80)], fill=(40, 40, 40), width=1)
    for i in range(10):
        d.line([(130, y + i * 8), (230, y + i * 8)], fill=(40, 40, 40), width=1)
    for r in range(4, 44, 6):
        d.ellipse((300 - r, y + 40 - r, 300 + r, y + 40 + r), outline=(40, 40, 40))
    d.polygon([(380, y + 80), (420, y), (460, y + 80)], outline=(200, 40, 40), width=2)
    d.text((16, 410), "Zoom 100%   Page 3 / 12", font=font(SANS, 13), fill=(60, 60, 60))
    d.text((16, 440), "Free: 41.7 GB of 512 GB", font=font(SANS, 13), fill=(60, 60, 60))
    return im


SYNTH = {
    "text_en": text_en,
    "text_ja": text_ja,
    "text_code": text_code,
    "ui_form": ui_form,
    "ui_table": ui_table,
    "ui_icons": ui_icons,
}

# 写真・顔・文字・UI の 4 つの種類
KIND = {
    "fox": "photo", "lynx": "photo", "salt": "photo",
    "face1": "face", "face2": "face", "face3": "face",
    "text_en": "text", "text_ja": "text", "text_code": "text",
    "ui_form": "ui", "ui_table": "ui", "ui_icons": "ui",
}


def downscale(gt):
    """元の画像を 1/4 に縮める（Pillow の BICUBIC。縮小率に合わせてカーネルを広げる）。"""
    return gt.resize((SIZE // SCALE, SIZE // SCALE), Image.Resampling.BICUBIC)


def jpeg(im):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=JPEG_QUALITY)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def main():
    (WORK / "gt").mkdir(parents=True, exist_ok=True)
    for cond in ("clean", "jpeg"):
        (WORK / "lr" / cond).mkdir(parents=True, exist_ok=True)
    for name in KIND:
        gt = photo(name) if name in PHOTOS else SYNTH[name]()
        gt.save(WORK / "gt" / f"{name}.png")
        lr = downscale(gt)
        lr.save(WORK / "lr" / "clean" / f"{name}.png")
        jpeg(lr).save(WORK / "lr" / "jpeg" / f"{name}.png")
        print(name, gt.size, lr.size)


if __name__ == "__main__":
    main()
