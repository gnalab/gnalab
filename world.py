"""A year of GitHub contributions as a small world.

    python world.py                 writes preview.html: every drawing up close, and a made-up year
    python world.py <login> <dir>   writes world-light.svg and world-dark.svg (needs GITHUB_TOKEN)

Every tile is a day. A house is an active day, and taller means more. Grass is a rest day.
Trees are a long break. Yellow is today.

The drawings are in assets/. house-3-a.svg, house-3-b.svg, ... are all houses with 3 floors, and
tree-a.svg, tree-b.svg, ... are all trees. Add a file and it joins the mix.
"""
import base64
import json
import math
import os
import random
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

# ---- the rules: what the data means

MAX_FLOORS = 6
ONE_TREE = 4      # days from the nearest activity
TWO_TREES = 12


def floors(count):
    """Each floor is double the one before: 1, 2-3, 4-7, 8-15, 16-31, 32+."""
    return min(MAX_FLOORS, count.bit_length())


def trees(distance):
    return (distance >= ONE_TREE) + (distance >= TWO_TREES)


# ---- the look: sizes are in tiles

WIDTH = 1280
MARGIN = 30
TURN = math.radians(8)      # the drawings are made for this camera, so changing it means redrawing them
TILT = math.radians(40)
SLAB = 0.8
TALLEST = 2.3               # room to keep above the back row

ASSETS = Path(__file__).parent / "assets"
CANVAS = (160, 320)         # every drawing's viewBox
CENTER = (80, 270)          # where the middle of the tile is on it
TILE = 100                  # how big a tile is on it

THEMES = {
    "light": dict(text="#6A6862", grass=("#C6D0A2", "#BECA99"), earth=("#B39B78", "#8F7B5E"), today="#E8AE35"),
    "dark": dict(text="#9A99A1", grass=("#35402D", "#303A29"), earth=("#4A3E30", "#372E24"), today="#E8AE35"),
}

# The drawings are made in light colors. These say what each color turns into. In the dark, a color
# that isn't listed is dimmed; on today's house, it stays as it is.
DARK = {
    "#F3EEE4": "#C9C4BA", "#CFC7B8": "#8B877F", "#DDD5C6": "#A5A097",       # walls
    "#B9735A": "#A0604A", "#94573F": "#74432F",                             # terracotta roof
    "#7E8794": "#5D6675", "#626A76": "#454D5A",                             # slate roof
    "#7C8791": "#3B424B", "#7A5C45": "#4A382B",                             # glass, door
    "#93A973": "#566D49", "#7F9864": "#455B3B", "#6F8C68": "#46614B", "#5C7857": "#374F3D", "#7A6650": "#463A2E",
}
DIM = 0.68
TODAY = {
    "#F3EEE4": "#F8CB6B", "#CFC7B8": "#CC9124", "#DDD5C6": "#E0A63A",
    "#B9735A": "#E8AE35", "#94573F": "#B87F17", "#7E8794": "#E8AE35", "#626A76": "#B87F17",
    "#7C8791": "#94660F", "#7A5C45": "#7A5310",
}


class Camera:
    """Turns a point in the world into a point in the picture. x: week, y: weekday, z: height."""

    def __init__(self, size, left, top):
        self.size, self.left, self.top = size, left, top

    def point(self, x, y, z=0.0):
        across = x * math.cos(TURN) - y * math.sin(TURN)
        away = x * math.sin(TURN) + y * math.cos(TURN)
        return (self.left + across * self.size,
                self.top + (away * math.sin(TILT) - z * math.cos(TILT)) * self.size)

    def face(self, corners, color):
        points = " ".join("%.1f,%.1f" % self.point(*c) for c in corners)
        # the thin outline hides the hairline gaps between neighbours
        return f'<polygon points="{points}" fill="{color}" stroke="{color}" stroke-width=".5"/>'


# ---- the pieces: each one stands on the tile whose back left corner is (x, y)

def tile(cam, x, y, color):
    return cam.face([(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)], color)


def front_edge(cam, x, y, color):
    return cam.face([(x, y + 1), (x + 1, y + 1), (x + 1, y + 1, -SLAB), (x, y + 1, -SLAB)], color)


def right_edge(cam, x, y, color):
    return cam.face([(x + 1, y), (x + 1, y + 1), (x + 1, y + 1, -SLAB), (x + 1, y, -SLAB)], color)


# ---- the drawings

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
COLOR = re.compile(r"(?<!\()#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|^(?:white|black)$")


