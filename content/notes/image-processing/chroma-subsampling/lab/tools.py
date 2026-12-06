"""ツールごとに、quality だけを指定した時（サンプリングを指定しない時）の色差のサンプリングを調べる。

入力は inputs/text.png（赤い文字を青い背景に置いた画像）。
JPEG は SOF セグメントのサンプリング係数、AVIF は av1C ボックス、動画は ffprobe の pix_fmt で見る。
ge5 は元の PNG と比べて ΔE00 が 5 以上の画素の割合（%）。

使うもの: Pillow、pyvips、ImageMagick（magick）、IJG の cjpeg、ffmpeg・ffprobe、Google Chrome。
出力は output/tools.txt。
"""

import base64
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pyvips
from PIL import Image

from common import INPUTS, avif_sampling, de00, decode, jpeg_sampling, load

SRC = INPUTS / "text.png"


def ge5(rgb, data):
    return (de00(rgb, decode(data)) >= 5).mean() * 100


def row(tool, setting, sampling, data, rgb):
    print(f"{tool}\t{setting}\t{sampling}\t{len(data)}\t{ge5(rgb, data):.2f}")


def pillow(rgb):
    im = Image.fromarray(rgb)
    for q in (None, 75, 90, 95, 100):
        buf = io.BytesIO()
        im.save(buf, "JPEG", **({} if q is None else {"quality": q}))
        data = buf.getvalue()
        row("Pillow JPEG", "既定" if q is None else f"quality={q}", jpeg_sampling(data), data, rgb)
    for q in (None, 90, 100):
        buf = io.BytesIO()
        im.save(buf, "WEBP", **({} if q is None else {"quality": q}))
        data = buf.getvalue()
        row("Pillow WebP（lossy）", "既定" if q is None else f"quality={q}", "4:2:0（VP8）", data, rgb)
    buf = io.BytesIO()
    im.save(buf, "WEBP", lossless=True)
    row("Pillow WebP", "lossless=True", "なし（RGB）", buf.getvalue(), rgb)
    for q in (None, 90, 100):
        buf = io.BytesIO()
        im.save(buf, "AVIF", **({} if q is None else {"quality": q}))
        data = buf.getvalue()
        row("Pillow AVIF", "既定" if q is None else f"quality={q}", avif_sampling(data), data, rgb)
    buf = io.BytesIO()
    im.save(buf, "AVIF", quality=90, subsampling="4:4:4")
    data = buf.getvalue()
    row("Pillow AVIF", "quality=90, subsampling=4:4:4", avif_sampling(data), data, rgb)


def vips(rgb):
    im = pyvips.Image.new_from_file(str(SRC))
    for q in (None, 75, 89, 90, 100):
        data = im.jpegsave_buffer(**({} if q is None else {"Q": q}))
        row("libvips jpegsave", "既定" if q is None else f"Q={q}", jpeg_sampling(data), data, rgb)


def magick(rgb, tmp):
    for q in (None, 75, 89, 90, 100):
        out = tmp / "m.jpg"
        subprocess.run(["magick", str(SRC), *([] if q is None else ["-quality", str(q)]), str(out)], check=True)
        data = out.read_bytes()
        row("ImageMagick", "既定" if q is None else f"-quality {q}", jpeg_sampling(data), data, rgb)


def cjpeg(rgb, tmp):
    ppm = tmp / "in.ppm"
    Image.fromarray(rgb).save(ppm)
    for q in (None, 75, 90, 100):
        r = subprocess.run(
            ["cjpeg", *([] if q is None else ["-quality", str(q)]), str(ppm)], check=True, capture_output=True
        )
        row("cjpeg（IJG 9f）", "既定" if q is None else f"-quality {q}", jpeg_sampling(r.stdout), r.stdout, rgb)


