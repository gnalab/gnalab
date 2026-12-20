"""Year world: the tile kit. Pieces are drawn in the fixed camera (elevation 28°, turned 14°).
Coordinates are in tiles, x in absolute weeks (R.off is the first column), T is px per tile."""
import math

C14, S14 = math.cos(math.radians(14)), math.sin(math.radians(14))
S28, C28 = math.sin(math.radians(28)), math.cos(math.radians(28))
ACCENT = "#E8B36A"

PAL = {
  "day": dict(
    bg="#F1EEE8", text="#1C1C22", muted="#77756E", rule="#DAD5CB",
    grass=["#C4CCA0", "#BBC596", "#C9D0A8", "#B5C090"],
    wet=["#B3C4A6", "#A8BB9C"], heath=["#CFC29F", "#C5B794"],
    floor="#AEBB8C", garden="#C3CF9B", park="#B7C78F",
    water=["#A7BECA", "#A3BBC8"], shimmer="#C9D7DE", bank="#B9C6A4", quay="#CEC6B8",
    wheat=("#E0C98E", "#D8C085"), greens=("#B1C485", "#A7BC7B"), plowed=("#C2A588", "#B89C7F"),
    broadleaf=["#8FA571", "#7F9864", "#9AAE78"], pine=["#6F8C68", "#628160"],
    trunk="#7A6650", orchard="#A2B47C",
    wall=["#EEE9E0", "#E4DED3", "#D9D2C6"], glass="#98A1AB", flat="#D3CCC0",
    roof={"terracotta": "#B9735A", "slate": "#7E818B", "ochre": "#BB9D6E"},
    asphalt="#A7A39C", mark="#ECE7DD", avenue="#9D9992", dirt="#CDB690",
    bridge="#BDB4A6", rail="#8E877C", pavement="#D8D1C5", plaza="#E2DBCE",
    stone="#C9C2B5", scaffold="#9A9184", crane="#7D776E", lamp="#8E8A84",
    car=["#8F949C", "#C8C2B8", "#6E737C"], shadow="#1C1C22",
  ),
  "night": dict(
    bg="#16171C", text="#F1EEE8", muted="#8C8B93", rule="#2A2B33",
    grass=["#2B3326", "#2E3728", "#283023", "#323A2B"],
    wet=["#223027", "#1E2A22"], heath=["#302D26", "#2B2822"],
    floor="#20291F", garden="#29331F", park="#283520",
    water=["#1B2433", "#1C2636"], shimmer="#2E3C52", bank="#243024", quay="#34353D",
    wheat=("#403A29", "#453E2D"), greens=("#2D3623", "#313B26"), plowed=("#362C22", "#3B3026"),
    broadleaf=["#3B4E33", "#33462E", "#425438"], pine=["#2F4434", "#283B2D"],
    trunk="#2A241D", orchard="#36452D",
    wall=["#3D3E48", "#373842", "#31323B"], glass="#2B2C34", flat="#34353E",
    roof={"terracotta": "#55352C", "slate": "#2C2E38", "ochre": "#4A3D2C"},
    asphalt="#25262D", mark="#3D3E47", avenue="#2B2C34", dirt="#352F26",
    bridge="#3C3C45", rail="#55555E", pavement="#2C2D35", plaza="#33343C",
    stone="#4A4A52", scaffold="#55524C", crane="#6A665E", lamp="#4A4A52",
    car=["#3A3D45", "#4A4B52", "#30333A"], shadow="#000000",
  ),
}
FACE = (1.0, 0.8, 0.62)  # top, front (+y), side (+x)


def shade(hexc, k):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(c * k))) for c in (r, g, b))


def h32(*a):
    """Deterministic hash -> [0,1)."""
    x = 2166136261
    for v in a:
        for ch in str(v):
            x = ((x ^ ord(ch)) * 16777619) & 0xFFFFFFFF
        x = ((x ^ 0x9E) * 16777619) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 0x5BD1E995) & 0xFFFFFFFF
    x ^= x >> 15
    return x / 4294967296.0


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def clip_rect(poly, X0, Y0, X1, Y1):
    def clip(pts, inside, inter):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(inter(prev, cur))
        return out
    def ix(k):
        return lambda a, b: (k, a[1] + (b[1] - a[1]) * (k - a[0]) / (b[0] - a[0]))
    def iy(k):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (k - a[1]) / (b[1] - a[1]), k)
    pts = list(poly)
    for inside, inter in ((lambda p: p[0] >= X0, ix(X0)), (lambda p: p[0] <= X1, ix(X1)),
                          (lambda p: p[1] >= Y0, iy(Y0)), (lambda p: p[1] <= Y1, iy(Y1))):
        if not pts:
            break
        pts = clip(pts, inside, inter)
    return pts


