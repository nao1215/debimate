"""Orientation 6 の画像を、ライブラリとツールで開いたり縮めたりして、見える向きを判定する。

使い方: uv run python tools.py > output/tools.txt
samples.py を先に動かしておく。ImageMagick（magick）、exiftool、Google Chrome を使う。
ファイルを書き出す処理は、書き出したファイルをタグに従って表示した時の向きで判定する。
"""

import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import pyvips
from PIL import Image, ImageOps

from orient import looks

OUT = Path(__file__).parent / "output"
UP = Image.open(OUT / "upright.png").convert("RGB")


def shown(path):
    """ファイルを、Orientation のタグに従って表示した時の絵（タグを守るビューアーの見え方）。"""
    return ImageOps.exif_transpose(Image.open(path))


def tag(path):
    return Image.open(path).getexif().get(0x0112)


def row(name, img, note=""):
    print(f"  {name:<44} {img.width}x{img.height}  {looks(img, UP)}{note}")


def run(*cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def chrome(path, css="", origin="http"):
    """img 要素で 1 枚表示して撮り、黒い背景を除いて切り出す。

    file:// で開くと画像が別オリジン扱いになり、image-orientation: none が効かないので、
    ローカルの HTTP サーバーから同じオリジンで配る。
    """
    tmp = Path(tempfile.mkdtemp())
    (tmp / path.name).write_bytes(path.read_bytes())
    (tmp / "page.html").write_text(
        "<!DOCTYPE html><html><body style='margin:0;background:#000'>"
        f'<img src="{path.name}" style="display:block;{css}"></body></html>'
    )
    if origin == "file":  # file:// で開くと、画像は別オリジンとして扱われる
        shot = tmp / "shot.png"
        run("google-chrome", "--headless=new", "--disable-gpu", "--force-device-scale-factor=1",
            "--hide-scrollbars", "--window-size=1300,1300", "--virtual-time-budget=3000",
            f"--screenshot={shot}", f"file://{tmp}/page.html")
        return crop(shot)
    with socket.socket() as sock:  # 空いているポートを選ぶ
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/page.html"
    server = subprocess.Popen(["python3", "-m", "http.server", str(port), "--bind", "127.0.0.1"],
                              cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(url, timeout=1).read()
                break
            except OSError:
                time.sleep(0.1)
        shot = tmp / "shot.png"
        run("google-chrome", "--headless=new", "--disable-gpu", "--force-device-scale-factor=1",
            "--hide-scrollbars", "--window-size=1300,1300", "--virtual-time-budget=3000",
            f"--screenshot={shot}", url)
    finally:
        server.terminate()
        server.wait()
    return crop(shot)


def crop(shot):
    """撮った画面から、黒い背景を除いて画像の所だけを切り出す。"""
    page = np.asarray(Image.open(shot).convert("RGB"))
    ys = np.where(page.max(axis=(1, 2)) > 0)[0]
    xs = np.where(page.max(axis=(0, 2)) > 0)[0]
    return Image.fromarray(page[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1])


def jpeg():
    src = OUT / "owl_o6.jpg"
    print(f"JPEG（画素は 1200x900、Orientation 6）")

    print("読み込んだ画素")
    row("Pillow Image.open", Image.open(src))
    row("Pillow ImageOps.exif_transpose", ImageOps.exif_transpose(Image.open(src)))
    a = cv2.imread(str(src))
    row("OpenCV imread", Image.fromarray(a[..., ::-1]))
    a = cv2.imread(str(src), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    row("OpenCV imread + IMREAD_IGNORE_ORIENTATION", Image.fromarray(a[..., ::-1]))
    v = pyvips.Image.new_from_file(str(src))
    row("libvips new_from_file", Image.fromarray(v.numpy()))
    row("libvips autorot", Image.fromarray(v.autorot().numpy()))

    print("書き出したファイルを、タグに従って表示")
    im = Image.open(src)
    im.thumbnail((256, 256))
    p = OUT / "pillow_thumbnail.jpg"
    im.save(p)
    row("Pillow thumbnail → save", shown(p), f"（タグ {tag(p)}）")

    im = Image.open(src)
    im.thumbnail((256, 256))
    p = OUT / "pillow_thumbnail_exif.jpg"
    im.save(p, exif=Image.open(src).getexif())
    row("Pillow thumbnail → save(exif=元の Exif)", shown(p), f"（タグ {tag(p)}）")

    im = Image.open(src)
    up = ImageOps.exif_transpose(im)
    p = OUT / "pillow_transpose_old_exif.jpg"
    up.save(p, exif=im.info["exif"])
    row("Pillow exif_transpose → save(exif=元の info)", shown(p), f"（タグ {tag(p)}）")

    p = OUT / "pillow_transpose_exif.jpg"
    up.save(p, exif=up.getexif())
    row("Pillow exif_transpose → save(exif=回した後)", shown(p), f"（タグ {tag(p)}）")

    t = pyvips.Image.thumbnail(str(src), 256)
    p = OUT / "vips_thumbnail.jpg"
    t.write_to_file(str(p))
    row("libvips thumbnail", shown(p), f"（タグ {tag(p)}）")

    for name, args in [
        ("ImageMagick -resize 25%", ["-resize", "25%"]),
        ("ImageMagick -strip -resize 25%", ["-strip", "-resize", "25%"]),
        ("ImageMagick -auto-orient -strip -resize 25%", ["-auto-orient", "-strip", "-resize", "25%"]),
    ]:
        p = OUT / ("magick_" + "_".join(a.strip("-%") for a in args) + ".jpg")
        run("magick", str(src), *args, str(p))
        row(name, shown(p), f"（タグ {tag(p)}）")

    p = OUT / "exiftool_all.jpg"
    p.unlink(missing_ok=True)
    run("exiftool", "-q", "-all=", "-o", str(p), str(src))
    row("exiftool -all=（メタデータを全て消す）", shown(p), f"（タグ {tag(p)}）")

    print("ブラウザで表示")
    row("Chrome img（既定）", chrome(src))
    row("Chrome img（image-orientation: none）", chrome(src, "image-orientation:none"))
    row("Chrome img（none、file:// で開く）", chrome(src, "image-orientation:none", origin="file"))


def eight():
    print("Orientation 1〜8（タグを守って開いた時の向き）")
    for v in range(1, 9):
        p = OUT / f"owl_o{v}.jpg"
        v8 = Image.fromarray(pyvips.Image.new_from_file(str(p)).autorot().numpy())
        print(f"  {v}: 画素のまま {looks(Image.open(p), UP)}、Pillow exif_transpose "
              f"{looks(ImageOps.exif_transpose(Image.open(p)), UP)}、libvips autorot {looks(v8, UP)}")


def formats():
    print("形式ごと（画素は 1200x900、向きは時計回りに 90° と記録）")
    paths = [OUT / f"owl_o6.{e}" for e in ("jpg", "png", "webp", "avif")]
    for p in paths:
        print(f" {p.suffix[1:].upper()}")
        row("Pillow ImageOps.exif_transpose", ImageOps.exif_transpose(Image.open(p)))
        a = cv2.imread(str(p))
        row("OpenCV imread", Image.fromarray(a[..., ::-1]))
        row("libvips autorot", Image.fromarray(pyvips.Image.new_from_file(str(p)).autorot().numpy()[..., :3]))
        q = OUT / f"magick_auto_{p.suffix[1:]}.png"
        run("magick", str(p), "-auto-orient", str(q))
        row("ImageMagick -auto-orient", Image.open(q))
        row("Chrome img", chrome(p))
    p = OUT / "owl_o6.tiff"
    print(" TIFF")
    row("Pillow ImageOps.exif_transpose", ImageOps.exif_transpose(Image.open(p)))
    for name, flags in [("OpenCV imread", cv2.IMREAD_COLOR),
                        ("OpenCV imread + IMREAD_IGNORE_ORIENTATION", cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)]:
        a = cv2.imread(str(p), flags)
        print(f"  {name:<44} " + ("読み込めない" if a is None else f"{looks(Image.fromarray(a[..., ::-1]), UP)}"))
    row("libvips autorot", Image.fromarray(pyvips.Image.new_from_file(str(p)).autorot().numpy()[..., :3]))
    q = OUT / "magick_auto_tiff.png"
    run("magick", str(p), "-auto-orient", str(q))
    row("ImageMagick -auto-orient", Image.open(q))


if __name__ == "__main__":
    print(f"Pillow {Image.__version__}、OpenCV {cv2.__version__}、libvips {pyvips.version(0)}.{pyvips.version(1)}.{pyvips.version(2)}")
    print(subprocess.run(["magick", "-version"], capture_output=True, text=True).stdout.splitlines()[0])
    print("exiftool", subprocess.run(["exiftool", "-ver"], capture_output=True, text=True).stdout.strip())
    print(subprocess.run(["google-chrome", "--version"], capture_output=True, text=True).stdout.strip(), "（headless、GPU なし）")
    print()
    eight()
    print()
    jpeg()
    print()
    formats()