def ffmpeg(rgb, tmp):
    out = tmp / "f.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(SRC), str(out)], check=True)
    data = out.read_bytes()
    row("ffmpeg（mjpeg）", "既定", jpeg_sampling(data), data, rgb)
    for codec, ext in (("libx264", "mp4"), ("libx265", "mp4"), ("libvpx-vp9", "webm"), ("libsvtav1", "mp4")):
        out = tmp / f"v.{ext}"
        r = subprocess.run(
            ["ffmpeg", "-v", "warning", "-y", "-loop", "1", "-i", str(SRC), "-t", "1", "-r", "10", "-c:v", codec, str(out)],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            print(f"ffmpeg {codec}\t既定\t失敗: {r.stderr.strip().splitlines()[-1]}")
            continue
        pix = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt", "-of", "csv=p=0", str(out)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        frame = tmp / "frame.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-frames:v", "1", str(frame)], check=True)
        back = np.asarray(Image.open(frame).convert("RGB"))
        g = (de00(rgb, back) >= 5).mean() * 100
        print(f"ffmpeg {codec}\t既定（PNG を入力）\t{pix}\t{out.stat().st_size}\t{g:.2f}")


PAGE = """<!DOCTYPE html><html><body><pre id="out"></pre><script>
const img = new Image();
img.onload = () => {{
  const c = document.createElement("canvas");
  c.width = img.width; c.height = img.height;
  c.getContext("2d").drawImage(img, 0, 0);
  const res = {{}};
  res["image/jpeg 既定"] = c.toDataURL("image/jpeg");
  for (const q of [0.75, 0.9, 0.92, 1.0]) res["image/jpeg " + q] = c.toDataURL("image/jpeg", q);
  res["image/webp 既定"] = c.toDataURL("image/webp");
  res["image/webp 1.0"] = c.toDataURL("image/webp", 1.0);
  document.getElementById("out").textContent = JSON.stringify(res);
}};
img.src = "{src}";
</script></body></html>"""


def chrome(rgb, tmp):
    png = tmp / "text.png"
    png.write_bytes(SRC.read_bytes())
    html = tmp / "page.html"
    html.write_text(PAGE.format(src=png.name), encoding="utf-8")
    with tempfile.TemporaryDirectory(dir=tmp) as prof:
        dom = subprocess.run(
            [
                "google-chrome",
                "--headless=new",
                "--disable-gpu",
                "--allow-file-access-from-files",
                f"--user-data-dir={prof}",
                "--virtual-time-budget=5000",
                "--dump-dom",
                html.as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        ).stdout
    res = json.loads(re.search(r'<pre id="out">(.*?)</pre>', dom, re.S).group(1))
    for key, url in res.items():
        mime, q = key.split(" ")
        data = base64.b64decode(url.split(",", 1)[1])
        if mime == "image/jpeg":
            row("Chrome toDataURL JPEG", q, jpeg_sampling(data), data, rgb)
        else:
            kind = "なし（VP8L、lossless）" if b"VP8L" in data else "4:2:0（VP8）"
            assert b"VP8 " in data or b"VP8L" in data
            row("Chrome toDataURL WebP", q, kind, data, rgb)


def reencode(rgb, tmp):
    """JPEG を読み込んで半分に縮小し、quality を指定せずに JPEG で書き出す。"""
    print()
    print("JPEG を入力にして半分に縮小（quality を指定しない）")
    print("入力\tImageMagick\tPillow\tlibvips")
    for q, s in ((95, "4:2:0"), (95, "4:4:4"), (85, "4:4:4"), (70, "4:4:4")):
        src = tmp / f"in_{q}.jpg"
        Image.fromarray(rgb).save(src, "JPEG", quality=q, subsampling={"4:4:4": 0, "4:2:0": 2}[s])
        out = tmp / "out.jpg"
        subprocess.run(["magick", str(src), "-resize", "50%", str(out)], check=True)
        mq = subprocess.run(["identify", "-format", "%Q", str(out)], capture_output=True, text=True).stdout
        m = f"{jpeg_sampling(out.read_bytes())}（quality {mq}）"
        buf = io.BytesIO()
        im = Image.open(src)
        im.resize((im.width // 2, im.height // 2)).save(buf, "JPEG")
        p = jpeg_sampling(buf.getvalue())
        v = jpeg_sampling(pyvips.Image.new_from_file(str(src)).resize(0.5).jpegsave_buffer())
        print(f"quality {q}、{s}\t{m}\t{p}\t{v}")


def main():
    rgb = load("text")
    print("tool\tsetting\tsampling\tbytes\tge5")
    with tempfile.TemporaryDirectory(dir=INPUTS) as t:
        tmp = Path(t)
        pillow(rgb)
        vips(rgb)
        magick(rgb, tmp)
        cjpeg(rgb, tmp)
        ffmpeg(rgb, tmp)
        chrome(rgb, tmp)
        reencode(rgb, tmp)


if __name__ == "__main__":
    main()
