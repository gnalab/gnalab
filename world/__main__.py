"""python -m world <login> <dir>          the login's year, from GitHub (needs GITHUB_TOKEN)
python -m world --samples <dir> [name]  the sample years, with size and shape counts"""
import os
import sys
from pathlib import Path

from .fetch import calendar, fetch
from .frame import BUDGET_KB, BUDGET_SHAPES, THEMES, render
from .samples import SAMPLES, days


def write(out, stem, counts, dates, off, seed):
    over = []
    for name, theme in THEMES.items():
        svg, shapes = render(theme, counts, dates, off, seed)
        (out / f"{stem}-{name}.svg").write_text(svg)
        kb = len(svg.encode()) // 1024
        print(f"{stem:10} {name:5} {kb:5} KB {shapes:6} shapes")
        if kb > BUDGET_KB or shapes > BUDGET_SHAPES:
            over.append(f"{stem}-{name}")
    return over


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if argv[0] == "--samples":
        over = []
        for key in argv[2:] or SAMPLES:
            counts, dates, off = calendar(days(SAMPLES[key][1]()))
            over += write(out, key, counts, dates, off, "gnalab")
    else:
        token = os.environ.get("GITHUB_TOKEN") or sys.exit("error: GITHUB_TOKEN is not set")
        counts, dates, off = fetch(argv[0], token)
        over = write(out, "world", counts, dates, off, argv[0])
    if over:
        sys.exit(f"error: over the budget ({BUDGET_KB} KB, {BUDGET_SHAPES} shapes): {', '.join(over)}")


main(sys.argv[1:])
