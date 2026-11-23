"""Track-select vignettes for Sprocket Rally: one 64x40 picture per track, in track index order.

Each picture is drawn by deliberate, deterministic code (flat rects, hard-edged polygons and
ellipses, typed pixel stamps for the small subjects) onto a grid of palette characters, the same
one-character-per-colour form tools/portraits.py uses. There is no anti-aliasing, no dithering
and no randomness: running this twice gives identical pixels.

Rules the pictures are checked against on import:
  * exactly 64 x 40, fully opaque (palette index 0 is reserved for transparent and never used);
  * at most 15 colours per picture (16 with the reserved index);
  * every channel a multiple of 8, or 255 (15-bit SNES colour).
No frame is drawn: the UI draws its own.

`indexed(i)` returns (w, h, palette, rows): palette is a list of RGBA tuples whose entry 0 is
transparent, rows is h lists of w palette indices.
Run `python3 tools/track_art.py OUTDIR` to write preview sheets (needs pillow); it writes nothing
inside the game tree.
"""
import math

W, H = 64, 40


class _Cv:
    """A 64x40 grid of palette characters with crisp drawing primitives."""

    def __init__(self, name, pal, fill):
        self.name, self.pal = name, pal
        self.g = [[fill] * W for _ in range(H)]

    def px(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.g[y][x] = c

    def get(self, x, y):
        return self.g[y][x] if 0 <= x < W and 0 <= y < H else None

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px(xx, yy, c)

    def hl(self, x0, x1, y, c):
        for x in range(x0, x1 + 1):
            self.px(x, y, c)

    def vl(self, x, y0, y1, c):
        for y in range(y0, y1 + 1):
            self.px(x, y, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        e = dx + dy
        while True:
            self.px(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * e
            if e2 >= dy:
                e += dy
                x0 += sx
            if e2 <= dx:
                e += dx
                y0 += sy

    def poly(self, pts, c):
        """Fill a polygon given in pixel-edge coordinates (pixel x covers [x, x+1))."""
        ys = [p[1] for p in pts]
        for y in range(max(0, int(math.floor(min(ys)))), min(H, int(math.ceil(max(ys))))):
            yc, xs = y + 0.5, []
            for i in range(len(pts)):
                (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % len(pts)]
                if (ya <= yc < yb) or (yb <= yc < ya):
                    xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(math.ceil(xs[k] - 0.5)), int(math.floor(xs[k + 1] - 0.5)) + 1):
                    self.px(x, y, c)

    def ell(self, cx, cy, rx, ry, c, only=None):
        """Filled ellipse, centre in pixel-edge coordinates. `only` limits it to pixels that
        currently hold one of those characters."""
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    if only is None or self.get(x, y) in only:
                        self.px(x, y, c)

    def stamp(self, x, y, rows, flip=False):
        for j, r in enumerate(rows):
            if flip:
                r = r[::-1]
            for i, ch in enumerate(r):
                if ch != ".":
                    self.px(x + i, y + j, ch)

    def swap(self, x, y, w, h, a, b):
        """Recolour a -> b inside a box (used for cast shadows and reflections)."""
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if self.get(xx, yy) == a:
                    self.px(xx, yy, b)


def _road(cv, y0, y1, cx, half, body, edge=None, edge_w=None):
    """Perspective road: for each row y0..y1, t runs 0 (far) to 1 (near); cx(t) and half(t)
    give its centre and half-width. edge(t, side) picks the kerb character."""
    for y in range(y0, y1 + 1):
        t = (y - y0) / float(y1 - y0)
        c, h = cx(t), half(t)
        xa, xb = int(round(c - h)), int(round(c + h))
        cv.hl(xa, xb, y, body(t) if callable(body) else body)
        if edge:
            ew = edge_w(t) if edge_w else 1
            for k in range(ew):
                cv.px(xa + k, y, edge(t, 0))
                cv.px(xb - k, y, edge(t, 1))


# ------------------------------------------------------------------------------------------
# 0  SPROCKET PARK: green meadow, blue lake, grey road, party blimp
def _park():
    cv = _Cv("PARK", {
        "a": (88, 160, 248),   # sky high
        "b": (152, 208, 248),  # sky low
        "w": (248, 248, 248),  # cloud, kerb, glints
        "t": (24, 104, 64),    # tree line / tree shade
        "g": (48, 144, 64),    # grass shade
        "G": (88, 184, 72),    # grass
        "l": (152, 224, 96),   # grass light
        "d": (48, 112, 216),   # lake
        "e": (112, 176, 248),  # lake light
        "r": (144, 144, 160),  # road
        "R": (104, 104, 128),  # road far / shadow
        "x": (224, 48, 48),    # blimp, kerb
        "y": (255, 216, 72),   # blimp stripe
        "k": (48, 40, 64),     # trunk, gondola
    }, "a")
    cv.rect(0, 9, W, 9, "b")
    # clouds
    cv.stamp(40, 3, ["...wwww.....", ".wwwwwwwww..", "wwwwwwwwwwww", ".bbbbbbbbbb."])
    cv.stamp(50, 10, ["..www....", "wwwwwwww."])
    cv.stamp(1, 12, [".wwww..", "wwwwwww"])
    # far tree line
    for x in range(W):
        top = 15 + (0, 1, 1, 0, -1, 0, 1, 2, 1, 0, 0, 1)[x % 12]
        cv.vl(x, top, 18, "t")
    # meadow
    cv.rect(0, 18, W, 2, "g")
    cv.rect(0, 20, W, 20, "G")
    for (x, y, n) in ((2, 21, 9), (50, 22, 10), (54, 33, 8), (0, 36, 12), (8, 38, 10), (48, 37, 5)):
        cv.hl(x, x + n, y, "l")
    for (x, y, n) in ((44, 20, 12), (56, 26, 7), (2, 34, 8), (52, 39, 11)):
        cv.hl(x, x + n, y, "g")
    # lake
    cv.ell(11, 28, 14, 5.2, "l")
    cv.ell(11, 28, 13, 4.4, "d")
    cv.hl(3, 12, 26, "e")
    cv.hl(8, 19, 28, "e")
    cv.hl(1, 6, 30, "e")
    cv.hl(14, 15, 26, "w")
    # road sweeping in from the right horizon
    cx = lambda t: 35 + 12 * (1 - t) ** 2
    hf = lambda t: 1.5 + 13.5 * t
    stripe = lambda t: int(7.0 / (t + 0.18)) % 2
    _road(cv, 18, 39, cx, hf, lambda t: "R" if t < 0.2 else "r",
          lambda t, s: "x" if stripe(t) else "w", lambda t: 1 if t < 0.45 else 2)
    for y in range(22, 40):
        t = (y - 18) / 21.0
        if int(5.0 / (t + 0.18)) % 2 == 0:
            cv.px(int(round(cx(t))), y, "w")
    # round tree with shadow
    cv.hl(53, 61, 31, "g")
    cv.rect(57, 26, 2, 5, "k")
    cv.ell(58, 22.5, 5, 5, "t")
    cv.ell(57.5, 21.5, 4, 4, "g")
    cv.ell(56.5, 20.5, 2.2, 2, "G")
    cv.px(55, 19, "l"); cv.px(56, 19, "l")
    # party blimp
    cv.ell(19, 7, 11, 4.6, "x")
    cv.hl(10, 28, 7, "y")
    cv.hl(9, 28, 6, "y")
    cv.hl(13, 22, 4, "w")
    cv.poly([(5, 3), (9, 5), (9, 10), (5, 12)], "x")
    cv.vl(5, 4, 10, "y")
    cv.rect(16, 12, 7, 2, "k")
    cv.px(17, 12, "y"); cv.px(19, 12, "y"); cv.px(21, 12, "y")
    return cv


# ------------------------------------------------------------------------------------------
# 1  COYOTE JUNCTION: sunset, red mesas, steam train, water tower, cactus
def _coyote():
    cv = _Cv("COYOTE", {
        "a": (216, 88, 72),    # sky high
        "b": (248, 144, 72),   # sky mid
        "c": (248, 192, 112),  # sky low
        "s": (255, 240, 168),  # sun
        "m": (176, 64, 48),    # mesa
        "M": (120, 40, 56),    # mesa shade
        "n": (224, 112, 56),   # mesa lit edge
        "d": (240, 192, 112),  # sand
        "D": (200, 144, 80),   # sand shade
        "k": (48, 32, 48),     # locomotive, ironwork
        "w": (248, 232, 208),  # steam
        "g": (72, 160, 72),    # cactus
        "G": (32, 96, 64),     # cactus shade
        "o": (144, 88, 48),    # wood
    }, "a")
    cv.rect(0, 6, W, 7, "b")
    cv.rect(0, 13, W, 12, "c")
    cv.hl(0, 20, 5, "b"); cv.hl(40, 63, 12, "c"); cv.hl(8, 30, 12, "c")
    cv.ell(33, 23, 7, 7, "s")
    # mesas
    cv.poly([(0, 25), (0, 12), (15, 12), (17, 15), (19, 25)], "m")
    cv.hl(0, 14, 12, "n")
    cv.poly([(13, 13), (15, 13), (17, 15), (19, 25), (15, 25)], "M")
    cv.hl(0, 12, 17, "M"); cv.hl(0, 10, 21, "M")
    cv.poly([(42, 25), (43, 14), (47, 14), (49, 25)], "m")
    cv.hl(43, 46, 14, "n"); cv.vl(47, 15, 24, "M"); cv.vl(48, 19, 24, "M")
    # desert floor
    cv.rect(0, 25, W, 15, "d")
    cv.hl(0, 63, 25, "D")
    for (x, y, n) in ((14, 35, 14), (34, 37, 20), (0, 39, 9), (44, 33, 6), (22, 38, 6)):
        cv.hl(x, x + n, y, "D")
    # track
    cv.hl(0, 63, 31, "k")
    for x in range(1, W, 4):
        cv.rect(x, 32, 2, 1, "o")
    # freight car + tender
    cv.rect(11, 24, 9, 5, "k"); cv.hl(12, 18, 23, "o")
    cv.px(20, 28, "k")
    # locomotive, heading right
    cv.rect(21, 20, 8, 9, "m")           # cab
    cv.rect(20, 19, 10, 1, "k")
    cv.rect(23, 22, 4, 3, "c")
    cv.rect(29, 23, 13, 6, "k")          # boiler
    cv.hl(29, 41, 23, "M")
    cv.vl(33, 23, 28, "n"); cv.vl(38, 23, 28, "n")
    cv.rect(35, 21, 2, 2, "k")           # dome
    cv.rect(39, 18, 2, 5, "k")           # stack
    cv.hl(38, 41, 17, "k")
    cv.px(42, 25, "s")                   # lamp
    cv.poly([(42, 27), (46, 31), (42, 31)], "k")  # cowcatcher
    for wx in (12, 17):
        cv.rect(wx, 29, 2, 2, "k")
    for wx in (23, 30, 35):
        cv.ell(wx + 1.5, 29.5, 2.1, 2.1, "k")
        cv.px(wx + 1, 29, "n")
    cv.hl(31, 36, 30, "n")
    # steam
    cv.ell(38, 12.5, 3, 2.5, "w")
    cv.ell(32, 9, 4, 3, "w")
    cv.ell(25, 6, 3, 2, "w")
    cv.rect(19, 4, 3, 1, "w")
    # water tower
    cv.line(52, 22, 50, 35, "k"); cv.line(59, 22, 61, 35, "k")
    cv.vl(55, 22, 35, "k"); cv.vl(56, 22, 35, "k")
    cv.hl(51, 60, 28, "k")
    cv.rect(50, 11, 12, 11, "o")
    cv.vl(50, 11, 21, "n"); cv.vl(51, 11, 21, "n")
    cv.vl(60, 11, 21, "M"); cv.vl(61, 11, 21, "M")
    cv.hl(50, 61, 14, "k"); cv.hl(50, 61, 19, "k")
    cv.poly([(48, 11), (56, 6), (64, 11)], "M")
    cv.hl(49, 62, 10, "k")
    cv.hl(47, 63, 35, "D")
    # saguaro
    cv.rect(8, 21, 4, 18, "g"); cv.vl(11, 22, 38, "G"); cv.hl(9, 10, 20, "g")
    cv.rect(4, 26, 2, 5, "g"); cv.rect(4, 30, 4, 2, "g"); cv.hl(6, 7, 31, "G")
    cv.rect(14, 24, 2, 6, "g"); cv.rect(12, 29, 4, 2, "g"); cv.vl(15, 24, 30, "G")
    cv.hl(5, 15, 39, "D")
    return cv


# ------------------------------------------------------------------------------------------
# 2  FROST RING: ice, snowy peaks, pines, a giant snowball on the road
def _frost():
    cv = _Cv("FROST", {
        "a": (96, 152, 232),   # sky high
        "b": (176, 216, 248),  # sky low
        "w": (248, 248, 255),  # snow
        "i": (208, 232, 248),  # snow shade 1
        "I": (160, 200, 240),  # snow shade 2
        "p": (112, 144, 216),  # peak / ball shade
        "n": (40, 72, 160),    # frozen lake
        "N": (72, 112, 200),   # lake light, kerb
        "r": (152, 168, 200),  # road
        "R": (112, 128, 176),  # road shadow
        "t": (24, 80, 72),     # pine shade
        "T": (48, 128, 96),    # pine
        "k": (40, 40, 80),     # trunks
    }, "a")
    cv.rect(0, 5, W, 11, "b")
    # peaks
    for (xl, xp, xr, yp) in ((-4, 7, 20, 4), (34, 46, 60, 2), (14, 25, 38, 6), (50, 60, 70, 7)):
        cv.poly([(xl, 16), (xp, yp), (xr, 16)], "w")
        cv.poly([(xp, yp), (xr, 16), (xp + (xr - xp) * 0.35, 16), (xp + 1, yp + 5)], "I")
        cv.poly([(xl, 16), (xl + (xp - xl) * 0.45, yp + (16 - yp) * 0.55), (xr, 16)], "p")
    cv.rect(0, 15, W, 2, "p")
    # ground: lake to the left, snow to the right
    cv.rect(0, 17, W, 23, "i")
    cv.poly([(0, 17), (26, 17), (16, 26), (4, 40), (0, 40)], "n")
    for (x, y, n) in ((2, 19, 8), (0, 23, 6), (8, 22, 5), (0, 29, 7), (1, 35, 4), (14, 18, 6)):
        cv.hl(x, x + n, y, "N")
    cv.poly([(26, 17), (29, 17), (9, 40), (4, 40), (16, 26)], "w")
    for (x, y, n) in ((48, 20, 12), (52, 27, 11), (50, 36, 13), (44, 31, 4)):
        cv.hl(x, x + n, y, "I")
    for (x, y, n) in ((46, 23, 10), (54, 33, 9)):
        cv.hl(x, x + n, y, "w")
    # road
    cx = lambda t: 34 - 4 * t
    hf = lambda t: 3 + 15 * t
    _road(cv, 17, 39, cx, hf, "r", lambda t, s: "N" if int(6.0 / (t + 0.2)) % 2 else "w",
          lambda t: 1 if t < 0.5 else 2)
    # giant snowball
    cv.ell(33, 35, 12, 2.6, "R", only=("r",))
    cv.ell(33, 22, 11.5, 11.5, "p")
    cv.ell(32.2, 21.2, 10.8, 10.8, "I")
    cv.ell(31, 20, 9.4, 9.4, "i")
    cv.ell(29.5, 18, 6.6, 6.2, "w")
    cv.hl(34, 38, 26, "I"); cv.hl(26, 29, 29, "I"); cv.hl(37, 40, 20, "I"); cv.hl(30, 33, 23, "i")
    cv.px(24, 24, "I"); cv.px(25, 25, "I"); cv.px(40, 15, "i")
    # pines
    def pine(x, y, s):
        cv.rect(x - 1, y, 2, 2, "k")
        for k in range(3):
            h = s + k * 2
            yy = y - (3 - k) * s
            cv.poly([(x, yy - 1), (x + h, yy + s + 1), (x - h, yy + s + 1)], "T")
            cv.poly([(x, yy - 1), (x + h, yy + s + 1), (x + 1, yy + s + 1)], "t")
            cv.hl(x - 1, x, yy, "w")
    pine(55, 31, 4)
    pine(47, 21, 2)
    pine(61, 24, 3)
    pine(11, 37, 3)
    cv.hl(51, 60, 33, "I")
    return cv


# ------------------------------------------------------------------------------------------
# 3  CROWN KEEP: stone castle, red banners, moat and drawbridge, dragon
def _keep():
    cv = _Cv("KEEP", {
        "a": (88, 56, 120),    # sky high
        "b": (176, 88, 128),   # sky mid
        "c": (248, 160, 120),  # sky low
        "s": (200, 200, 216),  # stone light
        "S": (144, 144, 168),  # stone
        "d": (96, 96, 128),    # stone shade
        "k": (40, 32, 56),     # gate, windows, dragon
        "r": (216, 48, 56),    # banners, roofs
        "y": (248, 208, 72),   # trim, flame
        "m": (40, 80, 160),    # moat
        "M": (96, 144, 216),   # moat light
        "g": (40, 104, 56),    # grass shade
        "G": (88, 160, 64),    # grass
        "o": (152, 96, 56),    # drawbridge
    }, "a")
    cv.rect(0, 8, W, 9, "b")
    cv.rect(0, 17, W, 12, "c")
    cv.hl(0, 14, 7, "b"); cv.hl(30, 63, 16, "c"); cv.hl(0, 9, 16, "c")
    # far hills
    cv.ell(6, 30, 14, 6, "g")
    cv.ell(20, 31, 8, 4, "g")
    # curtain wall
    cv.rect(24, 18, 38, 12, "S")
    for x in range(24, 62, 4):
        cv.rect(x, 16, 2, 2, "S")
    cv.hl(24, 61, 18, "s")
    for (x, y) in ((31, 22), (33, 26), (50, 22), (48, 26), (52, 27), (30, 28)):
        cv.hl(x, x + 2, y, "d")
    # towers
    def tower(x, top, w):
        cv.rect(x, top, w, 30 - top, "S")
        cv.rect(x, top, 2, 30 - top, "s")
        cv.rect(x + w - 2, top, 2, 30 - top, "d")
        cv.rect(x - 1, top, w + 2, 2, "s")
        cv.px(x + w, top, "d"); cv.px(x + w, top + 1, "d")
        cv.poly([(x - 1, top), (x + w / 2.0, top - 7), (x + w + 1, top)], "r")
        cv.rect(x + w // 2 - 1, top + 4, 2, 3, "k")
    tower(21, 11, 8)
    tower(55, 11, 8)
    # central keep
    cv.rect(35, 7, 14, 23, "S")
    cv.rect(35, 7, 2, 23, "s")
    cv.rect(47, 7, 2, 23, "d")
    for x in range(34, 50, 4):
        cv.rect(x, 5, 2, 2, "s")
    cv.rect(34, 7, 16, 1, "s")
    cv.px(46, 5, "d"); cv.px(47, 5, "d"); cv.px(46, 6, "d"); cv.px(47, 6, "d")
    cv.rect(38, 10, 2, 3, "k"); cv.rect(44, 10, 2, 3, "k")
    # banners
    cv.rect(40, 9, 4, 9, "r"); cv.hl(40, 43, 9, "y"); cv.px(41, 18, "r"); cv.px(42, 18, "r")
    cv.px(41, 13, "y"); cv.px(42, 13, "y")
    cv.rect(31, 19, 3, 6, "r"); cv.hl(31, 33, 19, "y")
    cv.rect(50, 19, 3, 6, "r"); cv.hl(50, 52, 19, "y")
    # pennants
    cv.vl(42, 0, 4, "k"); cv.rect(43, 0, 4, 2, "y"); cv.px(43, 2, "y")
    # gate
    cv.rect(39, 22, 6, 8, "k")
    cv.hl(40, 43, 21, "k")
    cv.vl(41, 22, 26, "d"); cv.vl(43, 22, 26, "d")
    # bank, moat, near bank
    cv.rect(0, 30, W, 1, "G")
    cv.rect(0, 31, W, 6, "m")
    for (x, y, n) in ((3, 32, 9), (20, 34, 8), (50, 33, 10), (6, 35, 5), (54, 35, 6), (24, 32, 5)):
        cv.hl(x, x + n, y, "M")
    cv.rect(0, 37, W, 3, "G")
    cv.hl(0, 63, 37, "g")
    for (x, n) in ((4, 6), (22, 5), (50, 8)):
        cv.hl(x, x + n, 39, "g")
    # drawbridge
    cv.poly([(39, 30), (45, 30), (49, 38), (35, 38)], "o")
    for y in (32, 34, 36):
        cv.hl(36, 47, y, "d")
        cv.swap(0, y, 36, 1, "d", "m"); cv.swap(48, y, 16, 1, "d", "m")
    cv.swap(0, 30, W, 9, "d", "k")
    cv.line(39, 23, 36, 37, "k"); cv.line(44, 23, 47, 37, "k")
    cv.rect(35, 38, 14, 2, "o")
    # dragon
    cv.stamp(1, 1, [
        "........k.............",
        ".......kkk............",
        "......kkkkk......kk...",
        ".....kkkkkkk....kkkk..",
        "....kkkk.kkkk...kykkk.",
        "k.......kk......kk..ry",
        "kk.....kkkkkk..kkk....",
        ".kkk.kkkkkkkkkkkk.....",
        "...kkkkkkkkkkkkk......",
        "......kk...kk.........",
    ])
    return cv


# ------------------------------------------------------------------------------------------
# 4  GULLWATER COVE: turquoise lagoon, pier, pirate ship, palm
def _cove():
    cv = _Cv("COVE", {
        "a": (80, 168, 248),   # sky high
        "b": (168, 216, 248),  # sky low
        "w": (248, 248, 248),  # cloud, foam
        "u": (24, 128, 200),   # deep water
        "t": (40, 200, 200),   # lagoon
        "T": (136, 240, 216),  # lagoon light
        "s": (248, 224, 152),  # sand
        "S": (216, 176, 112),  # sand shade
        "o": (176, 112, 56),   # wood
        "O": (112, 64, 40),    # wood shade
        "c": (248, 240, 208),  # sails
        "k": (40, 32, 48),     # rigging, flag, cannon
        "g": (64, 168, 72),    # palm
        "G": (24, 104, 64),    # palm shade
        "r": (224, 56, 56),    # stripes, pennant
    }, "a")
    cv.rect(0, 9, W, 9, "b")
    cv.stamp(2, 3, ["..wwww...", "wwwwwwwww"])
    cv.stamp(50, 12, [".www...", "wwwwwww"])
    # sea
    cv.rect(0, 18, W, 3, "u")
    cv.rect(0, 21, W, 19, "t")
    cv.hl(0, 9, 20, "t"); cv.hl(50, 63, 20, "t")
    for (x, y, n) in ((18, 23, 8), (48, 25, 12), (22, 29, 6), (2, 24, 6), (40, 37, 8), (28, 34, 5)):
        cv.hl(x, x + n, y, "T")
    # ship: hull
    cv.poly([(26, 19), (53, 19), (50, 26), (30, 26)], "O")
    cv.poly([(47, 16), (56, 16), (53, 19), (47, 19)], "O")     # stern castle
    cv.poly([(22, 17), (27, 19), (30, 19), (26, 21)], "O")     # prow
    cv.hl(27, 53, 19, "o"); cv.hl(47, 55, 16, "o")
    cv.hl(28, 51, 22, "r")
    for x in (32, 37, 42, 47):
        cv.rect(x, 23, 2, 2, "k")
    cv.px(50, 17, "s"); cv.px(52, 17, "s")
    cv.hl(27, 52, 27, "T"); cv.hl(31, 49, 26, "u")
    # masts and sails
    cv.vl(34, 3, 18, "k"); cv.vl(44, 1, 18, "k")
    cv.line(22, 17, 34, 6, "k")
    cv.poly([(29, 6), (40, 6), (41, 11), (28, 11)], "c")
    cv.poly([(28, 12), (41, 12), (42, 17), (27, 17)], "c")
    cv.poly([(40, 4), (49, 4), (50, 9), (39, 9)], "c")
    cv.poly([(39, 10), (50, 10), (51, 15), (38, 15)], "c")
    cv.hl(28, 40, 10, "S"); cv.hl(27, 41, 16, "S"); cv.hl(39, 49, 8, "S"); cv.hl(38, 50, 14, "S")
    cv.vl(34, 3, 5, "k"); cv.vl(44, 1, 3, "k")
    cv.rect(45, 0, 5, 3, "k"); cv.px(46, 1, "w"); cv.px(48, 1, "w")
    cv.rect(35, 2, 3, 2, "r")
    # beach
    cv.poly([(0, 27), (8, 28), (16, 31), (22, 35), (26, 40), (0, 40)], "s")
    cv.line(0, 26, 8, 27, "w"); cv.line(9, 28, 16, 30, "w"); cv.line(17, 31, 22, 34, "w")
    cv.line(23, 35, 26, 39, "w")
    for (x, y, n) in ((2, 33, 6), (10, 37, 8), (0, 39, 5)):
        cv.hl(x, x + n, y, "S")
    # pier
    cv.rect(32, 31, 32, 4, "o")
    cv.hl(32, 63, 31, "s")
    cv.hl(32, 63, 34, "O")
    for x in range(35, W, 5):
        cv.vl(x, 32, 33, "O")
    for x in (33, 43, 53, 62):
        cv.rect(x, 35, 2, 5, "O")
        cv.hl(x - 1, x + 2, 39, "T")
    cv.rect(32, 28, 2, 4, "O"); cv.rect(45, 28, 2, 4, "O"); cv.rect(58, 28, 2, 4, "O")
    cv.hl(34, 44, 29, "k"); cv.hl(47, 57, 29, "k")
    # palm
    for i, (x, y) in enumerate(((10, 36), (10, 33), (11, 30), (11, 27), (12, 24), (13, 21), (14, 18), (15, 16))):
        cv.rect(x, y, 2, 3, "o" if i % 2 == 0 else "O")
    cv.stamp(4, 8, [
        "......GGGG..ggg.......",
        "....gggggGGggggggg....",
        "..ggggggggGgggGGgggg..",
        ".ggGGGgggggggggGGGggg.",
        "ggG...ggGggggGg...GGgg",
        "gG...ggG.gGgg.Gg....Gg",
        "g...ggG..gG.gg.Gg....g",
        "....gG...g...gg.G.....",
        "....g....G....g.......",
    ])
    cv.px(15, 15, "O"); cv.px(16, 15, "O")
    return cv


# ------------------------------------------------------------------------------------------
# 5  FOSSIL FALLS: jungle, waterfall, long-neck dinosaur
def _fossil():
    cv = _Cv("FOSSIL", {
        "a": (216, 232, 160),  # hazy sky
        "h": (136, 184, 128),  # far haze hills
        "j": (16, 56, 48),     # jungle deep
        "J": (24, 96, 56),     # jungle
        "g": (56, 136, 64),    # leaf
        "l": (128, 200, 72),   # leaf light
        "w": (232, 248, 248),  # falls
        "c": (120, 208, 232),  # falls shade
        "p": (32, 128, 168),   # pool
        "r": (128, 96, 80),    # cliff
        "R": (80, 56, 64),     # cliff shade
        "d": (72, 168, 144),   # dinosaur
        "D": (32, 104, 104),   # dinosaur shade
        "e": (152, 216, 176),  # dinosaur light
        "o": (192, 112, 56),   # dirt road
    }, "a")
    # haze hills + volcano
    cv.poly([(26, 22), (38, 10), (41, 10), (52, 22)], "h")
    cv.ell(56, 22, 12, 6, "h")
    cv.ell(28, 23, 10, 4, "h")
    # mid jungle wall
    for x in range(W):
        top = 20 + (0, -1, -2, -2, -1, 0, 1, 0, -1, -1, 0, 1, 1, 0)[x % 14]
        cv.vl(x, top, 30, "J")
    for (x, y, n) in ((22, 21, 4), (36, 20, 5), (50, 21, 4), (58, 20, 4), (44, 23, 3)):
        cv.hl(x, x + n, y, "g")
    # cliff with the falls
    cv.poly([(0, 3), (19, 3), (21, 8), (20, 30), (0, 30)], "r")
    cv.poly([(15, 3), (19, 3), (21, 8), (20, 30), (16, 30)], "R")
    cv.hl(0, 3, 9, "R"); cv.hl(0, 2, 15, "R"); cv.hl(1, 3, 21, "R"); cv.hl(16, 19, 12, "r")
    cv.rect(5, 3, 10, 26, "w")
    cv.vl(7, 3, 28, "c"); cv.vl(10, 5, 28, "c"); cv.vl(13, 3, 28, "c"); cv.vl(5, 8, 28, "c")
    cv.vl(8, 12, 19, "c"); cv.vl(11, 20, 28, "w")
    # canopy on top of the cliff and across the top
    cv.ell(10, 1, 13, 3.4, "j")
    cv.ell(3, 3, 5, 2.4, "J"); cv.ell(17, 2.5, 5, 2.4, "J")
    cv.hl(1, 4, 2, "g"); cv.hl(15, 19, 1, "g")
    cv.ell(58, 0, 9, 4.4, "j"); cv.ell(60, 3, 5, 2.4, "J"); cv.hl(57, 61, 2, "g")
    # ground
    cv.rect(0, 30, W, 10, "J")
    cv.poly([(22, 31), (64, 30), (64, 40), (30, 40)], "o")
    cv.hl(34, 44, 36, "r"); cv.hl(48, 60, 38, "r"); cv.hl(28, 34, 33, "r")
    # pool + foam
    cv.ell(10, 32, 14, 3.6, "p")
    cv.hl(4, 16, 31, "c"); cv.hl(1, 8, 33, "c"); cv.hl(14, 20, 33, "c")
    cv.ell(10, 29.5, 6.5, 1.6, "w")
    # long-neck dinosaur
    cv.ell(45, 22, 11, 5.6, "d")                                   # body
    cv.poly([(54, 19), (63, 24), (64, 27), (60, 26), (53, 25)], "d")  # tail
    cv.poly([(35, 20), (30, 8), (33, 6), (36, 8), (41, 18), (40, 24)], "d")  # neck
    cv.ell(31, 6, 4, 2.3, "d")                                     # head
    cv.rect(27, 6, 3, 2, "d")
    cv.rect(38, 25, 4, 9, "d"); cv.rect(49, 25, 4, 9, "d")         # near legs
    cv.rect(43, 26, 3, 7, "D"); cv.rect(54, 25, 3, 7, "D")         # far legs
    cv.ell(45, 25.5, 9, 2.2, "D", only=("d",))                     # belly shade
    cv.vl(41, 28, 33, "D"); cv.vl(52, 28, 33, "D")
    cv.line(36, 10, 40, 22, "D"); cv.line(35, 10, 39, 22, "D")
    cv.hl(39, 50, 17, "e"); cv.hl(37, 52, 18, "e"); cv.line(31, 8, 35, 19, "e")
    cv.hl(29, 33, 4, "e")
    cv.px(30, 6, "j"); cv.px(27, 7, "D"); cv.px(28, 7, "D")
    cv.hl(37, 43, 34, "R"); cv.hl(48, 58, 34, "R")
    # foreground ferns
    def fern(x, y, f=False):
        cv.stamp(x, y, [
            "....l.....g...",
            "..l.lg...gg..l",
            "..lgllg.ggl.lg",
            "l.gglggggllgg.",
            "lgggllgglggg.j",
            ".ggjglgjgggjj.",
            "..jjgggjgjjj..",
        ], f)
    fern(-2, 33)
    fern(51, 34, True)
    cv.rect(0, 39, 24, 1, "j")
    return cv


# ------------------------------------------------------------------------------------------
# 6  NEON SPRAWL: night city, magenta and cyan neon, rooftop road, hover traffic
def _neon():
    cv = _Cv("NEON", {
        "n": (16, 16, 48),     # night sky
        "u": (48, 24, 88),     # sky glow
        "M": (136, 24, 120),   # horizon glow
        "m": (248, 56, 184),   # magenta neon
        "c": (40, 232, 240),   # cyan neon
        "C": (24, 120, 168),   # cyan dim
        "b": (24, 24, 64),     # building
        "B": (56, 48, 112),    # building lit side
        "r": (48, 40, 96),     # road
        "R": (88, 72, 152),    # road grid
        "y": (255, 224, 96),   # windows, headlights
        "w": (248, 248, 248),  # glints
        "k": (8, 8, 24),       # void
    }, "n")
    cv.rect(0, 8, W, 6, "u")
    cv.rect(0, 14, W, 5, "M")
    cv.hl(0, 63, 18, "m")
    for (x, y) in ((4, 2), (22, 4), (37, 1), (52, 5), (60, 2), (13, 6)):
        cv.px(x, y, "w")
    # skyline
    blds = ((0, 9, 6, "m"), (7, 13, 4, "c"), (12, 5, 7, "c"), (20, 11, 5, "m"), (26, 8, 4, "c"),
            (31, 13, 5, "m"), (37, 3, 7, "m"), (45, 10, 5, "c"), (51, 7, 6, "m"), (58, 12, 6, "c"))
    for (x, top, w, neon) in blds:
        cv.rect(x, top, w, 19 - top, "b")
        cv.vl(x + w - 1, top, 18, "B")
        cv.hl(x, x + w - 1, top, neon)
        for y in range(top + 2, 18, 3):
            cv.hl(x + 1, x + w - 3, y, neon if (y // 3 + x) % 3 == 0 else "B")
    cv.vl(15, 1, 4, "c"); cv.vl(40, 0, 2, "m")
    cv.px(3, 12, "y"); cv.px(22, 14, "y"); cv.px(53, 10, "y"); cv.px(47, 15, "y"); cv.px(14, 9, "y")
    # void below the rooftops, with far street lights
    cv.rect(0, 19, W, 21, "k")
    for (x, y, c) in ((3, 24, "y"), (9, 30, "m"), (5, 36, "y"), (58, 23, "c"), (61, 30, "y"),
                      (55, 37, "m"), (14, 22, "c"), (1, 31, "c"), (60, 35, "y"), (51, 21, "y")):
        cv.px(x, y, c)
    # rooftop road
    cx = lambda t: 33 - 2 * t
    hf = lambda t: 2.5 + 19 * t
    _road(cv, 19, 39, cx, hf, "r", lambda t, s: "c" if s == 0 else "m", lambda t: 1 if t < 0.5 else 2)
    for y in (21, 23, 26, 30, 35):
        t = (y - 19) / 20.0
        cv.hl(int(round(cx(t) - hf(t))) + 2, int(round(cx(t) + hf(t))) - 2, y, "R")
    for f in (-0.5, 0.0, 0.5):
        for y in range(19, 40):
            t = (y - 19) / 20.0
            cv.px(int(round(cx(t) + f * hf(t))), y, "R")
    # hover car on the road
    cv.stamp(24, 25, [
        "....ccccccc....",
        "...cCCCCCCCc...",
        "..mmmmmmmmmmm..",
        ".mmmmmmmmmmmmm.",
        "ymmMMMMMMMMMmmy",
        ".MMMMMMMMMMMMM.",
        "...............",
        "..ccwcccccwcc..",
        "...............",
        "....kkkkkkk....",
    ])
    # flying traffic with light trails
    cv.hl(42, 55, 6, "C"); cv.hl(48, 55, 6, "c"); cv.rect(56, 5, 4, 2, "w"); cv.px(60, 6, "y")
    cv.hl(8, 17, 11, "M"); cv.hl(4, 8, 11, "m"); cv.rect(1, 10, 3, 2, "w")
    return cv


# ------------------------------------------------------------------------------------------
# 7  BREAKFAST RUN: gingham cloth, cereal box, waffle with syrup, toaster
def _breakfast():
    cv = _Cv("BREAKFAST", {
        "W": (248, 224, 160),  # kitchen wall
        "V": (232, 192, 128),  # wall shade
        "t": (96, 184, 168),   # tile band
        "r": (224, 48, 56),    # gingham red
        "p": (248, 152, 152),  # gingham pink
        "w": (248, 240, 232),  # gingham white, plate
        "o": (248, 136, 40),   # cereal box
        "y": (255, 216, 72),   # butter, box art
        "b": (56, 112, 216),   # box band
        "f": (232, 168, 72),   # waffle, toast
        "F": (184, 112, 48),   # waffle shade
        "s": (128, 56, 32),    # syrup
        "h": (208, 216, 232),  # chrome
        "H": (136, 144, 176),  # chrome shade
        "k": (56, 48, 72),     # slots, lever
    }, "W")
    # wall with tile band
    cv.rect(0, 14, W, 7, "V")
    for x in range(0, W, 4):
        cv.rect(x, 14 + (2 if (x // 4) % 2 else 0), 4, 2, "t")
    cv.hl(0, 63, 18, "V")
    cv.hl(0, 63, 20, "F")
    # gingham
    for y in range(21, H):
        for x in range(W):
            a, b = ((x + 2) // 4) % 2, ((y - 21) // 3) % 2
            cv.px(x, y, "r" if a and b else ("w" if not a and not b else "p"))
    # cereal box
    cv.rect(3, 2, 14, 25, "o")
    cv.poly([(17, 2), (21, 4), (21, 26), (17, 27)], "F")
    cv.rect(3, 2, 14, 4, "b")
    cv.hl(5, 14, 3, "w"); cv.hl(5, 11, 4, "w")
    cv.ell(10, 13, 5, 5, "y")
    cv.ell(10, 13, 3, 3, "w")
    cv.px(9, 12, "o"); cv.px(11, 12, "o"); cv.hl(9, 11, 14, "o")
    cv.rect(5, 20, 10, 4, "w"); cv.hl(6, 13, 21, "r"); cv.hl(6, 11, 22, "b")
    cv.hl(4, 22, 27, "r"); cv.hl(8, 23, 28, "r")
    # toaster
    cv.rect(43, 13, 18, 14, "h")
    cv.rect(44, 12, 16, 1, "h")
    cv.rect(43, 22, 18, 5, "H")
    cv.vl(43, 14, 26, "w"); cv.vl(44, 13, 21, "w")
    cv.rect(46, 12, 12, 2, "k")
    cv.rect(47, 6, 4, 7, "f"); cv.rect(53, 7, 4, 6, "f")
    cv.hl(47, 50, 6, "F"); cv.vl(50, 7, 12, "F"); cv.hl(53, 56, 7, "F"); cv.vl(56, 8, 12, "F")
    cv.px(47, 6, "W"); cv.px(50, 6, "W"); cv.px(53, 7, "W"); cv.px(56, 7, "W")
    cv.rect(61, 16, 2, 2, "k"); cv.vl(61, 18, 22, "H")
    cv.rect(48, 23, 3, 2, "k"); cv.px(54, 24, "r")
    cv.rect(44, 27, 3, 1, "k"); cv.rect(57, 27, 3, 1, "k")
    cv.hl(47, 62, 28, "r")
    # plate with waffle
    cv.ell(32, 32, 12, 5.6, "H")
    cv.ell(32, 31.3, 12, 5.2, "w")
    cv.poly([(24, 27), (40, 27), (42, 34), (22, 34)], "f")
    cv.hl(22, 41, 34, "F"); cv.hl(23, 40, 35, "F")
    for y in (29, 32):
        cv.hl(23, 40, y, "F")
    for x in (27, 31, 35, 39):
        cv.vl(x, 27, 33, "F")
    cv.poly([(27, 27), (37, 27), (39, 30), (36, 31), (35, 34), (33, 30), (29, 31), (27, 33), (25, 29)], "s")
    cv.px(27, 34, "s"); cv.px(35, 35, "s"); cv.px(35, 36, "s")
    cv.rect(30, 26, 5, 3, "y"); cv.hl(30, 34, 26, "w")
    return cv


# ------------------------------------------------------------------------------------------
# 8  SEWER SURF: brick tunnel, green water with a surge wave, pipes
def _sewer():
    cv = _Cv("SEWER", {
        "k": (24, 16, 32),     # tunnel dark
        "m": (72, 32, 48),     # mortar
        "b": (128, 56, 48),    # brick
        "B": (168, 88, 64),    # brick lit
        "g": (16, 96, 64),     # water shade
        "G": (40, 160, 72),    # water
        "l": (120, 224, 88),   # water light
        "f": (216, 248, 176),  # foam
        "p": (104, 128, 144),  # pipe
        "P": (56, 72, 104),    # pipe shade
        "h": (184, 208, 208),  # pipe glint
        "y": (248, 200, 56),   # hazard lamp
    }, "m")
    # brick wall
    for y in range(0, 24):
        row = y // 3
        for x in range(W):
            if y % 3 == 2:
                continue
            xo = x + (row % 2) * 4
            if xo % 8 == 7:
                continue
            cv.px(x, y, "B" if ((xo // 8) * 5 + row * 3) % 7 == 0 else "b")
    # tunnel mouth
    cv.ell(24, 23, 19, 19, "m")
    cv.ell(24, 23, 17, 17, "B")
    cv.ell(24, 23, 15.5, 15.5, "k")
    for a in range(0, 181, 20):
        r = math.radians(a)
        cv.px(int(24 + 16.2 * math.cos(r)), int(23 - 16.2 * math.sin(r)), "m")
    # channel
    cv.rect(0, 24, W, 16, "G")
    cv.rect(0, 23, W, 1, "k")
    for (x, y, n) in ((44, 27, 10), (50, 31, 12), (2, 36, 8), (40, 36, 9), (56, 38, 6)):
        cv.hl(x, x + n, y, "g")
    for (x, y, n) in ((46, 29, 8), (54, 34, 8), (36, 38, 6), (0, 33, 5)):
        cv.hl(x, x + n, y, "l")
    # surge wave rolling out of the tunnel
    cv.poly([(2, 30), (6, 20), (12, 13), (20, 9), (28, 9), (34, 12), (37, 17), (36, 21), (33, 18),
             (28, 16), (24, 18), (23, 23), (26, 28), (34, 31), (42, 33), (30, 36), (10, 36)], "G")
    cv.poly([(6, 22), (12, 14), (20, 11), (27, 11), (20, 14), (15, 19), (12, 26), (10, 33), (5, 31)], "l")
    cv.poly([(23, 23), (24, 18), (28, 16), (33, 18), (36, 21), (34, 23), (30, 20), (27, 21), (26, 28)], "g")
    cv.poly([(12, 13), (20, 9), (28, 9), (34, 12), (37, 17), (36, 21), (34, 16), (30, 12), (24, 11), (17, 12)], "f")
    cv.px(37, 22, "f"); cv.px(35, 24, "f"); cv.px(38, 19, "f"); cv.px(10, 13, "f"); cv.px(30, 7, "f")
    cv.px(24, 6, "f"); cv.px(17, 9, "f")
    cv.hl(8, 14, 30, "G"); cv.hl(14, 20, 33, "l"); cv.hl(26, 36, 33, "g")
    cv.hl(20, 44, 36, "f"); cv.hl(4, 16, 37, "f"); cv.hl(30, 40, 37, "l")
    cv.px(46, 35, "f"); cv.px(18, 38, "f")
    # pipes: one along the ceiling, one down the right wall pouring in
    cv.rect(40, 2, 24, 5, "p")
    cv.hl(40, 63, 3, "h"); cv.hl(40, 63, 6, "P"); cv.hl(40, 63, 7, "m")
    cv.rect(44, 1, 2, 7, "P"); cv.rect(60, 1, 2, 7, "P")
    cv.rect(51, 7, 6, 12, "p")
    cv.vl(52, 7, 18, "h"); cv.vl(56, 7, 18, "P")
    cv.rect(50, 17, 8, 2, "P"); cv.hl(51, 56, 19, "k")
    cv.rect(52, 20, 4, 6, "l"); cv.vl(53, 20, 25, "f"); cv.vl(55, 20, 25, "G")
    cv.hl(50, 57, 26, "f"); cv.px(49, 25, "f"); cv.px(58, 25, "f")
    # hazard lamp
    cv.rect(60, 12, 3, 3, "y"); cv.hl(60, 62, 15, "k"); cv.px(61, 12, "f")
    return cv


# ------------------------------------------------------------------------------------------
# 9  CIRCUIT BREAKER: green board, copper traces, DIP chips, capacitors, a moth
def _circuit():
    cv = _Cv("CIRCUIT", {
        "g": (16, 112, 80),    # solder mask
        "G": (8, 72, 64),      # mask shade
        "l": (48, 160, 104),   # fine traces
        "c": (216, 144, 56),   # copper road
        "C": (255, 208, 112),  # copper light
        "d": (152, 96, 48),    # copper shade
        "k": (24, 24, 40),     # chip
        "K": (72, 72, 96),     # chip sheen
        "s": (208, 216, 232),  # pins, solder
        "S": (128, 136, 168),  # pin shade
        "b": (40, 88, 208),    # capacitor
        "B": (112, 168, 248),  # capacitor light
        "m": (240, 224, 184),  # moth wing
        "M": (184, 144, 112),  # moth wing shade
    }, "g")
    # fine traces with 45-degree jogs
    def trace(pts):
        for (p, q) in zip(pts, pts[1:]):
            cv.line(p[0], p[1], q[0], q[1], "l")
    trace([(0, 3), (20, 3), (24, 7)]); trace([(0, 22), (6, 22), (10, 26), (10, 39)])
    trace([(30, 0), (30, 4), (36, 10), (42, 10)]); trace([(63, 22), (56, 22), (52, 26)])
    trace([(0, 36), (5, 36)]); trace([(36, 0), (36, 3), (40, 7), (44, 7)])
    trace([(58, 39), (58, 34), (63, 29)]); trace([(14, 39), (14, 30), (18, 26)])
    # copper road: a wide trace with a 45-degree bend
    cv.poly([(0, 25), (22, 25), (38, 39), (20, 39), (16, 35), (0, 35)], "c")
    cv.poly([(22, 25), (40, 25), (64, 25), (64, 35), (44, 35), (48, 39), (38, 39)], "c")
    cv.poly([(22, 25), (64, 25), (64, 26), (23, 26)], "C")
    cv.hl(0, 22, 25, "C")
    cv.hl(0, 15, 34, "d"); cv.hl(45, 63, 34, "d")
    cv.line(16, 35, 19, 38, "d"); cv.line(44, 35, 47, 38, "d")
    for x in range(3, 62, 8):
        cv.hl(x, x + 3, 30, "C")
    # vias
    for (x, y) in ((24, 8), (42, 10), (52, 27), (5, 37), (44, 7), (18, 26)):
        cv.rect(x - 1, y - 1, 3, 3, "C"); cv.px(x, y, "G")
    # DIP chip
    cv.rect(4, 6, 24, 2, "G")
    for x in range(6, 27, 3):
        cv.rect(x, 5, 2, 2, "s"); cv.px(x + 1, 6, "S")
        cv.rect(x, 18, 2, 3, "s"); cv.px(x + 1, 20, "S"); cv.px(x, 20, "S")
    cv.rect(4, 7, 24, 11, "k")
    cv.rect(4, 7, 24, 2, "K")
    cv.rect(5, 18, 24, 1, "G")
    cv.ell(5, 12.5, 2, 2, "K")
    cv.hl(10, 22, 12, "S"); cv.hl(10, 18, 14, "S")
    cv.px(25, 15, "s")
    # small chip
    for y in (12, 15, 18):
        cv.hl(34, 35, y, "s"); cv.hl(43, 44, y, "s")
    cv.rect(36, 11, 7, 9, "k"); cv.rect(36, 11, 7, 1, "K"); cv.px(37, 13, "s")
    # capacitors
    def cap(x, y, h):
        cv.ell(x + 4, y + h + 0.5, 5, 2, "G")
        cv.rect(x, y, 7, h, "b")
        cv.ell(x + 3.5, y + h, 3.5, 1.6, "b")
        cv.vl(x + 1, y, y + h, "B"); cv.vl(x + 2, y, y + h, "B")
        cv.vl(x + 6, y, y + h - 1, "k")
        cv.ell(x + 3.5, y, 3.5, 1.6, "s")
        cv.hl(x + 2, x + 4, y, "S")
    cap(48, 3, 14)
    cap(56, 6, 13)
    # moth, resting on the road
    cv.stamp(25, 26, [
        "k.........k",
        ".k.......k.",
        "mmm.k.k.mmm",
        "mmmmMkMmmmm",
        "mMmmmkmmmMm",
        ".mmMmkmMmm.",
        "..MMmkmMM..",
        ".mmM.k.Mmm.",
        ".mM.....Mm.",
    ])
    cv.hl(27, 33, 35, "d")
    return cv


# ------------------------------------------------------------------------------------------
# 10  ORBIT RUN: black space, road ribbon, ringed planet, sun, comet
def _orbit():
    cv = _Cv("ORBIT", {
        "k": (8, 8, 24),       # space
        "n": (24, 24, 80),     # nebula
        "w": (248, 248, 248),  # stars, comet head
        "s": (136, 144, 208),  # dim stars
        "r": (48, 40, 152),    # road
        "R": (96, 88, 232),    # road grid
        "c": (72, 216, 248),   # road edge, comet tail
        "m": (232, 72, 200),   # road edge
        "e": (216, 80, 32),    # sun rim
        "o": (248, 152, 40),   # sun
        "y": (255, 232, 112),  # sun core
        "p": (232, 184, 112),  # planet
        "P": (176, 112, 80),   # planet shade
        "q": (248, 232, 184),  # ring
    }, "k")
    # nebula band
    cv.poly([(0, 20), (20, 14), (44, 17), (64, 12), (64, 18), (44, 23), (20, 20), (0, 26)], "n")
    for (x, y, c) in ((3, 2, "w"), (30, 3, "s"), (38, 9, "w"), (26, 12, "s"), (2, 22, "s"), (58, 24, "w"),
                      (8, 30, "s"), (3, 37, "w"), (61, 33, "s"), (54, 38, "s"), (34, 1, "s"), (12, 26, "w"),
                      (60, 29, "s"), (22, 6, "s"), (42, 3, "s"), (6, 16, "s"), (50, 21, "s")):
        cv.px(x, y, c)
    cv.hl(37, 39, 9, "s"); cv.vl(38, 8, 10, "s"); cv.px(38, 9, "w")
    # sun, half off the top-right corner
    cv.ell(60, 3, 15, 15, "e")
    cv.ell(60, 3, 13, 13, "o")
    cv.ell(61, 2, 9.5, 9.5, "y")
    cv.px(52, 9, "e"); cv.px(53, 10, "e"); cv.rect(57, 12, 2, 1, "e"); cv.px(50, 4, "e")
    cv.px(44, 3, "e"); cv.px(46, 12, "e"); cv.px(55, 19, "e")
    # ringed planet
    cv.ell(13, 9, 6.5, 6.5, "p")
    cv.ell(14.5, 10.5, 5.5, 5, "P", only=("p",))
    cv.ell(12.5, 8.5, 5.5, 5, "p", only=("P",))
    cv.hl(8, 16, 7, "q"); cv.hl(8, 18, 12, "P")
    for a in range(0, 360, 3):
        r = math.radians(a)
        x, y = 13 + 12.4 * math.cos(r), 9.5 + 3.4 * math.sin(r) - 0.22 * 12.4 * math.cos(r)
        if math.sin(r) > -0.15 or cv.get(int(x), int(y)) != "p" and cv.get(int(x), int(y)) != "P" and cv.get(int(x), int(y)) != "q":
            cv.px(int(x), int(y), "q")
    # comet
    cv.poly([(27, 19), (44, 26), (45, 28), (43, 29)], "c")
    cv.line(31, 22, 43, 28, "w")
    cv.rect(43, 27, 3, 3, "w"); cv.px(46, 28, "w"); cv.px(44, 30, "w")
    cv.px(24, 18, "c"); cv.px(21, 17, "c")
    # road ribbon
    cx = lambda t: 22 + 12 * t + 6 * (1 - t) ** 2
    hf = lambda t: 2.0 + 17 * t
    _road(cv, 27, 39, cx, hf, "r", lambda t, s: "c" if s == 0 else "m", lambda t: 1 if t < 0.5 else 2)
    for y in (28, 30, 33, 37):
        t = (y - 27) / 12.0
        cv.hl(int(round(cx(t) - hf(t))) + 2, int(round(cx(t) + hf(t))) - 2, y, "R")
    for f in (-0.45, 0.0, 0.45):
        for y in range(27, 40):
            t = (y - 27) / 12.0
            cv.px(int(round(cx(t) + f * hf(t))), y, "R")
    return cv


# ------------------------------------------------------------------------------------------
# 11  GRAVEYARD SHIFT: purple night, full moon, tombstones, bare tree, ghostly carriage
def _graveyard():
    cv = _Cv("GRAVEYARD", {
        "a": (32, 24, 80),     # sky high
        "b": (64, 48, 128),    # sky mid
        "c": (104, 80, 160),   # sky low
        "y": (248, 240, 200),  # moon
        "Y": (208, 192, 168),  # moon craters
        "g": (24, 56, 72),     # ground
        "G": (48, 96, 88),     # ground light
        "s": (144, 152, 184),  # stone
        "S": (88, 96, 144),    # stone shade
        "h": (200, 208, 224),  # stone light
        "k": (16, 16, 40),     # tree, fence
        "e": (152, 240, 216),  # ghost light
        "E": (64, 168, 168),   # ghost shade
    }, "a")
    cv.rect(0, 9, W, 9, "b")
    cv.rect(0, 18, W, 9, "c")
    cv.hl(34, 63, 8, "b"); cv.hl(0, 20, 17, "c"); cv.hl(44, 63, 17, "c")
    for (x, y) in ((40, 2), (55, 4), (61, 11), (3, 4), (47, 8), (33, 5)):
        cv.px(x, y, "c")
    # moon
    cv.ell(22, 11, 9.5, 9.5, "y")
    cv.ell(19, 8, 2, 1.6, "Y"); cv.ell(26, 13, 2.4, 2, "Y"); cv.px(20, 15, "Y"); cv.px(21, 15, "Y")
    cv.px(27, 6, "Y")
    # far hill with fence
    cv.ell(40, 30, 44, 5.5, "g")
    cv.rect(0, 28, W, 12, "g")
    for x in range(34, W, 3):
        cv.vl(x, 22, 25, "k")
    cv.hl(33, 63, 23, "k")
    # bare tree
    cv.poly([(8, 30), (10, 18), (10, 12), (13, 12), (14, 20), (16, 30)], "k")
    cv.line(11, 13, 7, 7, "k"); cv.line(12, 13, 7, 8, "k"); cv.line(7, 7, 4, 6, "k"); cv.line(7, 8, 7, 3, "k")
    cv.line(4, 6, 2, 3, "k"); cv.line(4, 7, 0, 8, "k")
    cv.line(12, 12, 15, 6, "k"); cv.line(13, 12, 16, 6, "k"); cv.line(15, 6, 14, 1, "k")
    cv.line(16, 6, 21, 3, "k"); cv.line(21, 3, 23, 0, "k"); cv.line(18, 5, 19, 1, "k")
    cv.line(13, 16, 20, 11, "k"); cv.line(13, 17, 20, 12, "k"); cv.line(20, 11, 26, 10, "k")
    cv.line(26, 10, 29, 7, "k"); cv.line(23, 11, 25, 14, "k")
    cv.line(10, 19, 5, 14, "k"); cv.line(5, 14, 1, 14, "k"); cv.line(5, 14, 4, 10, "k")
    # ghostly carriage with horse
    cv.stamp(31, 13, [
        ".......eeeeeeeee.................",
        "......eEEEEEEEEEe................",
        "......eE..EE..EEe.........ee.e...",
        "......eE..EE..EEe..e.....eeeee...",
        "......eEEEEEEEEEeeee....eeeEeee..",
        ".......eEEEEEEEe.......eeeE..ee..",
        "....e...eeeeeee...e...eeeeE......",
        "..eeeee.........eeeeeEeeeeeE.....",
        ".ee.e.ee..EEEEEee.e.ee.eeeeE.....",
        ".e.eee.e.......e.eee.e.eE.eE.....",
        ".eee.eee.......eee.eee.eE.eE.....",
        ".ee.e.ee.......ee.e.ee.eE..eE....",
        "..eeeee.........eeeee..E....E....",
    ])
    cv.px(49, 16, "y"); cv.px(49, 17, "y")
    cv.hl(32, 50, 27, "G"); cv.hl(50, 60, 26, "G")
    # ground detail
    for (x, y, n) in ((0, 31, 10), (22, 30, 8), (42, 33, 10), (10, 38, 12), (54, 37, 8), (30, 36, 6)):
        cv.hl(x, x + n, y, "G")
    # tombstones
    def stone(x, y, w, h):
        cv.rect(x, y + 2, w, h - 2, "s")
        cv.rect(x + 1, y + 1, w - 2, 1, "s"); cv.rect(x + 2, y, w - 4, 1, "s")
        cv.rect(x + w - 2, y + 2, 2, h - 2, "S"); cv.px(x + w - 2, y + 1, "S")
        cv.vl(x, y + 2, y + h - 1, "h"); cv.px(x + 1, y + 1, "h"); cv.hl(x + 2, x + w - 4, y, "h")
        cv.hl(x + 2, x + w - 4, y + 4, "S"); cv.hl(x + 2, x + w - 5, y + 6, "S")
        cv.hl(x - 1, x + w + 1, y + h, "k")
    stone(20, 27, 9, 11)
    stone(48, 30, 8, 9)
    stone(2, 32, 7, 7)
    # cross
    cv.rect(37, 28, 3, 11, "s"); cv.rect(34, 31, 9, 3, "s")
    cv.vl(39, 28, 38, "S"); cv.hl(34, 42, 33, "S"); cv.vl(37, 28, 30, "h"); cv.hl(34, 36, 31, "h")
    cv.hl(35, 41, 39, "k")
    # leaning slab
    cv.poly([(58, 39), (59, 31), (64, 30), (64, 39)], "s")
    cv.line(58, 38, 59, 31, "h"); cv.hl(59, 63, 39, "k")
    return cv


_BUILDERS = [_park, _coyote, _frost, _keep, _cove, _fossil, _neon, _breakfast, _sewer, _circuit,
             _orbit, _graveyard]


def _finish(cv):
    """Check the rules and turn the canvas into typed pixel rows."""
    pal = cv.pal
    assert len(pal) <= 15, "%s: %d colours, want <= 15" % (cv.name, len(pal))
    assert "." not in pal
    for ch, rgb in pal.items():
        assert len(ch) == 1 and len(rgb) == 3
        assert all(v == 255 or (0 <= v < 256 and v % 8 == 0) for v in rgb), \
            "%s: colour %r %r is not 15-bit" % (cv.name, ch, rgb)
    assert len(set(pal.values())) == len(pal), "%s: duplicate colour" % cv.name
    rows = ["".join(r) for r in cv.g]
    assert len(rows) == H and all(len(r) == W for r in rows)
    used = set("".join(rows))
    assert used <= set(pal), "%s: unknown colour(s) %r" % (cv.name, sorted(used - set(pal)))
    assert used == set(pal), "%s: unused colour(s) %r" % (cv.name, sorted(set(pal) - used))
    return dict(name=cv.name, pal=pal, rows=rows)


PICTURES = [_finish(b()) for b in _BUILDERS]


def indexed(i):
    """Picture i as (w, h, palette, rows): palette is a list of RGBA tuples whose entry 0 is the
    reserved transparent colour (never used here), rows is h lists of w palette indices."""
    p = PICTURES[i]
    chars = list(p["pal"])
    idx = dict((ch, n + 1) for n, ch in enumerate(chars))
    pal = [(0, 0, 0, 0)] + [tuple(p["pal"][ch]) + (255,) for ch in chars]
    return W, H, pal, [[idx[ch] for ch in r] for r in p["rows"]]


def _main(out):
    import os
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    NAVY = (24, 40, 72)
    ims = []
    for i in range(len(PICTURES)):
        w, h, pal, rows = indexed(i)
        im = Image.new("RGB", (w, h))
        im.putdata([pal[v][:3] for row in rows for v in row])
        ims.append(im)
    cols, gap = 4, 4
    nrows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (W + gap) + gap, nrows * (H + gap) + gap), NAVY)
    for i, im in enumerate(ims):
        sh.paste(im, (gap + (i % cols) * (W + gap), gap + (i // cols) * (H + gap)))
    sh.save(os.path.join(out, "tracks_1x.png"))
    sh.resize((sh.width * 4, sh.height * 4), Image.NEAREST).save(os.path.join(out, "tracks_4x.png"))
    for i, im in enumerate(ims):
        im.resize((W * 8, H * 8), Image.NEAREST).save(os.path.join(out, "track%02d_8x.png" % i))
    print("wrote track art previews -> %s" % out)
    for i, p in enumerate(PICTURES):
        print("%2d %-10s %2d colours" % (i, p["name"], len(p["pal"])))


if __name__ == "__main__":
    import sys
    _main(sys.argv[1] if len(sys.argv) > 1 else ".")