def recolor(value, look):
    def swap(match):
        c = {"white": "#FFFFFF", "black": "#000000"}.get(match[0], match[0]).upper()
        if len(c) == 4:
            c = "#" + "".join(2 * ch for ch in c[1:])
        if look == "today":
            return TODAY.get(c, c)
        if look == "dark":
            return DARK.get(c) or "#%02X%02X%02X" % tuple(round(int(c[i:i + 2], 16) * DIM) for i in (1, 3, 5))
        return c
    return COLOR.sub(swap, value)


class Art:
    """The drawings in assets/. Each one used is written into the picture once, then placed by name."""

    def __init__(self, theme, size):
        self.theme, self.scale, self.used = theme, size / TILE, {}

    @staticmethod
    def names(kind):
        found = sorted(p.stem for p in ASSETS.glob(f"{kind}-*.svg"))
        return found or sys.exit(f"no drawing called {kind}-*.svg in {ASSETS}")

    def place(self, name, at, today=False):
        """Puts a drawing down so that the middle of its tile is at the given point."""
        key = f"{name}-today" if today else name
        if key not in self.used:
            self.used[key] = self.load(name, key, "today" if today else self.theme)
        return f'<use href="#{key}" x="{at[0]:.1f}" y="{at[1]:.1f}"/>'

    def load(self, name, key, look):
        root = ET.parse(ASSETS / f"{name}.svg").getroot()
        if [float(v) for v in re.split(r"[ ,]+", root.get("viewBox", "0").strip())] != [0, 0, *CANVAS]:
            sys.exit(f'{name}.svg: the viewBox has to be "0 0 {CANVAS[0]} {CANVAS[1]}", like template.svg')
        if root.find(f".//{{{SVG}}}style") is not None:
            sys.exit(f"{name}.svg: has a <style> block; export it with colors as attributes instead")
        for parent in root.iter():
            for child in list(parent):
                if not str(child.tag).startswith(f"{{{SVG}}}") or child.tag == f"{{{SVG}}}metadata":
                    parent.remove(child)      # notes that drawing programs leave behind
        for el in root.iter():
            for k, v in list(el.attrib.items()):
                if k.startswith("{") and not k.endswith("}href"):
                    del el.attrib[k]
                elif k == "id":
                    el.set(k, f"{key}.{v}")   # two files may use the same id
                elif k.endswith("href") and v.startswith("#"):
                    el.set(k, f"#{key}.{v[1:]}")
                else:
                    el.set(k, recolor(re.sub(r"url\(['\"]?#([^)'\"]+)['\"]?\)", rf"url(#{key}.\1)", v), look))
        inner = "".join(ET.tostring(el, encoding="unicode").strip() for el in root)
        inner = re.sub(r">\s+<", "><", inner.replace(f' xmlns="{SVG}"', ""))
        paint = "".join(f' {k}="{root.get(k)}"' for k in ("fill", "stroke") if root.get(k))
        return (f'<g id="{key}"{paint} transform="scale({self.scale:.4f}) translate({-CENTER[0]} {-CENTER[1]})">'
                f'{inner}</g>')

    def defs(self):
        return f'<defs>{"".join(self.used.values())}</defs>'


# ---- the world

def distances(counts):
    """Days to the nearest active day, for every day."""
    out = [len(counts)] * len(counts)
    for order in (range(len(counts)), reversed(range(len(counts)))):
        away = len(counts)
        for i in order:
            away = 0 if counts[i] else away + 1
            out[i] = min(out[i], away)
    return out