class R:
    """Collects SVG shapes. Each layer is a list; pieces push into 'obj'."""

    def __init__(self, theme, T=43.0, ox=0.0, oy=0.0, off=0):
        self.th, self.p, self.T, self.ox, self.oy, self.off = theme, PAL[theme], T, ox, oy, off
        self.layers = {"ground": [], "net": [], "shadow": [], "obj": [], "glow": []}
        self.tiles = {}       # (x, y) -> ground colour, merged into runs on output
        self.strokes = {}     # (colour, width, dash, offset, class) -> segments of the current face
        self.defs = {}
        self.layers["glow"] = self.layers["obj"]
        self.winbuf = None    # while a building is drawn: its windows, written once it's done
        self.wet = set()      # water tiles, for the slab's edge
        self.pts = []
        self.cur = "obj"
        self.count = 0

    # projection
    def P(self, x, y, z=0.0):
        T = self.T
        x -= self.off
        sx = self.ox + (x * C14 - y * S14) * T
        sy = self.oy + (x * S14 + y * C14) * S28 * T - z * C28 * T
        self.pts.append((sx, sy))
        return sx, sy

    def _f(self, v):
        s = ("%.1f" % v)
        s = s[:-2] if s.endswith(".0") else s
        return "0" if s == "-0" else s.replace("0.", ".", 1) if s.startswith(("0.", "-0.")) else s

    def poly(self, pts3, fill, extra="", layer=None):
        # whole pixels: at the size GitHub shows it the difference is invisible, the file a fifth smaller
        pts = [(round(a), round(b)) for a, b in (self.P(*p) for p in pts3)]
        d = "M%s %s" % (self._f(pts[0][0]), self._f(pts[0][1]))
        for (a, b), (c, e) in zip(pts, pts[1:]):
            d += "l%s %s" % (self._f(c - a), self._f(e - b))
        paint = ' fill="%s"' % fill if fill else ' class="sh"'
        self.layers[layer or self.cur].append('<path d="%sz"%s%s/>' % (d.replace(" -", "-"), paint, extra))
        self.count += 1

    def symbol(self, key, draw):
        """A shape drawn once in <defs> around its base point and placed with <use>."""
        if key not in self.defs:
            self.defs[key] = '<g id="%s">%s</g>' % (key, draw())

    def line(self, a, b, stroke, w, extra="", layer=None):
        (x1, y1), (x2, y2) = self.P(*a), self.P(*b)
        self.layers[layer or self.cur].append(
            '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>'
            % (self._f(x1), self._f(y1), self._f(x2), self._f(y2), stroke, self._f(w), extra))
        self.count += 1

    def ell(self, c, rx, ry, fill, extra="", layer=None):
        cx, cy = self.P(*c)
        T = self.T
        self.pts += [(cx - rx * T, cy - ry * T), (cx + rx * T, cy + ry * T)]
        if self._f(rx * T) == self._f(ry * T):
            el = '<circle cx="%s" cy="%s" r="%s" fill="%s"%s/>' % (self._f(cx), self._f(cy), self._f(rx * T), fill, extra)
        else:
            el = '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s"%s/>' % (
                self._f(cx), self._f(cy), self._f(rx * T), self._f(ry * T), fill, extra)
        self.layers[layer or self.cur].append(el)
        self.count += 1

    # primitives
    def rect(self, x0, y0, x1, y1, z, fill, layer=None, extra=""):
        self.poly([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], fill, extra, layer)

    def box(self, x0, y0, x1, y1, z0, z1, col, top=True):
        self.poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], shade(col, FACE[1]))
        self.poly([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], shade(col, FACE[2]))
        if top:
            self.rect(x0, y0, x1, y1, z1, col)

    def shadow(self, x0, y0, x1, y1, h):
        if self.th != "day" or h <= 0:
            return
        L = min(h, 2.4) * 0.5
        a, b = 0.95 * L, 0.55 * L
        base = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        pts = base + [(x + a, y + b) for x, y in base]
        hp = hull(pts)
        if getattr(self, "bounds", None):
            hp = clip_rect(hp, self.off, 0, self.off + self.bounds[0], self.bounds[1])
            if len(hp) < 3:
                return
        self.poly([(x, y, 0) for x, y in hp], "", layer="shadow")

    def gable(self, x0, y0, x1, y1, zw, zr, col, ridge="x"):
        """Gable roof; ridge along x (parallel to the road) or y."""
        if ridge == "x":
            ym = (y0 + y1) / 2
            self.poly([(x0, y0, zw), (x1, y0, zw), (x1, ym, zr), (x0, ym, zr)], shade(col, 0.72))
            self.poly([(x0, ym, zr), (x1, ym, zr), (x1, y1, zw), (x0, y1, zw)], col)
            self.poly([(x1, y0, zw), (x1, ym, zr), (x1, y1, zw)], shade(col, FACE[2]))
        else:
            xm = (x0 + x1) / 2
            self.poly([(x0, y0, zw), (xm, y0, zr), (xm, y1, zr), (x0, y1, zw)], col)
            self.poly([(xm, y0, zr), (x1, y0, zw), (x1, y1, zw), (xm, y1, zr)], shade(col, FACE[2]))
            self.poly([(x0, y1, zw), (xm, y1, zr), (x1, y1, zw)], shade(col, FACE[1]))

    def windows(self, x0, x1, y, z0, z1, lit_rate, seed, floor=0.3, front=True):
        """One dashed line per floor = a row of windows."""
        n = int((z1 - z0 - 0.12) / floor)
        # class -> floor lines; stroke, dash and offset come from the frame's CSS (w, o0-o2, lit)
        rows = self.winbuf if self.winbuf is not None else {}
        for i in range(n):
            z = z0 + floor * (i + 0.62)
            if self.th == "night" and h32(seed, i) > lit_rate:
                continue
            cls = "w o%d" % int(h32(seed, i, "o") * 3)
            if self.th == "night" and h32(seed, i, "f") < 0.08:
                cls += " lit"
            rows.setdefault(cls, []).append((x0, x1, y, z))
        if self.winbuf is None:
            self.flush(rows)

    def flush(self, rows):
        """Window lines as one path per class."""
        f = self._f
        for cls, lines in rows.items():
            d, last = "", None
            for x0, x1, y, z in lines:
                (ax, ay), (bx, by) = self.P(x0 + 0.06, y, z), self.P(x1 - 0.04, y, z)
                ax, ay, bx, by = (round(v, 1) for v in (ax, ay, bx, by))
                d += ("M%s %s" % (f(ax), f(ay)) if last is None else "m%s %s" % (f(ax - last[0]), f(ay - last[1])))
                d += "l%s %s" % (f(bx - ax), f(by - ay))
                last = (bx, by)
            self.layers[self.cur].append('<path d="%s" class="%s"/>' % (d.replace(" -", "-"), cls))
            self.count += 1

    def slab(self, depth=1.0, turf=0.14):
        """The map's front and right edge as a row of cube blocks: a strip of the surface, earth below."""
        W, H = self.bounds
        x0, x1 = self.off, self.off + W
        p, out = self.p, []
        earth = p["dirt"] if self.th == "day" else shade(p["dirt"], 1.15)
        for face, k, cells in (("front", 1, [((x, H - 1), (x, H, x + 1, H)) for x in range(x0, x1)]),
                               ("side", 2, [((x1 - 1, y), (x1, y, x1, y + 1)) for y in range(H)])):
            for t, (ax, ay, bx, by) in cells:
                wet = t in self.wet
                top = p["water"][0] if wet else self.tiles.get(t, p["grass"][0])
                bands = [(0, -depth, top)] if wet else [(0, -turf, top), (-turf, -depth, earth)]
                for z0, z1, col in bands:
                    pts = [self.P(ax, ay, z0), self.P(bx, by, z0), self.P(bx, by, z1), self.P(ax, ay, z1)]
                    c = shade(col, FACE[k])
                    out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width=".5"/>'
                               % (" ".join("%s,%s" % (self._f(a), self._f(b)) for a, b in pts), c, c))
                if not wet:
                    # the seam between two blocks
                    (sx, sy), (ex, ey) = self.P(bx, by, -turf), self.P(bx, by, -depth)
                    out.append('<path d="M%s %sL%s %s" stroke="%s" stroke-width=".6"/>'
                               % (self._f(sx), self._f(sy), self._f(ex), self._f(ey), shade(earth, FACE[k] * 0.82)))
        self.count += len(out)
        return out

    # ground
    def ground(self, x, y, col):
        self.tiles[(x, y)] = col

    def body(self):
        """All layers as SVG, ground runs of one colour merged."""
        runs = []
        for y in sorted({t[1] for t in self.tiles}):
            xs = sorted(t[0] for t in self.tiles if t[1] == y)
            i = 0
            while i < len(xs):
                j, col = i, self.tiles[(xs[i], y)]
                while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1 and self.tiles[(xs[j + 1], y)] == col:
                    j += 1
                pts = [self.P(*q) for q in ((xs[i], y, 0), (xs[j] + 1, y, 0), (xs[j] + 1, y + 1, 0), (xs[i], y + 1, 0))]
                runs.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width=".6"/>'
                            % (" ".join("%s,%s" % (self._f(a), self._f(b)) for a, b in pts), col, col))
                i = j + 1
        self.count += len(runs)
        runs = self.slab() + runs
        L = self.layers
        defs = "<defs>%s</defs>" % "".join(self.defs.values()) if self.defs else ""
        return defs + "".join(runs + L["ground"] + L["net"] + L["shadow"] + L["obj"])


