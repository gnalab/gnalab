"""Year world: the rules, day -> tile.

Grid: one column per week, 18 rows.
  rows 0-4    back country (no data; grows from the days next to it)
  rows 5-7    Sun, Mon, Tue
  row  8      the main road (the timeline)
  rows 9-12   Wed, Thu, Fri, Sat
  rows 13-17  front country (no data)

A day's contribution count decides HOW MUCH stands on its tile (the bucket and the height).
Its neighbourhood decides WHAT IT LOOKS LIKE (country, town or city style).
"""
import math

from .kit import *

DAY_ROW = [5, 6, 7, 9, 10, 11, 12]      # Sun..Sat
ROAD_ROW = 8
H = 18
DISTRICT = ["wild", "country", "country", "town", "town", "city", "city"]   # by district value 0..6

# ---- normalisation
BIG_DAY = 40                      # an absolutely busy day
SPREAD = 1.3                      # >1 keeps ordinary days lower, so the busy ones stand out
CEILING = [(30, 1), (150, 2), (600, 3), (1500, 4), (4000, 5)]   # year total -> highest level
LEVEL_H = {1: (0.3, 0.3), 2: (0.5, 0.65), 3: (0.8, 1.2), 4: (1.4, 2.4), 5: (2.6, 4.8), 6: (5.0, 10.0)}
LEVEL_NAME = {0: "nothing", 1: "a little", 2: "some", 3: "steady", 4: "busy", 5: "very busy", 6: "peak"}


def year_stats(counts):
    act = sorted(c for wk in counts for c in wk if c)
    total = sum(act)
    busy = act[min(len(act) - 1, int(0.95 * len(act)))] if act else 1
    cap = 6
    for lim, L in CEILING:
        if total < lim:
            cap = L
            break
    return total, max(1, busy), cap


def score(c, busy):
    """Half relative to the year's own busy day, half to an absolute busy day."""
    if c <= 0:
        return 0.0
    rel = math.log1p(c) / math.log1p(busy)
    ab = math.log1p(c) / math.log1p(BIG_DAY)
    return 0.5 * rel + 0.5 * ab


def level_of(c, busy, cap):
    """-> (level 0..6, position 0..1 inside the level)."""
    if c <= 0:
        return 0, 0.0
    s = score(c, busy) ** SPREAD * cap
    L = max(1, min(cap, math.ceil(s - 1e-9)))
    t = max(0.0, min(1.0, s - (L - 1)))
    return L, t


def level_height(L, t):
    lo, hi = LEVEL_H[L]
    return lo + (hi - lo) * t


def vnoise(x, y, seed, s=4.0):
    gx, gy = x / s, y / s
    x0, y0 = int(math.floor(gx)), int(math.floor(gy))
    fx, fy = gx - x0, gy - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    g = lambda i, j: h32(seed, i, j)
    a = g(x0, y0) + (g(x0 + 1, y0) - g(x0, y0)) * fx
    b = g(x0, y0 + 1) + (g(x0 + 1, y0 + 1) - g(x0, y0 + 1)) * fx
    return a + (b - a) * fy


SPILL_FROM = 3       # towns and cities grow into the country rows; fields and farms don't
SPILL_MAX = 4


def spill(b, W, water_cols, seed, off):
    """Buildings beyond the day rows: each busy day's level falls off with distance, at a rate that
    differs per column, so district edges are ragged. -> {(x, y): level} for country-row tiles."""
    out = {}
    src = [(q, L) for q, L in b.items() if L >= SPILL_FROM]
    for x in range(W):
        if x in water_cols:
            continue
        fall = 1.4 + 1.2 * h32(seed, "fall", x + off)
        for y in range(H):
            if y in DAY_ROW or y == ROAD_ROW:
                continue
            best = 0.0
            for (qx, qy), L in src:
                if abs(qx - x) <= 1:
                    best = max(best, L - abs(qx - x) - abs(qy - y) * fall)
            # outskirts stay low: midrise at most
            L = min(SPILL_MAX, int(best - h32(seed, "sp", x + off, y)))
            if L >= 1 and h32(seed, "lot", x + off, y) < 0.75:
                out[(x, y)] = L
    return out


