"""実験の入力画像を inputs/ に PNG で作る。

写真: photos/ の JPEG を整数倍で縮小する（元の JPEG の圧縮の跡を目立たなくするため）。
UI: 赤い文字を青い背景に置いた画像（text）、Chrome で撮った管理画面風のスクリーンショット
（screenshot）、細い線のグラフ（chart）を作る。
"""

import subprocess
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from common import INPUTS, PHOTO_FILES, PHOTOS  # noqa: E402

CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

SCREEN_HTML = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><style>
body { margin: 0; font-family: "Noto Sans CJK JP", sans-serif; font-size: 14px; background: #f4f6fa; color: #222; }
header { background: #1d4ed8; color: #fff; padding: 10px 16px; font-size: 15px; }
main { display: flex; gap: 16px; padding: 16px; }
section { background: #fff; border: 1px solid #d0d7e2; border-radius: 6px; padding: 12px 14px; }
.form { width: 330px; }
label { display: block; margin-top: 8px; }
input { width: 290px; padding: 4px 6px; border: 1px solid #c33; font-size: 14px; }
.err { color: #d00000; font-size: 13px; margin-top: 3px; }
.ok { color: #0a7a2f; font-size: 13px; }
a { color: #1a56db; }
.badge { display: inline-block; padding: 1px 7px; border-radius: 9px; font-size: 12px; color: #fff; margin-right: 4px; }
pre { background: #1e1e2e; color: #cdd6f4; padding: 10px 12px; margin: 0; font: 13px/1.45 "DejaVu Sans Mono", monospace; width: 520px; }
.k { color: #cba6f7; } .s { color: #a6e3a1; } .n { color: #fab387; } .c { color: #7f849c; } .f { color: #89b4fa; } .r { color: #f38ba8; }
</style></head><body>
<header>管理画面 / ユーザー設定</header>
<main>
<section class="form">
<div><span class="badge" style="background:#d00000">エラー 2</span><span class="badge" style="background:#0a7a2f">保存済み 5</span><span class="badge" style="background:#7c3aed">下書き 1</span></div>
<label>メールアドレス</label><input value="user@example.com">
<div class="ok">確認済みのアドレスです</div>
<label>パスワード</label><input value="••••">
<div class="err">パスワードは 12 文字以上にしてください</div>
<label>表示名</label><input value="">
<div class="err">表示名を入力してください</div>
<p><a href="#">利用規約</a> と <a href="#">プライバシーポリシー</a> に同意する</p>
</section>
<section>
<pre><span class="c"># 画像を JPEG で保存する</span>
<span class="k">from</span> PIL <span class="k">import</span> Image

<span class="k">def</span> <span class="f">save_jpeg</span>(path, im, quality=<span class="n">90</span>):
    <span class="r">\"\"\"subsampling を指定して保存する。\"\"\"</span>
    im.<span class="f">save</span>(path, <span class="s">"JPEG"</span>, quality=quality,
            subsampling=<span class="n">0</span>)  <span class="c"># 4:4:4</span>

<span class="k">for</span> q <span class="k">in</span> (<span class="n">75</span>, <span class="n">90</span>, <span class="n">100</span>):
    <span class="f">save_jpeg</span>(<span class="s">f"out_{q}.jpg"</span>, im, q)
</pre>
</section>
</main>
</body></html>
"""


def photos():
    for name, (file, scale) in PHOTO_FILES.items():
        im = Image.open(PHOTOS / file).convert("RGB")
        w, h = im.size
        small = im.resize((w // scale, h // scale), Image.Resampling.LANCZOS)
        small.save(INPUTS / f"{name}.png")
        print(name, small.size)


def text():
    w, h = 720, 240
    blue, red = (20, 60, 200), (230, 30, 30)
    im = Image.new("RGB", (w, h), blue)
    d = ImageDraw.Draw(im)
    d.text((16, 14), "赤い文字を青い背景に置く 4:2:0 Chroma", font=ImageFont.truetype(CJK, 16), fill=red)
    d.text((16, 46), "赤い文字を青い背景に置く 4:2:0 Chroma", font=ImageFont.truetype(CJK, 26), fill=red)
    d.rectangle((0, 100, w, 170), fill=red)
    d.text((16, 112), "青い文字を赤い背景に置く 4:2:0 Chroma", font=ImageFont.truetype(CJK, 16), fill=blue)
    d.text((16, 136), "白い文字を赤い背景に置く 4:2:0 Chroma", font=ImageFont.truetype(CJK, 16), fill=(255, 255, 255))
    for i, c in enumerate([(230, 30, 30), (20, 160, 60), (255, 200, 0), (255, 255, 255)]):
        y = 186 + i * 12
        d.line((16, y, w - 16, y), fill=c, width=1)
    im.save(INPUTS / "text.png")
    print("text", im.size)


def screenshot():
    with tempfile.TemporaryDirectory(dir=INPUTS) as tmp:
        html = Path(tmp) / "screen.html"
        html.write_text(SCREEN_HTML, encoding="utf-8")
        png = Path(tmp) / "screen.png"
        subprocess.run(
            [
                "google-chrome",
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--window-size=920,400",
                f"--screenshot={png}",
                html.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
        Image.open(png).convert("RGB").save(INPUTS / "screenshot.png")
    print("screenshot", Image.open(INPUTS / "screenshot.png").size)


def chart():
    rng = np.random.default_rng(1)
    x = np.arange(120)
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=100)
    for c, label in [("#d62728", "エラー率"), ("#1f4fd8", "応答時間"), ("#2ca02c", "リクエスト数")]:
        ax.plot(x, np.cumsum(rng.normal(0, 1, len(x))), color=c, lw=1, label=label)
    ax.set_title("ダッシュボードのグラフ", fontsize=11, fontname="Noto Sans CJK JP")
    ax.legend(prop={"family": "Noto Sans CJK JP", "size": 9}, loc="upper left")
    ax.tick_params(labelsize=8, colors="#d62728")
    ax.grid(color="#9ab", lw=0.5)
    fig.savefig(INPUTS / "chart.png", facecolor="#ffffff")
    plt.close(fig)
    im = Image.open(INPUTS / "chart.png").convert("RGB")
    im.save(INPUTS / "chart.png")
    print("chart", im.size)


if __name__ == "__main__":
    INPUTS.mkdir(exist_ok=True)
    photos()
    text()
    screenshot()
    chart()
