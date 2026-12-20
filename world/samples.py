"""Sample years to check every change against: python -m world --samples <dir>."""
import datetime

from .kit import h32

START = datetime.date(2025, 12, 21)


def days(weeks):
    """Weeks of counts (None = no day) -> [(iso date, count)]."""
    out = []
    for w, wk in enumerate(weeks):
        for d, c in enumerate(wk):
            if c is not None:
                out.append(((START + datetime.timedelta(days=w * 7 + d)).isoformat(), c))
    return out


def year(rule, seed):
    """53 weeks ending on a Thursday; rule(w, d, rnd) -> (chance of activity, most commits)."""
    state = [seed]

    def rnd():
        state[0] = state[0] * 16807 % 2147483647
        return state[0] / 2147483647

    weeks = []
    for w in range(53):
        wk = []
        for d in range(7):
            if w == 52 and d > 4:
                wk.append(None)
                continue
            p, top = rule(w, d, rnd)
            wk.append(-(-rnd() * top // 1) if rnd() < p else 0)
        weeks.append([None if c is None else int(c) for c in wk])
    return weeks


def designer(fn):
    return [[fn(w, d) if (w, d) < (52, 5) else None for d in range(7)] for w in range(53)]


weekday = lambda d: 1 <= d <= 5


def town():
    """26 weeks: a slow start, two weeks off, a town that grows to a peak, an active last week."""
    lam = [0, 0, 0.4, 1.0, 1.6, 1.2, 2.0, 1.4, 1.0, 0, 0, 0, 2, 4, 6, 9, 13, 18, 22, 16, 12, 9, 7, 8, 10, 12]
    weeks = []
    for w, l in enumerate(lam):
        wk = []
        for d in range(7):
            pa = min(0.95, 0.3 + 0.08 * l) * (0.6 if d in (0, 6) else 1.0)
            if l == 0 or h32("town", "a", w, d) > pa:
                wk.append(0)
                continue
            wk.append(max(1, round(2 * l * (0.3 if d in (0, 6) else 1) * (0.4 + 1.3 * h32("town", "c", w, d)))))
        weeks.append(wk)
    weeks[18][3], weeks[17][2], weeks[16][4] = 74, 46, 38
    weeks[25] = weeks[25][:5] + [None, None]
    weeks[25][4] = 9
    return weeks


def grinder():
    g = designer(lambda w, d: (8 + int(h32("gr", w, d) ** 2 * 40)) if h32("gra", w, d) < 0.97 else 0)
    g[30][2] = 140
    return g


SAMPLES = {
    "one": ("One contribution", lambda: designer(lambda w, d: 1 if (w, d) == (20, 3) else 0)),
    "sparse": ("Sparse", lambda: designer(lambda w, d: (1 + int(h32("sp", w, d) * 4)) if h32("spa", w, d) < 0.09 else 0)),
    "steady": ("Steady, no big days", lambda: designer(
        lambda w, d: (2 + int(h32("st", w, d) * 6)) if d not in (0, 6) and h32("sta", w, d) < 0.85 else 0)),
    "grinder": ("Grinder", grinder),
    "town": ("Town, half a year", town),
    "weekends": ("Hobbyist: weekends", lambda: year(lambda w, d, r: (0.08 if weekday(d) else 0.8, 14), 12)),
    "bursts": ("Three sprints", lambda: year(
        lambda w, d, r: (0.95 if 6 < w < 10 or 22 < w < 27 or 40 < w < 43 else 0.05, 30), 13)),
    "newcomer": ("Newcomer", lambda: year(lambda w, d, r: (0 if w < 18 else min(0.9, (w - 18) / 30), 4 + max(0, w - 18) / 3), 15)),
    "break": ("Summer off", lambda: year(lambda w, d, r: (0 if 24 < w < 34 else 0.7 if weekday(d) else 0.3, 12), 16)),
    "surge": ("Late surge", lambda: year(lambda w, d, r: (0.9 if w > 44 else 0.35 if w > 30 else 0.12, 24 if w > 44 else 6), 7)),
}
