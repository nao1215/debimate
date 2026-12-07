"""実験で共通に使う処理。"""

import json
import subprocess
import time
from fractions import Fraction
from pathlib import Path

import av

HERE = Path(__file__).resolve().parent
CLIPS = HERE / "clips"
FPS = 24


def probe_frames(path):
    """表示順の各コマの (番号, 種類, キーフレームか, パケットのバイト数)。"""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
         "frame=pict_type,key_frame,pkt_size", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    frames = json.loads(out)["frames"]
    return [(i, f["pict_type"], f["key_frame"] == 1, int(f["pkt_size"])) for i, f in enumerate(frames)]


def probe_packets(path):
    """ファイルに並ぶ順の各パケットの (pts, dts, キーフレームか, バイト数)。時刻はコマ単位。"""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
         "packet=pts_time,dts_time,flags,size", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    pk = json.loads(out)["packets"]
    to_n = lambda t: round(float(t) * FPS)  # noqa: E731
    return [(to_n(p["pts_time"]), to_n(p["dts_time"]), "K" in p["flags"], int(p["size"])) for p in pk]


class Seeker:
    """PyAV で動画を開き、目的のコマを表示するまでにデコードしたコマの数と時間を測る。"""

    def __init__(self, path, threads=1):
        self.c = av.open(str(path))
        self.s = self.c.streams.video[0]
        self.s.codec_context.thread_count = threads
        self.tb = self.s.time_base
        self.first = self.s.start_time or 0

    def pts_of(self, n):
        return self.first + int(Fraction(n, FPS) / self.tb)

    def n_of(self, pts):
        return round((pts - self.first) * self.tb * FPS)

    def seek(self, n, accurate=True):
        """コマ n へシークする。accurate=False ならキーフレームで止める。

        戻り値は (表示したコマの番号, デコードしたコマの数, 秒)。
        """
        target = self.pts_of(n)
        t0 = time.perf_counter()
        self.c.seek(target, backward=True, any_frame=False, stream=self.s)
        decoded = 0
        for frame in self.c.decode(self.s):
            decoded += 1
            if not accurate or frame.pts >= target:
                return self.n_of(frame.pts), decoded, time.perf_counter() - t0
        raise RuntimeError(f"frame {n} not reached")
