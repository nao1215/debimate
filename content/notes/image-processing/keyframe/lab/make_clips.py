"""Big Buck Bunny から実験用の動画を clips/ に作る。

source/ に元の動画が無ければ Blender Foundation の配布元から取ってくる。
元の動画の 60 秒目から 60 秒を切り出し、左上にコマの番号を焼き込んで、
libx264 で次の 2 種類にエンコードする。

- clips/default.mp4: キーフレームの間隔を libx264 の既定に任せた動画
- clips/g<N>.mp4: キーフレームを N コマごとに固定した動画（シーンの切り替わりでも足さない）
"""

import subprocess
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "source" / "big_buck_bunny_720p_h264.mov"
URL = "https://download.blender.org/peach/bigbuckbunny_movies/big_buck_bunny_720p_h264.mov"
CLIPS = HERE / "clips"
START, LENGTH = 60, 60
GOPS = (1, 12, 24, 48, 120, 240, 480)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
OVERLAY = (
    f"drawtext=fontfile={FONT}:text='%{{frame_num}}':x=24:y=24:fontsize=56"
    ":fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=12"
)


def encode(out, *x264):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", str(START), "-t", str(LENGTH), "-i", str(SRC),
         "-an", "-vf", OVERLAY, "-c:v", "libx264", "-preset", "medium", "-crf", "23",
         *x264, str(out)],
        check=True,
    )


def main():
    if not SRC.exists():
        SRC.parent.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL, SRC)
    CLIPS.mkdir(exist_ok=True)
    encode(CLIPS / "default.mp4")
    for g in GOPS:
        encode(CLIPS / f"g{g}.mp4", "-g", str(g), "-keyint_min", str(g), "-sc_threshold", "0")


if __name__ == "__main__":
    main()
