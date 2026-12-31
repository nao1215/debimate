"""Draw the weeknote's treemaps from the per-struct counts for both revisions."""

import csv
from collections import defaultdict
from functools import cache
from itertools import accumulate
from pathlib import Path

from matplotlib.font_manager import FontProperties, findfont
from PIL import Image, ImageDraw, ImageFont


BUNDLE = Path(__file__).resolve().parents[2] / "content/weeknotes/2026/12-28"
SCALE = 2
WIDTH = 770
MARGIN = 22
INK = "#242424"
ROSIER = "#2a5caa"  # Brand Color at https://www.fuller-inc.com/


@cache
def font(size, bold=False):
    prop = FontProperties(family="Noto Sans CJK JP", weight="bold" if bold else "regular")
    return ImageFont.truetype(findfont(prop, fallback_to_default=False), size * SCALE)


def tiles(entries, x, y, width, height):
    """Split along the longest side, keeping area proportional to the count."""
    if len(entries) == 1:
        yield entries[0], (x, y, width, height)
        return
    sums = list(accumulate(value for _, value in entries))
    total = sums[-1]
    cut = min(range(1, len(entries)), key=lambda i: abs(total / 2 - sums[i - 1]))
    share = sums[cut - 1] / total
    if width >= height:
        split = width * share
        yield from tiles(entries[:cut], x, y, split, height)
        yield from tiles(entries[cut:], x + split, y, width - split, height)
    else:
        split = height * share
        yield from tiles(entries[:cut], x, y, width, split)
        yield from tiles(entries[cut:], x, y + split, width, height - split)


def label(draw, x, y, value, size, *, color=INK, bold=False, anchor="la"):
    draw.text((round(x * SCALE), round(y * SCALE)), value,
              font=font(size, bold), anchor=anchor, fill=color)


def draw_map(draw, entries, y, height):
    for (name, value), (x, top, w, h) in tiles(entries, MARGIN, y, WIDTH - 2 * MARGIN, height):
        main = name == "app::Rosier"
        fill = ROSIER if main else "#e1e4e8"
        box = tuple(round(p * SCALE) for p in (x, top, x + w, top + h))
        draw.rectangle(box, fill=fill, outline="white", width=SCALE)
        short = name.split("::")[-1]
        for size in ((22, 18, 15) if main else (17, 14)):
            if h >= size * 2.7 and font(size, True).getlength(short) <= (w - 8) * SCALE:
                color = "white" if main else INK
                label(draw, x + w / 2, top + h / 2 - size * 0.65, short, size,
                      color=color, bold=True, anchor="mm")
                label(draw, x + w / 2, top + h / 2 + size * 0.65, str(value), size,
                      color=color, anchor="mm")
                break


def main():
    versions = defaultdict(list)
    with (BUNDLE / "rosier-structs.csv").open() as source:
        for row in csv.DictReader(source):
            versions[row["revision"]].append((row["struct"], int(row["methods"])))

    # Both panels have the same width and the same area per method.
    panels = []
    area_height_per_method = 0.13
    for revision, phase in [("v0.27.0", "分割前"), ("343e4928", "分割後")]:
        structs = versions[revision]
        entries = sorted((s for s in structs if s[1]), key=lambda s: (-s[1], s[0]))
        total = sum(value for _, value in entries)
        panels.append((phase, len(structs), entries, total * area_height_per_method))

    height = round(52 + sum(58 + p[-1] for p in panels) + 22)
    image = Image.new("RGB", (WIDTH * SCALE, height * SCALE), "white")
    draw = ImageDraw.Draw(image)
    label(draw, MARGIN, 14, "構造体ごとのメソッド数", 26, bold=True)
    y = 52
    for phase, count, entries, chart_height in panels:
        label(draw, MARGIN, y + 14, phase, 18, bold=True)
        label(draw, WIDTH - MARGIN, y + 14, f"構造体 {count} 個", 18, bold=True, anchor="ra")
        y += 48
        draw_map(draw, entries, y, chart_height)
        y += chart_height + 10
    image.save(BUNDLE / "rosier-refactor.webp", lossless=True)


if __name__ == "__main__":
    main()
