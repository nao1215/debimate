"""default.mp4 のコマ 222 へ正確にシークした時、デコードしたコマごとの経過時間を記録する。

5 回測り、全体が最も短かった回を出す。出力は (デコードした順, コマの番号, 経過ミリ秒)。
"""

import time

from common import CLIPS, Seeker

TARGET = 222
sk = Seeker(CLIPS / "default.mp4")
best = None
for _ in range(5):
    target = sk.pts_of(TARGET)
    t0 = time.perf_counter()
    sk.c.seek(target, backward=True, any_frame=False, stream=sk.s)
    rows = []
    for f in sk.c.decode(sk.s):
        rows.append((len(rows) + 1, sk.n_of(f.pts), (time.perf_counter() - t0) * 1000))
        if f.pts >= target:
            break
    if best is None or rows[-1][2] < best[-1][2]:
        best = rows
key = min(sk.seek(TARGET, accurate=False) for _ in range(5))
print(f"# keyframe seek: shown={key[0]} ms={key[2] * 1000:.2f}")
print("# accurate seek trace: order frame ms")
for r in best:
    print(r[0], r[1], f"{r[2]:.2f}")
