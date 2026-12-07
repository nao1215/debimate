"""default.mp4 の 12 秒目（コマ 288）から 4 秒を切り出し、切り出した動画に入ったコマを調べる。

- copy: -ss を -i の前に置き、-c copy で再エンコードせずに切る
- reencode: 同じ位置を libx264 で再エンコードして切る

切り出した動画の各コマをデコードし、元の動画のどのコマと同じ絵かを、
左上に焼き込んだコマの番号の領域の画素で突き合わせて求める。
edit list（MP4 で再生を始める位置を指定する箱）に従った場合と、無視した場合の両方を見る。
"""

import subprocess

import av
import numpy as np

from common import CLIPS, FPS

SRC = CLIPS / "default.mp4"
START, LENGTH = 12, 4
OUT = {"copy": CLIPS / "cut_copy.mp4", "reencode": CLIPS / "cut_reencode.mp4"}


def frames(path, ignore_editlist=False):
    opts = {"ignore_editlist": "1"} if ignore_editlist else {}
    with av.open(str(path), options=opts) as c:
        s = c.streams.video[0]
        out = []
        for f in c.decode(s):
            # コマの番号を焼き込んだ左上だけを比べる（再エンコードでも番号の文字はほぼ同じ絵になる）
            out.append((float(f.pts * s.time_base), f.to_ndarray(format="gray")[16:96, 16:240].astype(np.int16)))
        return out


def main():
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(START), "-i", str(SRC), "-t", str(LENGTH),
                    "-c", "copy", str(OUT["copy"])], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(START), "-i", str(SRC), "-t", str(LENGTH),
                    "-c:v", "libx264", "-crf", "23", str(OUT["reencode"])], check=True)
    ref = [img for _, img in frames(SRC)]

    def which(img):
        return int(np.argmin([np.abs(img - r).mean() for r in ref[200:400]])) + 200

    for name, path in OUT.items():
        for ignore in (False, True):
            fs = frames(path, ignore_editlist=ignore)
            ns = [which(img) for _, img in fs]
            print(f"# {name} ignore_editlist={int(ignore)} bytes={path.stat().st_size} frames={len(fs)}")
            print("  first 5 (time_s, frame):", [(round(t, 3), n) for (t, _), n in zip(fs[:5], ns[:5])])
            print("  last:", (round(fs[-1][0], 3), ns[-1]), "start target frame:", START * FPS)


if __name__ == "__main__":
    main()
