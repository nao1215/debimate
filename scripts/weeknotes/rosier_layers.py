"""Draw selected component relationships at v0.27.0 and after the split."""

from PIL import Image, ImageDraw

from rosier_refactor import BUNDLE, INK, ROSIER, SCALE, WIDTH, label


def main():
    image = Image.new("RGB", (WIDTH * SCALE, 712 * SCALE), "white")
    draw = ImageDraw.Draw(image)

    def points(coords):
        return [(x * SCALE, y * SCALE) for x, y in coords]

    def rect(x, y, w, h, fill, border):
        draw.rectangle(points([(x, y), (x + w, y + h)]), fill, border, width=SCALE)

    def line(*coords, color=INK):
        draw.line(points(coords), fill=color, width=1 * SCALE)

    def node(x, y, name, w, focus=False):
        rect(x - w / 2, y - 15, w, 30, ROSIER if focus else "white", ROSIER if focus else "#8f99a1")
        label(draw, x, y - 1, name, 15, anchor="mm", bold=True, color="white" if focus else INK)

    def call(x1, y1, x2, y2, name):
        # All calls in this figure run down or to the right.
        dx, dy = int(x2 != x1), int(y2 != y1)
        distance = (x2 - x1) + (y2 - y1)
        for i in range(0, distance - 5, 7):
            j = min(i + 4, distance - 5)
            line((x1 + i * dx, y1 + i * dy), (x1 + j * dx, y1 + j * dy), color=ROSIER)
        draw.polygon(points([(x2, y2), (x2 - 6 * dx - 4 * dy, y2 - 6 * dy + 4 * dx),
                             (x2 - 6 * dx + 4 * dy, y2 - 6 * dy - 4 * dx)]), fill=ROSIER)
        if dy:
            label(draw, x1 + 9, (y1 + y2) / 2 - 1, name, 13, anchor="lm", color=ROSIER)
        else:
            label(draw, (x1 + x2) / 2, y1 - 4, name, 13, anchor="mb", color=ROSIER)

    def branches(root_x, root_bottom, junction, targets):
        line((root_x, root_bottom), (root_x, junction))
        line((targets[0][0], junction), (targets[-1][0], junction))
        for x, top in targets:
            line((x, junction), (x, top))

    for before, y in [(True, 8), (False, 322)]:
        label(draw, 16, y, "分割前" if before else "分割後", 22, bold=True)
        label(draw, 754, y + 4, "rosier クレート", 16, anchor="ra")
        parts_y = y + (212 if before else 246)
        bottom = parts_y + 62
        rect(16, y + 36, 738, bottom - y - 36, "#f5f6f7", "#b6bdc3")
        for name, top in [("Entry", y + 36), ("Screen", y + 94), ("Parts", parts_y)]:
            if name != "Entry":
                line((17, top), (753, top), color="#d8dde1")
            label(draw, 28, top + 9, name, 15, bold=True)

        root_x = 427
        node(root_x, y + 57, "main", 87)
        call(root_x, y + 72, root_x, y + 106, "new()")
        node(root_x, y + 121, "Rosier", 112, focus=True)
        library_x, pane_x = 167, 691
        library_y = parts_y + 36

        if before:
            branches(root_x, y + 136, y + 150,
                     [(library_x, library_y - 15), (root_x, y + 166), (pane_x, y + 166)])
            node(root_x, y + 181, "Boards", 100)
            node(pane_x, y + 181, "Vec<Pane>", 102)
        else:
            owners = [(library_x, "Base"), (293, "Boards"), (419, "Browser"),
                      (545, "Shell"), (pane_x, "Viewer")]
            branches(root_x, y + 136, y + 151, [(x, y + 166) for x, _ in owners])
            for x, name in owners:
                node(x, y + 181, name, 100)
            line((library_x, y + 196), (library_x, library_y - 15))
            line((pane_x, y + 196), (pane_x, y + 205))
            node(pane_x, y + 220, "Panes", 100)
            line((pane_x - 50, y + 220), (pane_x - 98, y + 220))
            label(draw, pane_x - 74, y + 217, "list", 12, anchor="mb")
            node(pane_x - 150, y + 220, "Vec<Pane>", 104)

        node(library_x, library_y, "Library", 100)
        if before:
            call(library_x + 50, library_y, 541, library_y, "from_bits()")
            node(610, library_y, "book::Layout", 138)
        else:
            media_y = bottom + 34
            rect(16, media_y, 738, 44, "white", ROSIER)
            label(draw, 28, media_y + 7, "rosier-media クレート", 17, bold=True, color=ROSIER)
            # The crossing between crate boundaries belongs to the same call.
            for x in range(library_x + 50, 610, 7):
                line((x, library_y), (min(x + 4, 610), library_y), color=ROSIER)
            call(610, library_y, 610, media_y + 7, "from_bits()")
            node(610, media_y + 22, "book::Layout", 138)

    image.save(BUNDLE / "rosier-layers.webp", lossless=True)


if __name__ == "__main__":
    main()
