"""キーフレームの間隔を固定した g<N>.mp4 で、容量とシークの時間を比べる。"""

import statistics

from common import CLIPS, FPS, Seeker, probe_frames
from make_clips import GOPS

print("# gop bytes accurate_mean_ms accurate_max_ms key_mean_ms key_mean_error_s key_max_error_s")
for g in (*GOPS, "default"):
    clip = CLIPS / (f"g{g}.mp4" if g != "default" else "default.mp4")
    n_frames = len(probe_frames(clip))
    sk = Seeker(clip)
    acc, key, err = [], [], []
    for n in range(0, n_frames, 6):
        acc.append(min(sk.seek(n, accurate=True)[2] for _ in range(2)))
        rs = [sk.seek(n, accurate=False) for _ in range(2)]
        key.append(min(r[2] for r in rs))
        err.append((n - rs[0][0]) / FPS)
    print(g, clip.stat().st_size, round(statistics.mean(acc) * 1000, 1), round(max(acc) * 1000, 1),
          round(statistics.mean(key) * 1000, 1), round(statistics.mean(err), 2), round(max(err), 2))