def draw_year(days, theme):
    """days: [(date, count)], oldest first, with no gaps. The last one is today."""
    colors = THEMES[theme]
    # an ordinal counts days so that every multiple of 7 is a Sunday: // is the week, % the weekday
    first_week = days[0][0].toordinal() // 7
    spot = [(d.toordinal() // 7 - first_week, d.toordinal() % 7) for d, _ in days]
    taken = set(spot)
    weeks = spot[-1][0] + 1

    size = (WIDTH - 2 * MARGIN) / (weeks * math.cos(TURN) + 7 * math.sin(TURN))
    headroom = TALLEST * math.cos(TILT) * size
    cam = Camera(size, MARGIN + 7 * math.sin(TURN) * size, headroom)

    art = Art(theme, size)

    ground, things, labels = [], [], []
    for (day, count), (x, y), distance in zip(days, spot, distances([c for _, c in days])):
        today = day == days[-1][0]
        # shades and random picks hang on the date, so they stay put as the year moves on
        rnd = random.Random(day.toordinal())
        shade = colors["grass"][(day.toordinal() // 7 + y) % 2]
        ground.append(tile(cam, x, y, colors["today"] if today and not count else shade))
        if (x, y + 1) not in taken:
            ground.append(front_edge(cam, x, y, colors["earth"][0]))
        if (x + 1, y) not in taken:
            ground.append(right_edge(cam, x, y, colors["earth"][1]))

        thing = ""
        if count:
            thing = art.place(rnd.choice(art.names(f"house-{floors(count)}")), cam.point(x + .5, y + .5), today)
        elif not today:
            for u, v in ((0.4, 0.5), (0.75, 0.78))[:trees(distance)]:
                foot = cam.point(x + u + rnd.uniform(-.2, .2), y + v + rnd.uniform(-.2, .2))
                thing += art.place(rnd.choice(art.names("tree")), foot)
        things.append(((y, x), thing))

        if day.day == 1:
            lx, ly = cam.point(x, 7, -SLAB)
            labels.append(f'<text x="{lx:.1f}" y="{ly + 32:.1f}">{day:%b}</text>')

    # back to front, then left to right, so nearer things cover the ones behind
    things.sort(key=lambda t: t[0])
    height = round(cam.point(weeks, 7, -SLAB)[1] + 48)
    total = sum(c for _, c in days)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" role="img" '
            f'aria-label="{total:,} contributions in the last year, drawn as a small world">'
            + art.defs() + "".join(ground) + "".join(thing for _, thing in things)
            + f'<g fill="{colors["text"]}" font-size="22" font-family="system-ui, sans-serif">{"".join(labels)}</g></svg>')


# ---- the data

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  weeks { contributionDays { date contributionCount } } } } } }"""


def fetch(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "world"})
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API: {body['errors'][0]['message']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(date.fromisoformat(d["date"]), d["contributionCount"]) for w in weeks for d in w["contributionDays"]]


def fake_year():
    """Mostly quiet, with a few busy stretches: (first week, last week, chance of activity, biggest day)."""
    busy = [(5, 7, .5, 6), (19, 24, .8, 40), (36, 38, .5, 9), (48, 53, .8, 50)]
    rnd = random.Random(4)
    days = []
    for i in range(366):
        chance, most = next(((c, m) for a, b, c, m in busy if a <= i // 7 <= b), (.015, 3))
        count = math.ceil(rnd.random() ** 2 * most) if rnd.random() < chance else 0
        days.append((date.today() - timedelta(days=365 - i), count))
    days[-1] = (days[-1][0], 10)
    return days


# ---- output

def draw_sheet(theme):
    """Every drawing on a tile of its own, big enough to check. Today's colors are on the last row."""
    colors, size, step = THEMES[theme], 74, 1.5
    art = Art(theme, size)
    names = [n for i in range(MAX_FLOORS) for n in art.names(f"house-{i + 1}")] + art.names("tree")
    todays = [art.names(f"house-{i + 1}")[0] for i in range(MAX_FLOORS)]
    out, per_row, row_height = "", 10, 262
    rows = [(names[i:i + per_row], False) for i in range(0, len(names), per_row)] + [(todays, True)]
    for r, (row, today) in enumerate(rows):
        for i, name in enumerate(row):
            cam = Camera(size, 40 + i * step * size * 1.1, 170 + r * row_height)
            out += tile(cam, 0, 0, colors["grass"][0]) + front_edge(cam, 0, 0, colors["earth"][0])
            out += right_edge(cam, 0, 0, colors["earth"][1]) + art.place(name, cam.point(.5, .5), today)
            lx, ly = cam.point(0, 1, -SLAB)
            out += f'<text x="{lx:.0f}" y="{ly + 30:.0f}" font-size="15" fill="{colors["text"]}">{name}</text>'
    return (f'<svg xmlns="{SVG}" viewBox="0 0 {WIDTH} {len(rows) * row_height + 60}" font-family="system-ui, sans-serif">'
            f'{art.defs()}{out}</svg>')


def preview():
    days = fake_year()
    # as images, the way GitHub shows them
    show = lambda svg: f'<img src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">'
    panels = "".join(f'<section style="background:{background}">{show(draw_year(days, theme))}{show(draw_sheet(theme))}</section>'
                     for theme, background in (("light", "#FFFFFF"), ("dark", "#0D1117")))
    Path("preview.html").write_text(
        "<!doctype html><meta charset=utf-8><title>world preview</title>"
        "<style>body{margin:0}section{padding:32px}img{display:block;width:100%;max-width:850px;margin:0 auto 24px}</style>"
        + panels, encoding="utf-8")
    print("wrote preview.html")


def main(args):
    if not args:
        return preview()
    if len(args) != 2:
        sys.exit(__doc__)
    login, out = args[0], Path(args[1])
    token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
    days = fetch(login, token)
    out.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (out / f"world-{theme}.svg").write_text(draw_year(days, theme), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
