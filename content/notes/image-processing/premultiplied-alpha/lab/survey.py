"""透過 PNG で、α が 0 の画素にどんな RGB が入っているかを数える。

出力は output/survey.txt。
"""

import numpy as np

from common import NAMES, load


def main() -> None:
    print("写真\t透明な画素の割合\t半透明な画素の割合\t透明な画素の RGB の種類\t多い RGB（割合）")
    for name in NAMES:
        rgba = load(name)
        a = rgba[..., 3]
        clear = a == 0
        semi = (a > 0) & (a < 255)
        rgb = rgba[clear][:, :3]
        vals, cnt = np.unique(rgb, axis=0, return_counts=True)
        order = np.argsort(-cnt)[:3]
        top = ", ".join(
            f"({v[0]},{v[1]},{v[2]}) {c / len(rgb):.1%}"
            for v, c in zip(vals[order], cnt[order])
        )
        print(
            f"{name}\t{clear.mean():.1%}\t{semi.mean():.2%}\t{len(vals)}\t{top}"
        )


if __name__ == "__main__":
    main()
