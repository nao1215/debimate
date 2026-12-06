"""スクリーンショット（inputs/screenshot.png）を quality 70〜100 で 1 ずつ JPEG にし、
ツールごとの容量とサンプリングを記録する。サンプリングは指定しない。

ツール: Pillow、libvips（jpegsave）、ImageMagick、cjpeg（IJG 9f）、Chrome の toDataURL。
Chrome は 0.70〜1.00 を 0.01 ずつ渡し、100 倍した値を quality として書く。
出力は output/sweep.txt。
"""

import base64
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pyvips
from PIL import Image

from common import INPUTS, jpeg_sampling, load

SRC = INPUTS / "screenshot.png"
QS = list(range(70, 101))

PAGE = """<!DOCTYPE html><html><body><pre id="out"></pre><script>
const img = new Image();
img.onload = () => {{
  const c = document.createElement("canvas");
  c.width = img.width; c.height = img.height;
  c.getContext("2d").drawImage(img, 0, 0);
  const res = {{}};
  for (let q = 70; q <= 100; q++) res[q] = c.toDataURL("image/jpeg", q / 100);
  document.getElementById("out").textContent = JSON.stringify(res);
}};
img.src = "{src}";
</script></body></html>"""


def chrome(tmp: Path) -> dict[int, bytes]:
    png = tmp / "s.png"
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
                "--virtual-time-budget=10000",
                "--dump-dom",
                html.as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=180,
        ).stdout
    res = json.loads(re.search(r'<pre id="out">(.*?)</pre>', dom, re.S).group(1))
    return {int(k): base64.b64decode(v.split(",", 1)[1]) for k, v in res.items()}


def main():
    rgb = load("screenshot")
    im = Image.fromarray(rgb)
    vim = pyvips.Image.new_from_file(str(SRC))
    print("tool\tquality\tsampling\tbytes")
    with tempfile.TemporaryDirectory(dir=INPUTS) as t:
        tmp = Path(t)
        ppm = tmp / "in.ppm"
        im.save(ppm)
        web = chrome(tmp)
        for q in QS:
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=q)
            out = {"Pillow": buf.getvalue(), "libvips": vim.jpegsave_buffer(Q=q)}
            m = tmp / "m.jpg"
            subprocess.run(["magick", str(SRC), "-quality", str(q), str(m)], check=True)
            out["ImageMagick"] = m.read_bytes()
            out["cjpeg"] = subprocess.run(["cjpeg", "-quality", str(q), str(ppm)], check=True, capture_output=True).stdout
            out["Chrome"] = web[q]
            for tool, data in out.items():
                print(f"{tool}\t{q}\t{jpeg_sampling(data)}\t{len(data)}")


if __name__ == "__main__":
    main()