# ---------------------------------------------------------------- pieces
# Every piece: f(r, x, y, **variant). Ground is drawn by the piece.

def smooth(x, y, seed, s=3.0):
    gx, gy = x / s, y / s
    x0, y0 = int(math.floor(gx)), int(math.floor(gy))
    fx, fy = gx - x0, gy - y0
    g = lambda i, j: h32(seed, i, j)
    a = g(x0, y0) + (g(x0 + 1, y0) - g(x0, y0)) * fx
    b = g(x0, y0 + 1) + (g(x0 + 1, y0 + 1) - g(x0, y0 + 1)) * fx
    return a + (b - a) * fy


def gcol(r, x, y, kind="grass"):
    ramp = r.p[kind]
    if not isinstance(ramp, list):
        return ramp
    v = smooth(x, y, "tone" + kind) * 0.8 + h32("g", x, y) * 0.2
    return ramp[min(len(ramp) - 1, int(v * len(ramp)))]


def meadow(r, x, y):
    r.ground(x, y, gcol(r, x, y))

def wet_meadow(r, x, y):
    r.ground(x, y, gcol(r, x, y, "wet"))
    r.line((x + 0.2, y + 0.55, 0), (x + 0.45, y + 0.55, 0), r.p["water"][0], r.T * 0.03, layer="ground")


