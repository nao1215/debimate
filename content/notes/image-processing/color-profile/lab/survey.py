"""フォルダの中の JPEG に埋め込まれたプロファイルの種類と大きさを数える。

    uv run python survey.py <フォルダ> > output/survey.txt
"""

import collections
import io
import sys
from pathlib import Path

from PIL import Image, ImageCms

Image.MAX_IMAGE_PIXELS = None  # 大きな写真も開く（自分で用意した写真だけを数える）


def main(root):
    kinds = collections.Counter()
    sizes = []
    files = sorted(p for p in Path(root).rglob("*") if p.suffix.lower() in (".jpg", ".jpeg"))
    for path in files:
        icc = Image.open(path).info.get("icc_profile")
        if not icc:
            kinds["なし"] += 1
            continue
        desc = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc))).strip()
        kinds[desc] += 1
        sizes.append(len(icc))
    print(f"JPEG {len(files)} 枚")
    for desc, n in kinds.most_common():
        print(f"{desc}  {n}")
    print(f"プロファイルの大きさ  最小 {min(sizes)} バイト  最大 {max(sizes)} バイト")


if __name__ == "__main__":
    main(sys.argv[1])
