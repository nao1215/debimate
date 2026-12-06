"""画像を 1 つずつ別のプロセスでデコードし、メモリの使用量（RSS）のピークを測る。

子プロセスには prlimit でアドレス空間の上限（RLIMIT_AS）を必ず付ける。
上限を超える確保は子プロセスの中で失敗するので、PC 全体のメモリもカーネルの OOM killer も巻き込まない。

    uv run python measure.py <爆弾のディレクトリ> <ケースの組> [上限]

ケースの組は pillow・vips・magick・series・extra のどれか。
出力はタブ区切りで、ケース名・ファイル・ファイルの大きさ・RSS のピーク（MB）・経過秒・終了状態・最後のメッセージ。
series は RSS を 10 ms ごとに取り、output/series_*.tsv に書く。
"""

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
WORK = HERE / "work"  # 一時ファイルと子プロセスのログの置き場所（/tmp が RAM の環境を避ける）

PILLOW_OPEN = """
import sys
from PIL import Image
im = Image.open(sys.argv[1])
print(im.format, im.mode, im.size)
"""

PILLOW_LOAD = """
import sys, warnings
from PIL import Image
{setup}
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    im = Image.open(sys.argv[1])
    {before_load}
    im.load()
    print(im.format, im.mode, im.size, [x.category.__name__ for x in w])
"""

VIPS_HEADER = """
import sys, pyvips
im = pyvips.Image.new_from_file(sys.argv[1])
print(im.width, im.height, im.bands, im.format)
"""

VIPS_THUMB = """
import sys, pyvips
{setup}
t = pyvips.Image.thumbnail(sys.argv[1], 256)
t.write_to_memory()
print(t.width, t.height)
"""

VIPS_FULL = """
import sys, pyvips
{setup}
im = pyvips.Image.new_from_file(sys.argv[1], access="{access}")
print(im.width, im.height, im.avg())
"""

NOOP = """
import sys
{imports}
print("import only")
"""


def run(code, args, limit, env=None, sample=None):
    """code を上限 limit の cgroup で動かし、RSS のピーク（MB）・経過秒・終了状態・最後の行を返す。

    prlimit はアドレス空間の上限（RLIMIT_AS）を付けてコマンドを exec するので、待つ pid がデコードするプロセスになる。
    上限を超える確保は失敗し、MemoryError や各ライブラリのエラーとしてプロセスの中で止まる（カーネルの OOM killer は動かない）。
    ピークは wait4 が返す ru_maxrss。
    """
    cmd = ["prlimit", f"--as={to_bytes(limit)}", "--"]
    cmd += [PY, "-c", code, *args] if code is not None else list(args)
    tmp = WORK / "tmp"  # /tmp は RAM なので、libvips と ImageMagick の一時ファイルはディスクへ
    tmp.mkdir(parents=True, exist_ok=True)
    e = dict(os.environ, TMPDIR=str(tmp), MAGICK_TMPDIR=str(tmp), **(env or {}))
    log = WORK / "child.log"
    t0 = time.monotonic()
    with log.open("w") as fout:
        p = subprocess.Popen(cmd, stdout=fout, stderr=subprocess.STDOUT, env=e)
        series = []
        while True:
            pid, sts, ru = os.wait4(p.pid, os.WNOHANG)
            if pid == p.pid:
                break
            if sample is not None:
                series.append((time.monotonic() - t0, rss(p.pid)))
            time.sleep(0.01)
    elapsed = time.monotonic() - t0
    status = os.waitstatus_to_exitcode(sts)
    if sample is not None:
        series.append((elapsed, 0.0))
        with sample.open("w") as f:
            for t, r in series:
                f.write(f"{t:.3f}\t{r:.1f}\n")
    lines = [x for x in log.read_text(errors="replace").strip().splitlines() if x.strip()]
    return ru.ru_maxrss / 1024, elapsed, status, (lines[-1] if lines else "")


def to_bytes(limit):
    """"3G" のような上限をバイト数にする。"""
    units = {"K": 1 << 10, "M": 1 << 20, "G": 1 << 30}
    return int(float(limit[:-1]) * units[limit[-1]]) if limit[-1] in units else int(limit)


def rss(pid):
    """pid の VmRSS（MB）。"""
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except (FileNotFoundError, ProcessLookupError):
        pass
    return 0.0


def size(path):
    return path.stat().st_size


def line(name, path, res):
    peak, elapsed, status, last = res
    last = last.replace(str(path.parent) + "/", "").replace(str(WORK) + "/", "")  # 自分の PC のパスを出さない
    state = "OK" if status == 0 else ("KILLED" if status == -9 else f"EXIT {status}")
    print(f"{name}\t{path.name}\t{size(path)}\t{peak:.0f}\t{elapsed:.2f}\t{state}\t{last[:160]}", flush=True)