def heath(r, x, y):
    r.ground(x, y, gcol(r, x, y, "heath"))

def water(r, x, y, shimmer=True, edges=None):
    """Plain water: one of two close tones per tile. In the SVG the fill drifts slowly (class wave)."""
    col = r.p["water"][0 if smooth(x, y, "water", 2.5) < 0.5 else 1]
    r.wet.add((x, y))
    r.rect(x, y, x + 1, y + 1, 0, col, layer="ground",
           extra=' stroke="%s" stroke-width=".6" class="wave" style="animation-delay:-%ss"' % (col, r._f(smooth(x, y, "wd", 2.0) * 8)))


def tree(r, cx, cy, kind="broadleaf", s=1.0, seed=0):
    """One tree at its base point; sizes and colours come in a few steps, each drawn once as a symbol."""
    p, T, f = r.p, r.T, r._f
    s = min((0.8, 0.9, 1.0, 1.1), key=lambda v: abs(v - s))
    up = C28 * T
    if kind == "pine":
        tall = int(h32("ph", seed) * 2)
        key = "p%d%d" % (s * 10, tall)
        h, w = (0.8 + 0.15 * tall) * s, 0.17 * s
        dx, dy = w * C14 * T, w * S14 * S28 * T

        def draw():
            b = -0.1 * s * up
            return ('<path d="M0 0V%s" stroke="%s" stroke-width="%s"/>' % (f(-0.12 * s * up), p["trunk"], f(T * 0.04)) +
                    '<path d="M%s %sL0 %sL0 %sz" fill="%s"/>' % (f(-dx), f(-dy + b), f(b), f(-h * up), p["pine"][0]) +
                    '<path d="M%s %sL0 %sL0 %sz" fill="%s"/>' % (f(dx), f(dy + b), f(b), f(-h * up), p["pine"][1]))
    else:
        tall, tone = int(h32("bh", seed) * 2), int(h32("bc", seed) * 3) if kind == "broadleaf" else 3
        key = "b%d%d%d" % (s * 10, tall, tone)
        hh = (0.45 + 0.08 * tall) * s
        col = p["broadleaf"][tone] if kind == "broadleaf" else p["orchard"]
        rad = (0.2 if kind == "broadleaf" else 0.13) * s

        def draw():
            ox, oy = -rad * 0.25 * C14 * T, -rad * 0.25 * S14 * S28 * T - (hh + rad * 0.3) * up
            return ('<path d="M0 0V%s" stroke="%s" stroke-width="%s"/>' % (f(-hh * up), p["trunk"], f(T * 0.045)) +
                    '<ellipse cy="%s" rx="%s" ry="%s" fill="%s"/>' % (f(-hh * up), f(rad * T), f(rad * 1.05 * T), shade(col, 0.86)) +
                    '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (f(ox), f(oy), f(rad * 0.62 * T), col))
    r.symbol(key, draw)
    bx, by = r.P(cx, cy, 0)
    r.layers[r.cur].append('<use href="#%s" x="%s" y="%s"/>' % (key, f(bx), f(by)))
    r.count += 1


def forest(r, x, y, kind="broadleaf", n=3):
    r.ground(x, y, r.p["floor"])
    spots = [(0.3, 0.3), (0.72, 0.45), (0.38, 0.75), (0.78, 0.82)][:n]
    for k, (u, v) in enumerate(spots):
        u += (h32("fu", x, y, k) - 0.5) * 0.16
        v += (h32("fv", x, y, k) - 0.5) * 0.16
        kk = kind if kind != "mixed" else ("pine" if h32("mk", x, y, k) < 0.5 else "broadleaf")
        tree(r, x + u, y + v, kk, 0.92 + 0.16 * h32("fs", x, y, k), seed=(x, y, k))


def field(r, x, y, crop="wheat", along="x"):
    """Plain crop colour; the second tone of each crop is the per-tile variant."""
    a, b = r.p[crop]
    r.ground(x, y, a if h32("fv", x, y) < 0.6 else b)

def orchard(r, x, y):
    r.ground(x, y, r.p["grass"][1])
    for u, v in ((0.28, 0.28), (0.72, 0.28), (0.28, 0.72), (0.72, 0.72)):
        tree(r, x + u, y + v, "orchard", 0.95, seed=(x, y, u, v))


def house(r, x, y, roof="terracotta", ridge="x", h=0.34, fp=(0.18, 0.2, 0.72, 0.62), garden=True,
          lit=0.0, seed=0, yard=None):
    p = r.p
    if garden:
        r.ground(x, y, yard or p["garden"])
    x0, y0, x1, y1 = x + fp[0], y + fp[1], x + fp[2], y + fp[3]
    zr = h + 0.24
    r.shadow(x0, y0, x1, y1, zr)
    r.box(x0, y0, x1, y1, 0, h, p["wall"][1], top=False)
    if r.th == "night" and lit > 0 and h32("hl", seed) < lit:
        r.rect(x0 + 0.12, y1, x0 + 0.2, y1, 0, ACCENT)
        r.line((x0 + 0.12, y1, h * 0.5), (x0 + 0.2, y1, h * 0.5), ACCENT, r.T * 0.08)
    elif r.th == "day":
        r.line((x0 + 0.12, y1, h * 0.5), (x0 + 0.2, y1, h * 0.5), p["glass"], r.T * 0.07)
    r.gable(x0 - 0.03, y0 - 0.03, x1 + 0.03, y1 + 0.03, h, zr, p["roof"][roof], ridge)


def farmhouse(r, x, y, roof="terracotta", seed=0):
    house(r, x, y, roof, "x", 0.3, (0.2, 0.22, 0.74, 0.66), True, lit=0.6, seed=seed, yard=r.p["dirt"])

def rowhouse(r, x, y, roofs=("terracotta", "ochre", "slate"), hs=(0.5, 0.62, 0.55), lit=0.3, seed=0,
             ground=None):
    p = r.p
    r.ground(x, y, ground or p["pavement"])
    n = len(hs)
    w = 0.86 / n
    y0, y1 = y + 0.2, y + 0.7
    r.shadow(x + 0.07, y0, x + 0.93, y1, max(hs) + 0.2)
    for i in range(n):
        x0 = x + 0.07 + i * w
        x1 = x0 + w
        h = hs[i]
        r.box(x0, y0, x1, y1, 0, h, p["wall"][i % 3], top=False)
        r.windows(x0, x1, y1, 0.02, h, lit, (seed, i), floor=0.24)
        r.gable(x0, y0 - 0.02, x1, y1 + 0.02, h, h + 0.2, p["roof"][roofs[i % len(roofs)]], "x")


def midrise(r, x, y, h=1.5, lit=0.35, seed=0, wall=0, ground=None, fp=(0.12, 0.14, 0.88, 0.86)):
    p = r.p
    r.ground(x, y, ground or p["pavement"])
    x0, y0, x1, y1 = x + fp[0], y + fp[1], x + fp[2], y + fp[3]
    r.shadow(x0, y0, x1, y1, h)
    col = p["wall"][wall]
    r.box(x0, y0, x1, y1, 0, h, col, top=False)
    r.windows(x0, x1, y1, 0, h, lit, seed)
    r.rect(x0, y0, x1, y1, h, p["flat"])


def tower(r, x, y, h=6.0, lit=0.3, seed=0, mast=False, steps=2, wall=0, ground=None, beacon=False, jit=(0, 0, 0)):
    """Tower with setbacks. Tiers shrink by 0.12 a side; heights split 55/30/15."""
    p = r.p
    r.ground(x, y, ground or p["pavement"])
    jx, jy, sh = jit
    fps = [(a + jx + sh, b + jy + sh, c + jx - sh, d + jy - sh)
           for a, b, c, d in [(0.1, 0.1, 0.9, 0.9), (0.22, 0.22, 0.78, 0.78), (0.32, 0.32, 0.68, 0.68)][:steps + 1]]
    splits = {0: [1.0], 1: [0.65, 0.35], 2: [0.55, 0.3, 0.15]}[steps]
    r.shadow(x + fps[0][0], y + fps[0][1], x + fps[0][2], y + fps[0][3], h)
    z = 0.0
    col = p["wall"][wall]
    r.winbuf = {}
    for k, (fp, sp) in enumerate(zip(fps, splits)):
        x0, y0, x1, y1 = x + fp[0], y + fp[1], x + fp[2], y + fp[3]
        z1 = z + h * sp
        r.box(x0, y0, x1, y1, z, z1, col, top=False)
        r.windows(x0, x1, y1, z, z1, lit, (seed, k))
        r.rect(x0, y0, x1, y1, z1, p["flat"])
        z = z1
    r.flush(r.winbuf)
    r.winbuf = None
    if mast or beacon:
        cx, cy = x + 0.5 + jx, y + 0.5 + jy
        top = z + (0.9 if beacon else 0.7)
        r.line((cx, cy, z), (cx, cy, top), p["crane"] if r.th == "day" else p["muted"], r.T * 0.035)
        if beacon and r.th == "night":
            r.ell((cx, cy, top), 0.22, 0.22, ACCENT, ' fill-opacity=".18" class="beacon"', layer="glow")
            r.ell((cx, cy, top), 0.07, 0.07, ACCENT, ' class="beacon"', layer="glow")
        elif beacon:
            r.ell((cx, cy, top), 0.06, 0.06, shade(p["crane"], 0.9))


def landmark(r, x, y, h=10.0, seed=0):
    """Tallest of the tier: three setbacks, a crown band and the beacon."""
    p = r.p
    tower(r, x, y, h, lit=0.55, seed=seed, steps=2, wall=0, ground=p["plaza"], beacon=True)
    # crown band on the top tier
    z = h
    x0, y0, x1, y1 = x + 0.32, y + 0.32, x + 0.68, y + 0.68
    band = shade(p["wall"][0], 1.04) if r.th == "day" else ACCENT
    r.line((x0, y1, z - 0.12), (x1, y1, z - 0.12), band, r.T * 0.05)


def milestone(r, x, y):
    p = r.p
    r.ground(x, y, gcol(r, x, y))
    r.rect(x + 0.3, y + 0.3, x + 0.7, y + 0.7, 0, p["pavement"], layer="ground")
    x0, y0, x1, y1 = x + 0.42, y + 0.42, x + 0.58, y + 0.58
    r.shadow(x0, y0, x1, y1, 0.5)
    r.box(x0, y0, x1, y1, 0, 0.38, p["stone"], top=False)
    c = (x + 0.5, y + 0.5)
    r.poly([(x0, y1, 0.38), (x1, y1, 0.38), (c[0], c[1], 0.52)], shade(p["stone"], FACE[1]))
    r.poly([(x1, y0, 0.38), (x1, y1, 0.38), (c[0], c[1], 0.52)], shade(p["stone"], FACE[2]))
    r.poly([(x0, y0, 0.38), (x1, y0, 0.38), (c[0], c[1], 0.52)], p["stone"])
    if r.th == "night":
        r.ell((x + 0.5, y + 0.75, 0), 0.18, 0.09, ACCENT, ' fill-opacity=".2"', layer="glow")


def construction(r, x, y, h=1.6):
    """This week: a half-built midrise in scaffolding, a crane beside it."""
    p = r.p
    r.ground(x, y, p["dirt"])
    x0, y0, x1, y1 = x + 0.16, y + 0.2, x + 0.74, y + 0.84
    built = h * 0.55
    r.shadow(x0, y0, x1, y1, built)
    r.box(x0, y0, x1, y1, 0, built, shade(p["wall"][2], 0.95), top=False)
    r.rect(x0, y0, x1, y1, built, p["flat"])
    sc = p["scaffold"]
    w = r.T * 0.025
    for zz in (0.35 * k for k in range(1, int(h / 0.35) + 1)):
        r.line((x0 - 0.03, y1 + 0.03, zz), (x1 + 0.03, y1 + 0.03, zz), sc, w)
        r.line((x1 + 0.03, y0, zz), (x1 + 0.03, y1 + 0.03, zz), sc, w)
    for u in (x0 - 0.03, (x0 + x1) / 2, x1 + 0.03):
        r.line((u, y1 + 0.03, 0), (u, y1 + 0.03, h), sc, w)
    r.line((x1 + 0.03, y0, 0), (x1 + 0.03, y0, h), sc, w)
    # crane: mast + jib + counter-jib, jib along x
    mx, my = x + 0.84, y + 0.3
    top = h + 1.3
    cr = p["crane"] if r.th == "day" else "#77736B"
    r.line((mx, my, 0), (mx, my, top), cr, r.T * 0.05)
    px, py = r.P(mx, my, top)
    r.line((mx - 0.45, my, top), (mx + 1.25, my, top), cr, r.T * 0.04,
           ' class="jib" style="transform-origin:%spx %spx"' % (r._f(px), r._f(py)))
    r.line((mx + 0.9, my, top), (mx + 0.9, my, top - 0.55), cr, r.T * 0.015)
    r.box(mx - 0.45, my - 0.05, mx - 0.3, my + 0.05, top - 0.1, top, shade(cr, 0.9))
    if r.th == "night":
        r.ell((mx, my, top + 0.06), 0.05, 0.05, ACCENT, ' class="beacon"', layer="glow")


def park(r, x, y, seed=0):
    p = r.p
    r.ground(x, y, p["park"])
    tree(r, x + 0.4 + 0.2 * h32("pt", seed), y + 0.5, "broadleaf", 0.9, seed=("p1", seed))

def plaza(r, x, y):
    p = r.p
    r.ground(x, y, p["plaza"] if h32("pz", x, y) < 0.6 else p["pavement"])

# ---- network
ROAD = {  # width (tiles), surface key, centre marking
    "main": (0.56, "asphalt", True), "avenue": (0.78, "avenue", True),
    "street": (0.42, "asphalt", False), "track": (0.26, "dirt", False), "bridge": (0.56, "bridge", True),
    "country": (0.4, "asphalt", False),
}


def road(r, x, y, kind="main", mask=("E", "W"), under=None, lamps=False):
    p = r.p
    w, surf, marks = ROAD[kind]
    col = p[surf]
    if under is None:
        under = p["pavement"] if kind in ("main", "avenue", "street") else gcol(r, x, y)
    if kind == "bridge":
        mask = ("E", "W")
    if kind == "bridge":
        water(r, x, y, shimmer=False)
    else:
        r.ground(x, y, under)
    a, b = 0.5 - w / 2, 0.5 + w / 2
    z = 0.12 if kind == "bridge" else 0
    lay = "obj" if kind == "bridge" else "net"
    if kind == "bridge":
        r.cur = "obj"
        r.box(x, y + a, x + 1, y + b, 0.02, z, col, top=False)
    parts = [(a, a, b, b)]
    if "N" in mask: parts.append((a, 0, b, a))
    if "S" in mask: parts.append((a, b, b, 1))
    if "W" in mask: parts.append((0, a, a, b))
    if "E" in mask: parts.append((b, a, 1, b))
    for (u0, v0, u1, v1) in parts:
        r.rect(x + u0, y + v0, x + u1, y + v1, z, col, layer=lay,
               extra=' stroke="%s" stroke-width=".5"' % col)
    if marks:
        dash = ' stroke-dasharray="%s %s"' % (r._f(r.T * 0.16), r._f(r.T * 0.14))
        if "E" in mask and "W" in mask:
            r.line((x, y + 0.5, z), (x + 1, y + 0.5, z), p["mark"], r.T * 0.03, dash, layer=lay)
        if "N" in mask and "S" in mask and kind != "bridge":
            r.line((x + 0.5, y, z), (x + 0.5, y + 1, z), p["mark"], r.T * 0.03, dash, layer=lay)
    if kind == "bridge":
        for v in (a, b):
            r.line((x, y + v, z + 0.1), (x + 1, y + v, z + 0.1), p["rail"], r.T * 0.025)
    if lamps or kind == "avenue":
        for v, u in ((a - 0.05, 0.25), (b + 0.05, 0.75)):
            r.line((x + u, y + v, 0), (x + u, y + v, 0.42), p["lamp"], r.T * 0.025)
            if r.th == "night":
                r.ell((x + u, y + v, 0.42), 0.04, 0.04, ACCENT, layer="glow")
            else:
                r.ell((x + u, y + v, 0.42), 0.035, 0.035, shade(p["lamp"], 0.8))


def car(r, x, y, u=0.3, lane=0.38, col=None, dirn=1, accent=False):
    p = r.p
    c = ACCENT if accent else (col or p["car"][0])
    x0, y0 = x + u, y + lane
    r.box(x0, y0, x0 + 0.3, y0 + 0.14, 0.02, 0.1, c)
    r.box(x0 + 0.08, y0 + 0.02, x0 + 0.22, y0 + 0.12, 0.1, 0.16, shade(c, 0.9))
    if r.th == "night":
        hx = x0 + (0.32 if dirn > 0 else -0.02)
        r.ell((hx, y0 + 0.07, 0.06), 0.03, 0.03, ACCENT, layer="glow")


# ---- pieces added for the day -> tile table
def kiosk(r, x, y, lit=0.3, seed=0, ground=None):
    """Level 1 in a town or city: a one-storey shed or shop."""
    p = r.p
    r.ground(x, y, ground or p["pavement"])
    x0, y0, x1, y1 = x + 0.2, y + 0.26, x + 0.8, y + 0.74
    h = 0.3
    r.shadow(x0, y0, x1, y1, h)
    r.box(x0, y0, x1, y1, 0, h, p["wall"][int(h32("kw", seed) * 3)], top=False)
    r.rect(x0, y0, x1, y1, h, p["flat"])
    win = ACCENT if (r.th == "night" and h32("k", seed) < max(lit, 0.5)) else p["glass"]
    r.line((x0 + 0.1, y1, 0.15), (x1 - 0.12, y1, 0.15), win, r.T * 0.08)

def allotment(r, x, y, seed=0):
    """1-2 contributions in a town: garden plots and a shed."""
    p = r.p
    r.ground(x, y, p["garden"])
    plots = [(0.1, 0.12, 0.46, 0.46), (0.54, 0.12, 0.9, 0.46), (0.1, 0.54, 0.46, 0.9), (0.54, 0.54, 0.9, 0.9)]
    for k, (a, b, c, d) in enumerate(plots):
        crop = ["greens", "plowed", "wheat", "greens"][(k + int(h32("al", seed) * 4)) % 4]
        r.rect(x + a, y + b, x + c, y + d, 0, p[crop][0], layer="ground")
    r.box(x + 0.62, y + 0.6, x + 0.82, y + 0.78, 0, 0.16, shade(p["wall"][2], 0.9), top=False)
    r.gable(x + 0.6, y + 0.58, x + 0.84, y + 0.8, 0.16, 0.24, p["roof"]["slate"], "x")


def garden(r, x, y, seed=0):
    """Nothing, in a town: a lawn with a hedge and a tree."""
    p = r.p
    r.ground(x, y, p["garden"])
    r.box(x + 0.08, y + 0.84, x + 0.92, y + 0.92, 0, 0.1, shade(p["broadleaf"][1], 1.0))
    if h32("gt", seed) < 0.7:
        tree(r, x + 0.3 + 0.4 * h32("gx", seed), y + 0.4, "broadleaf", 0.8, seed=("g", seed))


def edge_street(r, xe, y0, y1, kind="street"):
    """A street on the edge between two week columns, so it never takes a day's tile."""
    p = r.p
    w, col = {"street": (0.2, p["asphalt"]), "track": (0.13, p["dirt"])}[kind]
    r.rect(xe - w / 2, y0, xe + w / 2, y1, 0, col, layer="net", extra=' stroke="%s" stroke-width=".5"' % col)


def marker(r, x, y):
    """The milestone, small, on the road verge of the first active day's week."""
    p = r.p
    cx, cy = x + 0.5, y + 0.1
    x0, y0, x1, y1 = cx - 0.07, cy - 0.07, cx + 0.07, cy + 0.07
    r.shadow(x0, y0, x1, y1, 0.4)
    r.box(x0, y0, x1, y1, 0, 0.32, p["stone"], top=False)
    r.poly([(x0, y1, 0.32), (x1, y1, 0.32), (cx, cy, 0.44)], shade(p["stone"], FACE[1]))
    r.poly([(x1, y0, 0.32), (x1, y1, 0.32), (cx, cy, 0.44)], shade(p["stone"], FACE[2]))
    if r.th == "night":
        r.ell((cx, cy + 0.15, 0), 0.14, 0.07, ACCENT, ' fill-opacity=".22"', layer="glow")
