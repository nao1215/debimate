"""デコードする前に、ヘッダの幅と高さで画像を拒否する。

Pillow は警告を例外にして上限を下げ、libvips はヘッダを取り出した時点で画素数を比べる。
どちらも画素のデータをデコードする前に判定するので、拒否した画像のメモリはほとんど増えない。

    prlimit --as=8589934592 -- uv run python guard.py <爆弾のディレクトリ>
"""

import resource
import sys
import warnings
from pathlib import Path

import pyvips
from PIL import Image

LIMIT = 50_000_000  # 受け付ける画素数の上限。用途に合わせて決める


def pillow_thumbnail(path):
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    Image.MAX_IMAGE_PIXELS = LIMIT
    with Image.open(path) as im:  # ここでヘッダの幅と高さが上限と比べられる
        im.thumbnail((256, 256))
        return im.size


def vips_thumbnail(path):
    head = pyvips.Image.new_from_file(str(path))  # ヘッダだけを取り出す
    if head.width * head.height > LIMIT:
        raise ValueError(f"{head.width}x{head.height} exceeds {LIMIT} pixels")
    t = pyvips.Image.thumbnail(str(path), 256, fail_on="truncated")
    return t.width, t.height


def main():
    bombs = Path(sys.argv[1])
    for f in sorted(bombs.iterdir()):
        for name, fn in (("pillow", pillow_thumbnail), ("vips", vips_thumbnail)):
            if name == "pillow" and f.suffix == ".svg":
                continue
            try:
                res = f"OK {fn(f)}"
            except Exception as e:  # noqa: BLE001
                res = f"{type(e).__name__}: {str(e).strip().splitlines()[0][:90]}"
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
            print(f"{name}\t{f.name}\t{res}\tpeak so far {peak} MB", flush=True)


if __name__ == "__main__":
    main()
