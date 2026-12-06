"""英語の文字の画像を OCR に掛け、元の文字列とどれだけ違うかを数える。

uv run python ocr.py > output/ocr.txt
  work/sr/<条件>/<方法>/text_en.png の各行を切り出して Tesseract（英語、1 行のモード）に渡す。
  文字の誤り率は、元の文字列から OCR の結果への編集距離（Levenshtein）を元の文字数で割った値。
  元の画像（gt）でも同じことをして、OCR そのものの誤りを確かめる。
"""
from pathlib import Path

import pytesseract
from PIL import Image

from prepare import TEXT_EN

HERE = Path(__file__).parent
WORK = HERE / "work"
METHODS = ["bicubic", "lanczos", "swinir", "realesrnet", "realesrgan", "swinir_gan"]


def lines():
    """prepare.text_en と同じ位置に描いた各行の (上端, 下端, 文字列)。"""
    y = 18
    for size, text in TEXT_EN:
        yield y - 6, y + int(size * 1.35), text
        y += int(size * 1.75)


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def ocr(img, top, bottom):
    crop = img.crop((0, top, img.width, bottom)).convert("L")
    # Tesseract は文字の高さが 30 画素前後で安定するので 2 倍にして渡す
    crop = crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.LANCZOS)
    return pytesseract.image_to_string(crop, lang="eng", config="--psm 7").strip()


def main():
    targets = [("gt", "gt", WORK / "gt" / "text_en.png")]
    for cond in ("clean", "jpeg"):
        for m in METHODS:
            targets.append((cond, m, WORK / "sr" / cond / m / "text_en.png"))
    for cond, m, path in targets:
        img = Image.open(path)
        errors = total = 0
        print(f"[{cond} {m}]")
        for top, bottom, text in lines():
            got = ocr(img, top, bottom)
            e = levenshtein(text, got)
            errors += e
            total += len(text)
            mark = "" if e == 0 else f"  <- {e} 文字違う"
            print(f"  {text!r:32} {got!r}{mark}")
        print(f"  文字の誤り率 {errors / total:.1%}（{errors} / {total} 文字）")


if __name__ == "__main__":
    main()
