"""Chrome がプロファイルをどう使うかを確かめる。

tools.py が書き出した 3 つのファイル（Adobe RGB のプロファイル付き、プロファイルを外したもの、
sRGB に変換したもの）を img 要素で 1 枚ずつ表示し、画面を撮る。画面は sRGB のディスプレイとして
扱わせる（--force-color-profile=srgb）。撮った画素を、次の 2 つの画素と比べる。

- プロファイルに従う: ファイルのプロファイルから sRGB に変換した画素
- 数値をそのまま出す: ファイルの画素の数値

    uv run python tools.py > output/tools.txt   # 先に実行しておく
    uv run python browser.py > output/browser.txt
"""

import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pyvips
from PIL import Image

from common import array, has_profile, profile_name

OUT = Path("output")
FILES = ["vips.jpg", "vips_keep_none.jpg", "vips_srgb.jpg"]


def shoot(path):
    tmp = Path(tempfile.mkdtemp())
    (tmp / path.name).write_bytes(path.read_bytes())
    (tmp / "page.html").write_text(
        "<!DOCTYPE html><html><body style='margin:0;background:#000'>"
        f'<img src="{path.name}" style="display:block"></body></html>')
    shot = tmp / "shot.png"
    subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--force-device-scale-factor=1",
                    "--force-color-profile=srgb", "--hide-scrollbars", "--window-size=800,600",
                    "--virtual-time-budget=3000", f"--screenshot={shot}", f"file://{tmp}/page.html"],
                   check=True, capture_output=True)
    return np.asarray(Image.open(shot).convert("RGB")).astype(float)


def main():
    version = subprocess.run(["google-chrome", "--version"], capture_output=True, text=True).stdout.strip()
    print(f"{version}（headless、GPU なし、--force-color-profile=srgb）")
    print("ファイル  プロファイル  画素の差の平均（プロファイルに従う / 数値をそのまま出す）")
    for name in FILES:
        path = OUT / name
        img = pyvips.Image.new_from_file(str(path))
        numbers = array(img)[..., :3].astype(float)
        follow = array(img.icc_transform("srgb", embedded=True, intent="relative"))[..., :3].astype(float) \
            if has_profile(img) else numbers
        page = shoot(path)[: img.height, : img.width]
        print(f"{name}  {profile_name(path)}  {np.abs(page - follow).mean():.2f} / {np.abs(page - numbers).mean():.2f}")


if __name__ == "__main__":
    main()