def plan(counts, seed="gnalab", off=0):
    """counts: list of weeks, each 7 day counts (None = future/no day)."""
    W = len(counts)
    data = {}
    for x, wk in enumerate(counts):
        for d, c in enumerate(wk):
            if c is not None:
                data[(x, DAY_ROW[d])] = c
    # rivers: the 3 longest runs of >= 3 weeks with nothing at all
    gaps = []
    act = [i for i, wk in enumerate(counts) if any(c for c in wk if c)]
    lo, hi = (act[0], act[-1]) if act else (0, -1)
    x = lo
    while x <= hi:
        if all(not c for c in counts[x]):
            x0 = x
            while x <= hi and all(not c for c in counts[x]):
                x += 1
            if x - x0 >= 3:
                gaps.append((x - x0, x0))
        else:
            x += 1
    water_cols = set()
    for n, x0 in sorted(gaps, reverse=True)[:3]:
        wdt = min(3, 1 + (n - 3) // 2)
        start = x0 + (n - wdt) // 2
        water_cols.update(range(start, start + wdt))
    total, busy, cap = year_stats(counts)
    lv = {t: level_of(c, busy, cap) for t, c in data.items()}
    # in a city the busiest stretches of weeks stand tallest: downtowns, not one even wall
    week = [sum(c or 0 for c in wk) for wk in counts]
    smooth3 = [sum(week[max(0, i - 1):i + 2]) for i in range(W)]
    order = sorted(smooth3)
    rank = [order.index(v) / max(1, W - 1) for v in smooth3]
    lv = {t: (L, 0.4 * tp + 0.6 * rank[t[0]]) if L >= 5 else (L, tp) for t, (L, tp) in lv.items()}
    b = {t: L for t, (L, _) in lv.items()}
    for t, L in spill(b, W, water_cols, seed, off).items():
        b[t], lv[t] = L, (L, 0.7 * h32(seed, "st", t[0] + off, t[1]))
    dv = {}
    for xx in range(W):
        for yy in range(H):
            best = 0
            near = False
            for (qx, qy), bq in b.items():
                dist = abs(qx - xx) + abs(qy - yy)
                if dist <= 2:
                    best = max(best, bq - dist)
                if bq >= 1 and dist <= 4:
                    near = True
            if best < 1 and near:
                best = 1
            dv[(xx, yy)] = best
    return data, b, dv, water_cols, lv


TIER = {1: "hamlet", 2: "village", 3: "town", 4: "city", 5: "city", 6: "metropolis"}


def best_streak(counts):
    """-> (length, the week columns it covers)."""
    flat = [(x, c) for x, wk in enumerate(counts) for c in wk if c is not None]
    best, run, span = 0, 0, None
    for i, (_, c) in enumerate(flat):
        run = run + 1 if c else 0
        if run > best:
            best, span = run, (i - run + 1, i)
    return best, ({flat[k][0] for k in range(span[0], span[1] + 1)} if span else set())


def moving_car(r, x0, x1, y, dirn, col, dur, begin):
    """A car driving from x0 to x1 (absolute weeks) along row y, fading in and out at the ends."""
    p = r.p
    lane = 0.26 if dirn > 0 else 0.56
    a, b = (x0, x1 - 0.3) if dirn > 0 else (x1 - 0.3, x0)
    keep, r.layers["obj"] = r.layers["obj"], []
    u, v = a, y + lane
    r.box(u, v, u + 0.3, v + 0.14, 0.02, 0.1, col)
    r.box(u + 0.08, v + 0.02, u + 0.22, v + 0.12, 0.1, 0.16, shade(col, 0.9))
    if r.th == "night":
        r.ell((u + (0.32 if dirn > 0 else -0.02), v + 0.07, 0.06), 0.03, 0.03, ACCENT, layer="obj")
    shapes, r.layers["obj"] = r.layers["obj"], keep
    (sx, sy), (ex, ey) = r.P(a, v), r.P(b, v)
    t = ' dur="%ss" begin="-%ss" repeatCount="indefinite"' % (r._f(dur), r._f(begin))
    r.layers["obj"].append(
        '<g class="car" opacity="0"><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.06;.94;1"%s/>'
        '<animateMotion path="M0 0L%s %s"%s/>%s</g>' % (t, r._f(ex - sx), r._f(ey - sy), t, "".join(shapes)))


def wild(r, X, y, seed, moist, edge):
    """Land no day reaches. A slow biome noise along the year picks moor, meadow, woodland or pine forest;
    moisture sets how dense it grows."""
    biome = vnoise(X, y, seed + "b", s=11)
    dense = 1 if edge else 1 + int(moist * 3)
    if biome < 0.3:
        heath(r, X, y)
        if h32(seed, "hp", X, y) < 0.2:
            tree(r, X + 0.3 + 0.4 * h32(seed, "hu", X, y), y + 0.5, "pine", 0.9, seed=(X, y))
    elif biome < 0.5:
        if moist > 0.6 and not edge:
            forest(r, X, y, "broadleaf", 2)
        else:
            meadow(r, X, y)
    elif biome < 0.75:
        forest(r, X, y, "broadleaf", min(3, dense))
    else:
        forest(r, X, y, "pine", 3 if not edge else 1)


def generate(theme, counts, off=0, seed="gnalab", T=21.5, ox=0.0, oy=0.0, recent_weeks=4):
    """counts: weeks of 7 day counts, Sunday first, None for days outside the year.
    off: the absolute week number of the first column, so noise moves with the year."""
    W = len(counts)
    data, b, dv, water_cols, lv = plan(counts, seed, off)
    r = R(theme, T, ox, oy, off)
    r.bounds = (W, H)
    p = r.p
    dist_of = lambda t: DISTRICT[min(6, dv.get(t, 0))]
    _, streak = best_streak(counts)

    # special days
    busiest = max(data, key=lambda t: (data[t], t[0])) if data else None
    active = sorted((t for t, c in data.items() if c), key=lambda t: (t[0], DAY_ROW.index(t[1])))
    first = active[0] if active else None
    last_col = W - 1
    today = None
    for d in range(6, -1, -1):
        if counts[last_col][d] is not None:
            today = (last_col, DAY_ROW[d])
            break
    build_site = None
    if today:
        cands = [t for t in active if t[0] == last_col and data[t] >= 3]
        build_site = today if today in cands else (cands[-1] if cands else None)

    # ── streets on the edges between week columns ────────
    streets = []
    for xe in range(1, W):
        L, Rr = xe - 1, xe
        if L in water_cols or Rr in water_cols:
            continue
        for side in (-1, 1):
            ys = range(ROAD_ROW - 1, -1, -1) if side < 0 else range(ROAD_ROW + 1, H)
            first_row = ROAD_ROW + side
            dl, dr = dv[(L, first_row)], dv[(Rr, first_row)]
            city = min(dl, dr) >= 5
            even = (xe + off) % 2 == 0
            ok = even if city else (even if side < 0 else not even)
            if not ok or max(dl, dr) < 3:
                continue
            rows = []
            for y in ys:
                if y < 2 or y > H - 3:
                    break
                # a street only runs while a building stands beside it
                if not any(b.get((c, y), 0) >= 1 and dist_of((c, y)) in ("town", "city") or b.get((c, y), 0) >= 2
                           for c in (L, Rr)):
                    break
                rows.append(y)
            for y in rows:
                y0, y1 = y, y + 1
                if y == ROAD_ROW + side:
                    y0, y1 = (y, ROAD_ROW + 0.5) if side < 0 else (ROAD_ROW + 0.5, y + 1)
                # stop at the middle of the last building's tile
                if y == rows[-1]:
                    if side < 0:
                        y0 = y + 0.35
                    else:
                        y1 = y + 0.65
                streets.append((xe, y0, y1, "street"))
    # farm tracks: a farmhouse day in the country gets a track from the road
    for (x, y), c in data.items():
        if b[(x, y)] == 2 and dist_of((x, y)) == "country" and x not in water_cols:
            xe = x + 1 if x + 1 < W else x
            if any(s[0] in (x, x + 1) for s in streets):
                continue
            y0, y1 = (y + 0.5, ROAD_ROW + 0.5) if y < ROAD_ROW else (ROAD_ROW + 0.5, y + 0.5)
            streets.append((xe, y0, y1, "track"))
    for xe, y0, y1, k in streets:
        edge_street(r, xe + off, y0, y1, k)

    # ── tiles, row by row, so cars on the road sit between the rows behind and in front ────────
    cars = 0
    for y in range(H):
        for x in range(W):
            X, t = x + off, (x, y)
            moist = vnoise(X, y, seed + "m")
            if x in water_cols:
                water(r, X, y)
                if y == ROAD_ROW:
                    road(r, X, y, "bridge", ("E", "W"))
                continue
            dist = dist_of(t)
            if y == ROAD_ROW:
                kind = "avenue" if x in streak else ("main" if dist in ("town", "city") else "country")
                under = p["pavement"] if dist in ("town", "city") else gcol(r, X, y)
                road(r, X, y, kind, ("E", "W"), under)
                if first and x == first[0]:
                    marker(r, X, y)
                continue
            bk = b.get(t, 0)
            lit = 0.75 if x >= W - recent_weeks else 0.2
            if t == build_site:
                construction(r, X, y, max(1.2, level_height(*lv[t]) if lv[t][0] else 1.2))
                continue
            if bk == 0:
                if dist == "city":
                    plaza(r, X, y)
                elif dist == "town":
                    park(r, X, y, seed=(X, y)) if h32(seed, "pk", X, y) < 0.35 else r.ground(X, y, p["garden"])
                elif dist == "country":
                    if moist > 0.7 and h32(seed, "cz", X, y) < 0.5:
                        forest(r, X, y, "broadleaf", 2)
                    else:
                        meadow(r, X, y)
                elif moist > 0.86:
                    water(r, X, y)
                else:
                    wild(r, X, y, seed, moist, any(dist_of(q) != "wild" for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))))
                continue
            L, tpos = lv[t]
            if t == busiest:
                tpos = 1.0
            h = level_height(L, tpos)
            roof = ["terracotta", "slate", "ochre"][int(h32(seed, "blk", X // 2, y < ROAD_ROW) * 3)]
            wall = int(h32(seed, "w", X, y) * 3)
            # a little play in where a building stands on its lot, so blocks don't line up exactly
            jx, jy, sh = ((h32(seed, k, X, y) - 0.5) * 0.12 for k in ("jx", "jy", "sh"))
            fp = (0.12 + jx + abs(sh), 0.14 + jy + abs(sh), 0.88 + jx - abs(sh), 0.86 + jy - abs(sh))
            if bk == 1:
                if dist == "country":
                    field(r, X, y, ["wheat", "greens", "plowed"][int(h32(seed, "crop", X // 3, y // 3) * 3)])
                else:
                    kiosk(r, X, y, lit, seed=(X, y), ground=p["pavement"] if dist == "city" else p["garden"])
            elif bk == 2:
                if dist == "city":
                    rowhouse(r, X, y, (roof, roof, roof), (h, h + 0.06, h), lit, seed=(X, y))
                elif dist == "town":
                    house(r, X, y, roof, "y", h * 0.55, seed=(X, y), lit=lit)
                else:
                    farmhouse(r, X, y, roof, seed=(X, y))
            elif bk == 3:
                if dist == "city":
                    midrise(r, X, y, h, lit, seed=(X, y), wall=wall, fp=fp)
                else:
                    rowhouse(r, X, y, (roof, roof), (h * 0.85, h * 0.85), lit, seed=(X, y))
            elif bk == 4:
                midrise(r, X, y, h, lit, seed=(X, y), wall=wall, fp=fp)
            elif t == busiest:
                tower(r, X, y, h, 0.55, seed=(X, y), steps=2 if bk == 6 else 1, wall=0, ground=p["plaza"], beacon=True)
            else:
                tower(r, X, y, h, lit, seed=(X, y), mast=bk == 6 and h32(seed, "m", X, y) < 0.4,
                      steps=2 if bk == 6 else 1, wall=min(wall, 1), jit=(jx, jy, abs(sh)))
        if y == ROAD_ROW:
            # traffic: on each stretch of town or city road, one car per 7 tiles, both ways
            x = 0
            while x < W:
                if x in water_cols or dist_of((x, ROAD_ROW)) not in ("town", "city"):
                    x += 1
                    continue
                x0 = x
                while x < W and x not in water_cols and dist_of((x, ROAD_ROW)) in ("town", "city"):
                    x += 1
                n = (x - x0) // 7 + (1 if x - x0 >= 3 else 0)
                for k in range(n):
                    dur = (x - x0) * 2.4
                    col = ACCENT if cars == 2 else p["car"][cars % 3]
                    moving_car(r, x0 + off, x + off, ROAD_ROW, 1 if k % 2 == 0 else -1, col, dur,
                               h32(seed, "cb", x0 + off, k) * dur)
                    cars += 1
    return r