def pillow(bombs, limit):
    files = sorted(p for p in bombs.iterdir() if p.suffix != ".svg")
    line("pillow_import", files[0], run(NOOP.format(imports="from PIL import Image"), [], limit))
    for f in files:
        line("pillow_open", f, run(PILLOW_OPEN, [str(f)], limit))
    for f in files:
        line("pillow_load_default", f, run(PILLOW_LOAD.format(setup="", before_load=""), [str(f)], limit))
    for f in files:
        code = PILLOW_LOAD.format(setup="Image.MAX_IMAGE_PIXELS = None", before_load="")
        line("pillow_load_unlimited", f, run(code, [str(f)], limit))
    for f in files:
        code = PILLOW_LOAD.format(
            setup="Image.MAX_IMAGE_PIXELS = None",
            before_load="im.draft(im.mode, (256, 256))",
        )
        if f.suffix == ".jpg":
            line("pillow_load_draft", f, run(code, [str(f)], limit))
    for f in files:
        code = """
import sys
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
im = Image.open(sys.argv[1])
im.thumbnail((256, 256))
print(im.size)
"""
        if f.name.startswith(("png_rgba8_20000", "jpeg", "webp")):
            line("pillow_thumbnail_unlimited", f, run(code, [str(f)], limit))


def vips(bombs, limit):
    files = sorted(bombs.iterdir())
    line("vips_import", files[0], run(NOOP.format(imports="import pyvips"), [], limit))
    for f in files:
        line("vips_header", f, run(VIPS_HEADER, [str(f)], limit))
    for f in files:
        line("vips_thumbnail", f, run(VIPS_THUMB.format(setup=""), [str(f)], limit))
    for f in files:
        line("vips_full_sequential", f, run(VIPS_FULL.format(setup="", access="sequential"), [str(f)], limit))
    # access="random" では、libvips が大きな画像をディスクの一時ファイル（TMPDIR）へ展開する。
    # png_header_100000.png では数十 GB を書き出してから失敗するので、空きの少ないディスクでは外す
    for f in files:
        line("vips_full_random", f, run(VIPS_FULL.format(setup="", access="random"), [str(f)], limit))
    svg = bombs / "svg_100000.svg"
    env = {"VIPS_BLOCK_UNTRUSTED": "1"}
    line("vips_thumbnail_block_untrusted", svg, run(VIPS_THUMB.format(setup=""), [str(svg)], limit, env=env))
    png = bombs / "png_rgba8_20000.png"
    line("vips_thumbnail_block_untrusted", png, run(VIPS_THUMB.format(setup=""), [str(png)], limit, env=env))


def magick(bombs, limit):
    tmp = WORK / "tmp"
    env = {}
    out = WORK / "magick-out.png"
    files = sorted(p for p in bombs.iterdir() if not p.name.startswith("png_rgba8_1") and "9000" not in p.name)
    for f in files:
        line("magick_identify", f, run(None, ["magick", "identify", str(f)], limit, env=env))
    for f in files:
        line("magick_resize", f, run(None, ["magick", str(f), "-resize", "256x256", str(out)], limit, env=env))
        leftover = sum(x.stat().st_size for x in tmp.iterdir())
        if leftover:
            print(f"# leftover in tmp: {leftover}")
            for x in tmp.iterdir():
                x.unlink()
    out.unlink(missing_ok=True)


def series(bombs, limit):
    f = bombs / "png_rgba8_20000.png"
    OUT = HERE / "output"
    code = PILLOW_LOAD.format(setup="Image.MAX_IMAGE_PIXELS = None", before_load="")
    line("series_pillow_load", f, run(code, [str(f)], limit, sample=OUT / "series_pillow.tsv"))
    line("series_vips_thumbnail", f, run(VIPS_THUMB.format(setup=""), [str(f)], limit, sample=OUT / "series_vips.tsv"))
    line("series_pillow_load_as1g", f, run(code, [str(f)], "1G", sample=OUT / "series_pillow_as1g.tsv"))


def extra(bombs, limit):
    """上限 3G で止められた WebP の本当のピークと、libvips の fail_on の違い。"""
    code = PILLOW_LOAD.format(setup="Image.MAX_IMAGE_PIXELS = None", before_load="")
    for name in ("webp_16383.webp", "gif_screen_65535.gif"):
        line("pillow_load_unlimited_8g", bombs / name, run(code, [str(bombs / name)], "8G"))
    f = bombs / "png_header_100000.png"
    for fail_on in ("none", "truncated"):
        code = VIPS_THUMB.format(setup="").replace("256)", f'256, fail_on="{fail_on}")')
        line(f"vips_thumbnail_fail_on_{fail_on}", f, run(code, [str(f)], limit))


def main():
    bombs = Path(sys.argv[1])
    group = sys.argv[2]
    limit = sys.argv[3] if len(sys.argv) > 3 else "3G"
    {"pillow": pillow, "vips": vips, "magick": magick, "series": series, "extra": extra}[group](bombs, limit)


if __name__ == "__main__":
    main()
