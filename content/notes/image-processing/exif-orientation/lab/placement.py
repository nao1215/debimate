"""Exif のチャンクを画像データの前と後ろに置いた PNG・WebP を作り、Chrome で表示した向きを判定する。

使い方: uv run python placement.py > output/placement.txt
samples.py を先に動かしておく。PNG は eXIf を IDAT の後ろへ、WebP は EXIF を VP8 の前へ動かす。
チャンクの中身（PNG は CRC も含む）は変えず、並びだけを入れ替える。
"""

import struct
from pathlib import Path

from PIL import Image

from orient import looks
from tools import UP, chrome

OUT = Path(__file__).parent / "output"


def png_chunks(data):
    i, out = 8, []
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        out.append(data[i:i + 12 + n])
        i += 12 + n
    return out


def riff_chunks(data):
    i, out = 12, []
    while i < len(data):
        n = struct.unpack("<I", data[i + 4:i + 8])[0]
        out.append(data[i:i + 8 + n + (n & 1)])
        i += 8 + n + (n & 1)
    return out


def png_exif_after_idat(src, dst):
    data = src.read_bytes()
    chunks = png_chunks(data)
    exif = [c for c in chunks if c[4:8] == b"eXIf"]
    rest = [c for c in chunks if c[4:8] != b"eXIf"]
    iend = rest.pop()  # IEND の直前に置く
    dst.write_bytes(data[:8] + b"".join(rest + exif + [iend]))


def webp_exif_before_vp8(src, dst):
    data = src.read_bytes()
    chunks = riff_chunks(data)
    exif = [c for c in chunks if c[:4] == b"EXIF"]
    rest = [c for c in chunks if c[:4] != b"EXIF"]
    dst.write_bytes(data[:12] + b"".join(rest[:1] + exif + rest[1:]))  # VP8X の直後


def order(path):
    data = path.read_bytes()
    if path.suffix == ".png":
        names = [c[4:8].decode() for c in png_chunks(data)]
    else:
        names = [c[:4].decode().strip() for c in riff_chunks(data)]
    return " → ".join(n for i, n in enumerate(names) if i == 0 or n != names[i - 1])


def main():
    cases = [OUT / "owl_o6.png", OUT / "owl_o6_exif_after.png",
             OUT / "owl_o6.webp", OUT / "owl_o6_exif_before.webp"]
    png_exif_after_idat(cases[0], cases[1])
    webp_exif_before_vp8(cases[2], cases[3])
    for p in cases:
        shot = chrome(p)
        tag = Image.open(p).getexif().get(0x0112)
        print(f"{p.name:<26} {order(p):<34} タグ {tag}  Chrome: {looks(shot, UP)}")


if __name__ == "__main__":
    main()
