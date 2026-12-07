"""default.mp4 のコマの種類と容量、シークの時間を測る。"""

import statistics

from common import CLIPS, Seeker, probe_frames, probe_packets

clip = CLIPS / "default.mp4"
frames = probe_frames(clip)
print("# frames: n type key size")
for n, t, k, size in frames:
    print(n, t, int(k), size)

print("# summary by type: type count mean_size total")
for t in "IPB":
    sizes = [s for _, tt, _, s in frames if tt == t]
    print(t, len(sizes), round(statistics.mean(sizes)), sum(sizes))
keys = [n for n, _, k, _ in frames if k]
print("# keyframes:", *keys)
print("# I but not key:", *[n for n, t, k, _ in frames if t == "I" and not k])

print("# packets in file order (first 12): pts dts key size")
for p in probe_packets(clip)[:12]:
    print(*p)

print("# seek: target accurate_shown accurate_decoded accurate_ms key_shown key_ms")
sk = Seeker(clip)
for n in range(0, len(frames), 6):
    best = None
    for _ in range(3):
        r = sk.seek(n, accurate=True)
        best = r if best is None or r[2] < best[2] else best
    kb = None
    for _ in range(3):
        r = sk.seek(n, accurate=False)
        kb = r if kb is None or r[2] < kb[2] else kb
    print(n, best[0], best[1], round(best[2] * 1000, 2), kb[0], round(kb[2] * 1000, 2))
