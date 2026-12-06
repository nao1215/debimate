"""Chrome での縮小と、Canvas に書き込んだ値を取り出した時の変化を確かめる。

1. 透明な画素を黒と白にした 2 枚の PNG を、CSS で 1/8 の幅に縮めて灰色の上に表示し、
   撮った画面を比べる。乗算済みアルファで縮小していれば、2 枚の画面は同じになる。
   Canvas の drawImage で縮めて描いた場合も同じく比べる。
2. Canvas に putImageData で書き込んだ画素を getImageData で取り出し、値が変わるかを見る。

出力は output/browser.txt。Google Chrome（headless）を使う。
"""

import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from common import composite, de00, edge_mask, fill_transparent, load

CHROME = "google-chrome"
SCALE = 8
NAMES = ["bouquet", "raspberry", "sunflower"]


def chrome(args: list[str]) -> str:
    with tempfile.TemporaryDirectory() as prof:
        r = subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--allow-file-access-from-files",
                f"--user-data-dir={prof}",
                *args,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
    return r.stdout


def shot(html: Path, png: Path, w: int, h: int) -> np.ndarray:
    chrome([f"--window-size={w},{h}", f"--screenshot={png}", "--virtual-time-budget=5000", html.as_uri()])
    return np.asarray(Image.open(png).convert("RGB"))[:h, :w]


PAGE_IMG = """<!DOCTYPE html><html><body style="margin:0;background:rgb(128,128,128)">
<img src="{src}" style="display:block;width:{w}px;height:{h}px"></body></html>"""

PAGE_CANVAS = """<!DOCTYPE html><html><body style="margin:0;background:rgb(128,128,128)">
<canvas id="c" width="{w}" height="{h}" style="display:block"></canvas>
<script>
const img = new Image();
img.onload = () => {{
  const ctx = document.getElementById("c").getContext("2d");
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, 0, 0, {w}, {h});
}};
img.src = "{src}";
</script></body></html>"""

PAGE_ROUNDTRIP = """<!DOCTYPE html><html><body><pre id="out"></pre><script>
const alphas = [1, 2, 4, 8, 16, 32, 64, 128, 192, 255];
const ctx = document.createElement("canvas").getContext("2d", {{ willReadFrequently: true }});
ctx.canvas.width = 256; ctx.canvas.height = alphas.length;
const data = ctx.createImageData(256, alphas.length);
alphas.forEach((a, y) => {{
  for (let c = 0; c < 256; c++) {{
    const i = (y * 256 + c) * 4;
    data.data[i] = c; data.data[i + 1] = c; data.data[i + 2] = c; data.data[i + 3] = a;
  }}
}});
ctx.putImageData(data, 0, 0);
const back = ctx.getImageData(0, 0, 256, alphas.length).data;
const rows = alphas.map((a, y) => Array.from({{ length: 256 }}, (_, c) => back[(y * 256 + c) * 4]));
document.getElementById("out").textContent = JSON.stringify({{ alphas, rows }});
</script></body></html>"""


def scaled(work: Path) -> None:
    from PIL import Image as PImage

    print("1. CSS と Canvas の drawImage で 1/8 に縮小（透明な画素を黒にした PNG と白にした PNG の画面の ΔE00）")
    print("写真\tCSS の平均/最大\tCanvas の平均/最大\t比べた画素")
    for name in NAMES:
        src = load(name)
        h, w = src.shape[0] // SCALE, src.shape[1] // SCALE
        ref = np.asarray(PImage.fromarray(src, "RGBA").resize((w, h), PImage.LANCZOS))
        mask = edge_mask(ref)
        res = {}
        for kind, page in (("css", PAGE_IMG), ("canvas", PAGE_CANVAS)):
            got = []
            for color, tag in (((0, 0, 0), "black"), ((255, 255, 255), "white")):
                png = work / f"{name}_{tag}.png"
                PImage.fromarray(fill_transparent(src, color), "RGBA").save(png)
                html = work / f"{name}_{tag}_{kind}.html"
                html.write_text(page.format(src=png.name, w=w, h=h))
                got.append(shot(html, work / f"{name}_{tag}_{kind}_shot.png", w, h))
            d = de00(got[0][mask] / 255, got[1][mask] / 255)
            res[kind] = d
        print(
            f"{name}\t{res['css'].mean():.2f}/{res['css'].max():.1f}"
            f"\t{res['canvas'].mean():.2f}/{res['canvas'].max():.1f}\t{mask.sum()}"
        )


def roundtrip(work: Path) -> None:
    html = work / "roundtrip.html"
    html.write_text(PAGE_ROUNDTRIP.format())
    dom = chrome(["--dump-dom", "--virtual-time-budget=5000", html.as_uri()])
    data = json.loads(re.search(r'<pre id="out">(.*?)</pre>', dom, re.S).group(1))
    print()
    print("2. Canvas に putImageData で書き込んだ値を getImageData で取り出す（R に 0〜255 を書き込んだ）")
    print("α\t取り出した値の種類\t差の最大\t例（書き込んだ値→取り出した値）")
    for a, row in zip(data["alphas"], data["rows"]):
        row = np.array(row)
        diff = np.abs(row - np.arange(256))
        ex = ", ".join(f"{c}→{row[c]}" for c in (100, 150, 200))
        print(f"{a}\t{len(np.unique(row))}\t{diff.max()}\t{ex}")


def main() -> None:
    # HTML を content/ の中に置くと Hugo がページとして扱うので、作業は一時フォルダで行う
    with tempfile.TemporaryDirectory() as d:
        run(Path(d))


def run(work: Path) -> None:
    version = subprocess.run([CHROME, "--version"], capture_output=True, text=True).stdout.strip()
    print(f"{version}（headless、GPU なし）")
    scaled(work)
    roundtrip(work)


if __name__ == "__main__":
    main()
