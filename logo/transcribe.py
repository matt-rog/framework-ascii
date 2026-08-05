import json
import os

from PIL import Image, ImageStat

# one hand-labeled cell per glyph shape, X is the framework gear logo
SEEDS = {
    (31, 79): "K",
    (31, 77): "X",
    (31, 76): "@",
    (31, 78): "&",
    (36, 100): "&",
    (36, 91): "@",
    (2, 155): ".",
    (43, 106): "X",
    (36, 97): "@",
    (39, 95): "&",
    (3, 148): "+",
    (6, 37): ":",
    (5, 60): "+",
    (83, 94): "@",
    (78, 106): "s",
    (78, 102): "(",
    (78, 103): "i",
    (78, 104): "t",
    (78, 105): "'",
    (78, 108): "y",
    (78, 109): "o",
    (78, 110): "u",
    (78, 111): "r",
    (78, 113): ")",
}

# cell pitch and grid origin
PX, PY = 33.0, 33.25
PHX, PHY = 5.5, 5.5
COLS, ROWS = 175, 116

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    im = Image.open(path).convert("L")
    return im.point(lambda v: v if v > 45 else 0)


def cell(im, cx, cy):
    crop = im.crop((int(cx - 16), int(cy - 16), int(cx + 17), int(cy + 17)))
    if ImageStat.Stat(crop).sum[0] <= 600:
        return None
    return list(crop.getdata())


def fingerprint(v):
    # threshold at half peak, center on the centroid, downsample to 10x10
    mx = max(v)
    if mx < 90:
        return None
    v = [x if x >= mx * 0.5 else 0 for x in v]
    sx = sy = st = 0
    for i, val in enumerate(v):
        if val:
            sx += (i % 33) * val
            sy += (i // 33) * val
            st += val
    dx = int(round(16 - sx / st))
    dy = int(round(16 - sy / st))
    sh = [0] * (33 * 33)
    for i, val in enumerate(v):
        if val:
            x, y = i % 33 + dx, i // 33 + dy
            if 0 <= x < 33 and 0 <= y < 33:
                sh[y * 33 + x] = val
    im = Image.new("L", (33, 33))
    im.putdata(sh)
    s = list(im.resize((10, 10), Image.BOX).getdata())
    m = max(s) or 1
    return [x / m for x in s]


def dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def is_orange(rgb, cx, cy):
    crop = rgb.crop((int(cx - 16), int(cy - 16), int(cx + 17), int(cy + 17)))
    R = B = 0
    for r, g, b in crop.getdata():
        if max(r, g, b) > 90:
            R += r
            B += b
    return R > 1.5 * max(B, 1)


def main():
    png = os.path.join(HERE, "logo.png")
    im = load(png)
    rgb = Image.open(png).convert("RGB")

    templates = []
    for (k, j), ch in SEEDS.items():
        v = cell(im, PHX + j * PX, PHY + k * PY)
        templates.append((fingerprint(v), ch))

    grid, marks = {}, []
    for k in range(ROWS):
        cy = PHY + k * PY
        for j in range(COLS):
            cx = PHX + j * PX
            v = cell(im, cx, cy)
            if v is None:
                continue
            s = fingerprint(v)
            if s is None:
                continue
            dd, ch = min((dist(ts, s), c) for ts, c in templates)
            if dd < 1.0:
                grid[(k, j)] = ch
                if is_orange(rgb, cx, cy):
                    marks.append({"line": k, "col": 2 * j})

    def write(name, cells):
        lines = []
        for k in range(ROWS):
            lines.append(" ".join("".join(cells.get((k, j), " ") for j in range(COLS))).rstrip())
        open(os.path.join(HERE, name), "w").write("\n".join(lines) + "\n")

    write("logo.txt", grid)
    # background twinkles are . : + so dropping those leaves just the logo
    write("logo_nostars.txt", {c: ch for c, ch in grid.items() if ch not in ".:+"})
    with open(os.path.join(HERE, "orange.json"), "w") as f:
        json.dump(marks, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
