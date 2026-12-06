"""実験に使う画像ファイルを作る。

作るのは自分の PC の中だけで、公開サービスには送らない。
出力先は引数のディレクトリ（既定は work/bombs）。
どのファイルも数 KB〜数 MB で、デコードした後の画素だけが大きい。

    uv run python bombs.py <出力先>
"""

import struct
import sys
import zlib
from pathlib import Path

import pyvips

ROWS_PER_CHUNK = 256


def chunk(kind: bytes, data: bytes) -> bytes:
    """PNG のチャンク 1 つ（長さ・種類・データ・CRC）を返す。"""
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def ihdr(w: int, h: int, depth: int, color: int, interlace: int = 0) -> bytes:
    """IHDR チャンク。color は 0 がグレー、2 が RGB、6 が RGBA。"""
    return chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, color, 0, 0, interlace))


def solid_png(path: Path, w: int, h: int, depth: int, color: int) -> None:
    """全ての画素が 0 の PNG を、行を少しずつ圧縮しながら書く（メモリに画像全体を置かない）。"""
    channels = {0: 1, 2: 3, 6: 4}[color]
    row = b"\x00" + bytes((w * channels * depth + 7) // 8)  # 先頭の 1 バイトはフィルタの種類
    comp = zlib.compressobj(9)
    with path.open("wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(ihdr(w, h, depth, color))
        done = 0
        while done < h:
            n = min(ROWS_PER_CHUNK, h - done)
            data = comp.compress(row * n)
            if data:
                f.write(chunk(b"IDAT", data))
            done += n
        f.write(chunk(b"IDAT", comp.flush()))
        f.write(chunk(b"IEND", b""))


def header_only_png(path: Path, w: int, h: int) -> None:
    """IHDR の幅と高さだけが大きく、画素のデータがほとんど無い PNG。"""
    with path.open("wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(ihdr(w, h, 8, 6))
        f.write(chunk(b"IDAT", zlib.compress(b"\x00" * 1024)))
        f.write(chunk(b"IEND", b""))


def ztxt_png(path: Path, text_bytes: int) -> None:
    """1×1 の PNG に、展開すると text_bytes になる zTXt チャンクを入れる。"""
    comp = zlib.compressobj(9)
    body = b"".join(comp.compress(b"a" * (1 << 20)) for _ in range(text_bytes >> 20))
    body += comp.flush()
    with path.open("wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(ihdr(1, 1, 8, 0))
        f.write(chunk(b"zTXt", b"Comment\x00\x00" + body))
        f.write(chunk(b"IDAT", zlib.compress(b"\x00\x00")))
        f.write(chunk(b"IEND", b""))


def big_screen_gif(path: Path, w: int, h: int) -> None:
    """論理画面（GIF 全体の幅と高さ）だけが大きく、フレームは 1×1 の GIF。"""
    lsd = struct.pack("<HHBBB", w, h, 0x80, 0, 0)  # 2 色のグローバルカラーテーブルを持つ
    palette = b"\x00\x00\x00\xff\xff\xff"
    image = struct.pack("<BHHHHB", 0x2C, 0, 0, 1, 1, 0)
    lzw = bytes([2, 2, 0x44, 0x01, 0])  # 最小の符号長 2 で、画素 1 つを表す LZW のデータ
    with path.open("wb") as f:
        f.write(b"GIF89a" + lsd + palette + image + lzw + b"\x3b")


def big_svg(path: Path, w: int, h: int) -> None:
    """width と height だけが大きい SVG。"""
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 10 10"><rect width="10" height="10" fill="#c33"/></svg>\n'
    )


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / "work" / "bombs")
    out.mkdir(parents=True, exist_ok=True)

    # 同じ幅と高さで、ビット深度と色の数だけを替えた PNG
    solid_png(out / "png_1bit_20000.png", 20000, 20000, 1, 0)
    solid_png(out / "png_gray8_20000.png", 20000, 20000, 8, 0)
    solid_png(out / "png_rgb8_20000.png", 20000, 20000, 8, 2)
    solid_png(out / "png_rgba8_20000.png", 20000, 20000, 8, 6)
    # Pillow の 2 段の閾値の前後
    for side in (9000, 10000, 13000, 13400, 13500):
        solid_png(out / f"png_rgba8_{side}.png", side, side, 8, 6)
    header_only_png(out / "png_header_100000.png", 100000, 100000)
    ztxt_png(out / "png_ztxt_1g.png", 1 << 30)
    big_screen_gif(out / "gif_screen_65535.gif", 65535, 65535)
    big_svg(out / "svg_100000.svg", 100000, 100000)

    # インターレース（Adam7）の PNG と、ベースラインとプログレッシブの JPEG。libvips で書く
    gray = pyvips.Image.black(20000, 20000).cast("uchar")
    gray.pngsave(str(out / "png_gray8_20000_interlace.png"), interlace=True, compression=9)
    mid = (gray + 128).cast("uchar")
    mid.jpegsave(str(out / "jpeg_20000_baseline.jpg"), Q=50)
    mid.jpegsave(str(out / "jpeg_20000_progressive.jpg"), Q=50, interlace=True)

    # 可逆の WebP は 16383×16383 が上限
    black = pyvips.Image.black(16383, 16383, bands=3).cast("uchar")
    black.webpsave(str(out / "webp_16383.webp"), lossless=True, effort=4)

    for p in sorted(out.iterdir()):
        print(f"{p.name}\t{p.stat().st_size}")


if __name__ == "__main__":
    main()
