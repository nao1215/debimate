"""よく使う道具で Adobe RGB の写真を縮めて保存し、プロファイルが残るかと、表示した時の色差を見る。

色差は、元の写真の本来の色と、書き出したファイルを表示する側の解釈（プロファイルがあればそれ、
無ければ sRGB）で読んだ色を、どちらも幅 64 画素に縮めてから比べた ΔE00 の平均。
縮め方と JPEG の圧縮で生じる細かい差を除き、色の変わり方だけを見るために、細部が消えるまで縮める。

    uv run python tools.py > output/tools.txt
"""

import subprocess
from pathlib import Path

import cv2
import pyvips
from PIL import Image, ImageCms

from common import de00, load, profile_name, shown_lab, true_lab

COARSE = 64

SRC = Path("photos/bali.jpg")
OUT = Path("output")
SIZE = 480


def run(*args):
    subprocess.run(args, check=True, capture_output=True)


def pillow():
    im = Image.open(SRC)
    im.thumbnail((SIZE, SIZE))
    yield "Pillow  thumbnail → save（JPEG）", "pillow.jpg", lambda p: im.save(p, quality=90)
    yield "Pillow  thumbnail → save（PNG）", "pillow.png", lambda p: im.save(p)
    yield "Pillow  thumbnail → save（WebP）", "pillow.webp", lambda p: im.save(p, quality=90)
    yield "Pillow  thumbnail → save（AVIF）", "pillow.avif", lambda p: im.save(p, quality=90)
    yield ("Pillow  thumbnail → save（JPEG、icc_profile を渡す）", "pillow_icc.jpg",
           lambda p: im.save(p, quality=90, icc_profile=im.info["icc_profile"]))
    resized = Image.open(SRC).resize((SIZE, round(SIZE * im.height / im.width)))
    yield "Pillow  resize → save（PNG）", "pillow_resize.png", lambda p: resized.save(p)

    def convert(p):
        src = ImageCms.ImageCmsProfile(__import__("io").BytesIO(im.info["icc_profile"]))
        ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB")).save(p, quality=90)
    yield "Pillow  thumbnail → ImageCms で sRGB に変換 → save（JPEG）", "pillow_cms.jpg", convert


def opencv():
    def write(p):
        img = cv2.imread(str(SRC))
        h, w = img.shape[:2]
        cv2.imwrite(str(p), cv2.resize(img, (SIZE, round(SIZE * h / w)), interpolation=cv2.INTER_AREA),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
    yield "OpenCV  imread → resize → imwrite（JPEG）", "opencv.jpg", write


def vips():
    yield ("libvips  thumbnail → 保存（JPEG）", "vips.jpg",
           lambda p: pyvips.Image.thumbnail(str(SRC), SIZE).write_to_file(str(p), Q=90))
    yield ("libvips  thumbnail（export_profile=srgb）→ 保存（JPEG）", "vips_srgb.jpg",
           lambda p: pyvips.Image.thumbnail(str(SRC), SIZE, export_profile="srgb").write_to_file(str(p), Q=90))
    yield ("libvips  thumbnail → 保存（JPEG、keep=none）", "vips_keep_none.jpg",
           lambda p: pyvips.Image.thumbnail(str(SRC), SIZE).write_to_file(str(p), Q=90, keep="none"))


def magick():
    srgb = OUT / "srgb.icc"
    srgb.write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    geo = f"{SIZE}x{SIZE}"
    yield "ImageMagick  -resize", "magick_resize.jpg", lambda p: run("magick", SRC, "-resize", geo, "-quality", "90", p)
    yield "ImageMagick  -thumbnail", "magick_thumbnail.jpg", lambda p: run("magick", SRC, "-thumbnail", geo, "-quality", "90", p)
    yield ("ImageMagick  -strip -resize", "magick_strip.jpg",
           lambda p: run("magick", SRC, "-strip", "-resize", geo, "-quality", "90", p))
    yield ("ImageMagick  -resize -profile sRGB -strip", "magick_profile_strip.jpg",
           lambda p: run("magick", SRC, "-resize", geo, "-profile", srgb, "-strip", "-quality", "90", p))


def exiftool():
    def strip_all(p):
        p.write_bytes(SRC.read_bytes())
        run("exiftool", "-q", "-overwrite_original", "-all=", p)

    def keep_icc(p):
        p.write_bytes(SRC.read_bytes())
        run("exiftool", "-q", "-overwrite_original", "-all=", "--icc_profile:all", p)
    yield "ExifTool  -all=（縮めない）", "exiftool_all.jpg", strip_all
    yield "ExifTool  -all= --icc_profile:all（縮めない）", "exiftool_keep_icc.jpg", keep_icc


def main():
    ref = true_lab(load(SRC))
    ref = ref.resize(COARSE / ref.width)
    print(f"入力: {SRC.name}（{profile_name(SRC)}、{load(SRC).width}×{load(SRC).height}）")
    print("処理  残ったプロファイル  表示した時の ΔE00（平均）  ファイルのバイト数")
    for group in (pillow, opencv, vips, magick, exiftool):
        for label, name, write in group():
            path = OUT / name
            write(path)
            img = pyvips.Image.new_from_file(str(path))
            print(f"{label}  {profile_name(path)}  {de00(ref, shown_lab(img).resize(COARSE / img.width)).mean():.2f}  {path.stat().st_size}")


if __name__ == "__main__":
    main()
