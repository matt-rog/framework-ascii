import json
import math
import os

from PIL import Image, ImageStat

# frame 001 transcribed by hand, X is the framework gear logo
SEED = """





                         :% +
                     ++.+&#0$X00
                   /-:+1:%X%
                //:.$&@%&%
              /+/%X@X1%.
             -:$$&10$1.+
           ++@&&10$%@-+/
           :1&@##&#@+:-:
          -1#1$&X%00.+:
         -X@$000.%X@.:.
        :-&1@$#:-@&+./
        :&1/$@++-X$+:
       :$@//X/.-.X/:
      -.#0+:/--++--
      /-..+:.//-:.
    /.X@+:/+/++++
  ::00@#&X0/:+.
      &%#X&-&.
       0  1X$
       $%  /$1&1




"""

# glitched cells labeled by eye
OVERRIDES = {
    ("051", 13, 20): "1",
    ("083", 17, 19): "1",
    ("024", 24, 12): "@",
    ("024", 24, 13): "$",
    ("059", 24, 6): "&",
}

# cell pitch and grid origin, measured from frame 001
PX, PY = 30.1, 30.6
PHX, PHY = 11.25, 16.5

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "images")
ASCII = os.path.join(HERE, "ascii")
BORDER = "*" + "-" * 34 + "*"


def load(path):
    im = Image.open(path).convert("L")
    return im.point(lambda v: v if v > 45 else 0)


def cell(im, cx, cy):
    crop = im.crop((int(cx - 15), int(cy - 15), int(cx + 15), int(cy + 15)))
    if ImageStat.Stat(crop).sum[0] <= 800:
        return None
    return list(crop.getdata())


def fingerprint(v):
    # threshold at half peak to drop ghost echoes, center on the centroid,
    # then downsample to 10x10
    mx = max(v)
    if mx < 90:
        return None
    v = [x if x >= mx * 0.5 else 0 for x in v]
    sx = sy = st = 0
    for i, val in enumerate(v):
        if val:
            sx += (i % 30) * val
            sy += (i // 30) * val
            st += val
    dx = int(round(14.5 - sx / st))
    dy = int(round(14.5 - sy / st))
    sh = [0] * 900
    for i, val in enumerate(v):
        if val:
            x, y = i % 30 + dx, i // 30 + dy
            if 0 <= x < 30 and 0 <= y < 30:
                sh[y * 30 + x] = val
    im = Image.new("L", (30, 30))
    im.putdata(sh)
    s = list(im.resize((10, 10), Image.BOX).getdata())
    m = max(s) or 1
    return [x / m for x in s]


def dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def build_templates():
    seed = SEED.split("\n")
    im = load(os.path.join(IMAGES, "001.png"))
    templates = []
    for k in range(2, 33):
        for j in range(1, 35):
            v = cell(im, 11.2 + j * PX, 16.7 + k * PY)
            if v is None:
                continue
            s = fingerprint(v)
            row = seed[k - 2]
            ch = row[j - 1] if j - 1 < len(row) else " "
            if s and ch != " ":
                templates.append((s, ch))
    return templates


def row_shift(im, cy):
    # some frames glitch whole rows sideways by a fraction of a cell
    band = list(im.crop((45, int(cy - 15), 1035, int(cy + 15))).getdata())
    xs = [45 + (i % 990) for i, v in enumerate(band) if v > 60][::3]
    if len(xs) <= 13:
        return 0.0
    best = max(
        (sum(math.cos(2 * math.pi * (c - p / 4) / PX) for c in xs), p / 4)
        for p in range(int(PX * 4))
    )
    d = best[1] - PHX
    while d > PX / 2:
        d -= PX
    while d < -PX / 2:
        d += PX
    return d


def is_orange(rgb, cx, cy):
    # orange glyphs have R/B >= 2.3, white ones ~0.9
    crop = rgb.crop((int(cx - 15), int(cy - 15), int(cx + 15), int(cy + 15)))
    R = B = 0
    for r, g, b in crop.getdata():
        if max(r, g, b) > 90:
            R += r
            B += b
    return R > 1.5 * max(B, 1)


def drop_dust(grid):
    # stray dots the glitch leaves near the border
    near = lambda a, b: a != b and abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 3
    seen = set()
    for c in list(grid):
        if c in seen:
            continue
        stack, comp = [c], []
        seen.add(c)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for o in grid:
                if o not in seen and near(cur, o):
                    seen.add(o)
                    stack.append(o)
        chars = set(grid[x] for x in comp)
        if chars <= set(".:") or (len(comp) == 1 and chars <= set(".:-")):
            for x in comp:
                del grid[x]


def transcribe(fid, im, rgb, templates):
    grid, pos = {}, {}
    for k in range(2, 33):
        cy = PHY + k * PY
        delta = row_shift(im, cy)
        for j in range(1, 35):
            cx = PHX + delta + j * PX
            v = cell(im, cx, cy)
            if v is None:
                continue
            s = fingerprint(v)
            if s is None:
                continue
            dd, ch = min((dist(ts, s), c) for ts, c in templates)
            if dd < 1.0:
                grid[(k, j)] = ch
            elif (fid, k, j) in OVERRIDES:
                grid[(k, j)] = OVERRIDES[(fid, k, j)]
            pos[(k, j)] = (cx, cy)
    drop_dust(grid)
    if not grid:
        return None, []
    # cols descend per line so play.sh can splice color codes in place
    marks = sorted(
        ((k - 1, 2 * j) for k, j in grid if is_orange(rgb, *pos[(k, j)])),
        key=lambda m: (m[0], -m[1]),
    )
    lines = [BORDER]
    for k in range(2, 33):
        lines.append(">" + "".join(grid.get((k, j), " ") for j in range(1, 35)) + ">")
    lines.append(BORDER)
    return "\n".join(" ".join(l).rstrip() for l in lines) + "\n", marks


def main():
    templates = build_templates()
    os.makedirs(ASCII, exist_ok=True)
    orange = {}
    for name in sorted(os.listdir(IMAGES)):
        if not name.endswith(".png"):
            continue
        fid = name[:-4]
        png = os.path.join(IMAGES, name)
        text, marks = transcribe(fid, load(png), Image.open(png).convert("RGB"), templates)
        if text is None:
            continue
        open(os.path.join(ASCII, fid + ".txt"), "w").write(text)
        if marks:
            orange[fid] = [{"line": li, "col": co} for li, co in marks]
        print(fid)
    with open(os.path.join(HERE, "orange.json"), "w") as f:
        json.dump(orange, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
