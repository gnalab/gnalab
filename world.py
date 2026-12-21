"""A year of GitHub contributions as a small world.

    python world.py                 writes preview.html: the houses up close, and a made-up year
    python world.py <login> <dir>   writes world-light.svg and world-dark.svg (needs GITHUB_TOKEN)
"""
import json
import math
import os
import random
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

# ---- rules
MAX_FLOORS = 6
TREE_STAGE_1 = 4
TREE_STAGE_2 = 12

def floors(count):
    return min(MAX_FLOORS, count.bit_length())

def trees(distance):
    return (distance >= TREE_STAGE_1) + (distance >= TREE_STAGE_2)

# ---- look
WIDTH = 1280
MARGIN = 30
TURN = math.radians(8)
TILT = math.radians(40)
SLAB = 0.8
FLOOR = 0.3
PLINTH = 0.15
ROOF = 0.32
WALL = 0.15

THEMES = {
    "light": dict(
        text="#6A6862", grass=("#C6D0A2", "#BECA99"), earth=("#B39B78", "#8F7B5E"), tree=("#93A973", "#7F9864"),
        house=dict(front="#F3EEE4", side="#CFC7B8", roof="#B9735A"),
        today=dict(front="#F6C25B", side="#C98A1E", roof="#E09A1F"),
    ),
    "dark": dict(
        text="#9A99A1", grass=("#35402D", "#303A29"), earth=("#4A3E30", "#372E24"), tree=("#4C6141", "#3F5336"),
        house=dict(front="#C9C4BA", side="#8B877F", roof="#A0604A"),
        today=dict(front="#F6C25B", side="#C98A1E", roof="#E09A1F"),
    ),
}

class Camera:
    def __init__(self, size, left, top):
        self.size, self.left, self.top = size, left, top

    def point(self, x, y, z=0.0):
        across = x * math.cos(TURN) - y * math.sin(TURN)
        away = x * math.sin(TURN) + y * math.cos(TURN)
        return (self.left + across * self.size,
                self.top + (away * math.sin(TILT) - z * math.cos(TILT)) * self.size)

    def face(self, corners, color):
        points = " ".join("%.1f,%.1f" % self.point(*c) for c in corners)
        return f'<polygon points="{points}" fill="{color}" stroke="{color}" stroke-width=".5"/>'


# ---- pieces
def tile(cam, x, y, color):
    return cam.face([(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)], color)

def front_edge(cam, x, y, color):
    return cam.face([(x, y + 1), (x + 1, y + 1), (x + 1, y + 1, -SLAB), (x, y + 1, -SLAB)], color)

def right_edge(cam, x, y, color):
    return cam.face([(x + 1, y), (x + 1, y + 1), (x + 1, y + 1, -SLAB), (x + 1, y, -SLAB)], color)

def house(cam, x, y, n, colors):
    left, right, back, front = x + WALL, x + 1 - WALL, y + WALL, y + 1 - WALL
    ridge = y + 0.5
    eaves = PLINTH + FLOOR * n
    top = eaves + ROOF
    return "".join([
        cam.face([(left, front), (right, front), (right, front, eaves), (left, front, eaves)], colors["front"]),
        cam.face([(right, back), (right, front), (right, front, eaves), (right, ridge, top), (right, back, eaves)],
                 colors["side"]),
        cam.face([(left, front, eaves), (right, front, eaves), (right, ridge, top), (left, ridge, top)], colors["roof"]),
    ])

def tree(cam, x, y, colors):
    """(x, y) is the foot of the tree."""
    cx, cy = cam.point(x, y)
    s = cam.size
    light, dark = colors
    return (f'<ellipse cx="{cx:.1f}" cy="{cy - s * .26:.1f}" rx="{s * .2:.1f}" ry="{s * .25:.1f}" fill="{dark}"/>'
            f'<circle cx="{cx - s * .05:.1f}" cy="{cy - s * .34:.1f}" r="{s * .13:.1f}" fill="{light}"/>')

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
    first_week = days[0][0].toordinal() // 7
    spot = [(d.toordinal() // 7 - first_week, d.toordinal() % 7) for d, _ in days]
    taken = set(spot)
    weeks = spot[-1][0] + 1

    size = (WIDTH - 2 * MARGIN) / (weeks * math.cos(TURN) + 7 * math.sin(TURN))
    headroom = (PLINTH + FLOOR * MAX_FLOORS + ROOF) * math.cos(TILT) * size
    cam = Camera(size, MARGIN + 7 * math.sin(TURN) * size, headroom)

    ground, things, labels = [], [], []
    for (day, count), (x, y), distance in zip(days, spot, distances([c for _, c in days])):
        today = day == days[-1][0]
        # shades and tree positions hang on the date, so they stay put as the year moves on
        shade = colors["grass"][(day.toordinal() // 7 + y) % 2]
        ground.append(tile(cam, x, y, colors["today"]["roof"] if today and not count else shade))
        if (x, y + 1) not in taken:
            ground.append(front_edge(cam, x, y, colors["earth"][0]))
        if (x + 1, y) not in taken:
            ground.append(right_edge(cam, x, y, colors["earth"][1]))

        art = ""
        if count:
            art = house(cam, x, y, floors(count), colors["today" if today else "house"])
        else:
            rnd = random.Random(day.toordinal())
            for u, v in ((0.4, 0.5), (0.75, 0.78))[:trees(distance)]:
                art += tree(cam, x + u + rnd.uniform(-.2, .2), y + v + rnd.uniform(-.2, .2), colors["tree"])
        things.append(((y, x), art))

        if day.day == 1:
            lx, ly = cam.point(x, 7, -SLAB)
            labels.append(f'<text x="{lx:.1f}" y="{ly + 32:.1f}">{day:%b}</text>')

    # back to front, then left to right, so nearer things cover the ones behind
    things.sort(key=lambda t: t[0])
    height = round(cam.point(weeks, 7, -SLAB)[1] + 48)
    total = sum(c for _, c in days)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" role="img" '
            f'aria-label="{total:,} contributions in the last year, drawn as a small world">'
            + "".join(ground) + "".join(art for _, art in things)
            + f'<g fill="{colors["text"]}" font-size="22" font-family="system-ui, sans-serif">{"".join(labels)}</g></svg>')


# ---- data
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
def draw_houses(theme):
    """Every house height side by side, big enough to polish."""
    colors, cam = THEMES[theme], Camera(110, 60, 190)
    art = ""
    for n in range(MAX_FLOORS + 1):
        x = n * 1.45
        art += tile(cam, x, 0, colors["grass"][0]) + front_edge(cam, x, 0, colors["earth"][0])
        art += right_edge(cam, x, 0, colors["earth"][1])
        art += house(cam, x, 0, n, colors["house"]) if n else tree(cam, x + .5, .6, colors["tree"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} 460">{art}</svg>'

def preview():
    days = fake_year()
    panels = "".join(f'<section style="background:{background}">{draw_houses(theme)}{draw_year(days, theme)}</section>'
                     for theme, background in (("light", "#FFFFFF"), ("dark", "#0D1117")))
    Path("preview.html").write_text(
        "<!doctype html><meta charset=utf-8><title>world preview</title>"
        "<style>body{margin:0}section{padding:32px}svg{display:block;width:100%;max-width:850px;margin:auto}</style>"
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