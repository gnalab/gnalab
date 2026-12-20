"""The 1280 × 570 frame: header, map, dates, motion."""
from .kit import ACCENT, PAL
from .rules import TIER, generate, year_stats

W, H = 1280, 570
OX, OY = 110, 248      # grid origin before centring
TOP, FOOT = 112, 522   # the map's room between the header and the dates
FONT = "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"
BUDGET_KB, BUDGET_SHAPES = 400, 6000


def css(p, theme, T=21.5):
    w0, w1 = p["water"]
    step = round(T * 0.07, 1)
    win = p["glass"] if theme == "day" else ACCENT
    return f"""
.w{{fill:none;stroke:{win};stroke-width:{round(T * 0.075, 1)};stroke-dasharray:{step} {step}}}
.o1{{stroke-dashoffset:{step}}}.o2{{stroke-dashoffset:{round(step * 2, 1)}}}
.sh{{fill:{p['shadow']};fill-opacity:.13}}
.wave{{animation:wave 9s ease-in-out infinite}}
@keyframes wave{{0%,100%{{fill:{w0}}}50%{{fill:{w1}}}}}
.lit{{animation:lit 11s steps(1) infinite}}
@keyframes lit{{0%{{opacity:1}}86%{{opacity:.15}}93%{{opacity:1}}}}
.beacon{{animation:beacon 2.4s steps(1) infinite}}
@keyframes beacon{{50%{{opacity:.2}}}}
.jib{{animation:jib 18s ease-in-out infinite alternate}}
@keyframes jib{{to{{transform:scaleX(-.7)}}}}
@media (prefers-reduced-motion:reduce){{.wave,.lit,.beacon,.jib{{animation:none}}.car{{display:none}}}}"""


def render(theme, counts, dates, off, seed):
    """-> (svg text, shape count). dates: the first and last day of the year."""
    p = PAL[theme]
    r = generate(theme, counts, off=off, seed=seed, ox=OX, oy=OY)
    body = r.body()
    xs, ys = [x for x, _ in r.pts], [y for _, y in r.pts]
    dx = round((W - max(xs) - min(xs)) / 2)
    # centred in its room; a tall city keeps clear of the header first, then of the dates
    dy = (TOP + FOOT - max(ys) - min(ys)) / 2
    dy = round(max(TOP - min(ys), min(dy, FOOT - max(ys))))
    total, _, cap = year_stats([[c or 0 for c in wk] for wk in counts])
    tier = TIER[cap] if total else "wilderness"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{total:,} contributions in the last year, drawn as a {tier}">
<style>{css(p, theme)}</style>
<rect width="{W}" height="{H}" rx="18" fill="{p['bg']}"/>
<g transform="translate({dx} {dy})">{body}</g>
<g font-family="{FONT}" fill="{p['text']}">
<text x="56" y="58" font-size="14" letter-spacing="4" fill="{p['muted']}">A YEAR, BUILT</text>
<text x="56" y="92" font-size="28" font-weight="700">{total:,} <tspan font-size="15" font-weight="400" fill="{p['muted']}">{n(total, "contribution")}</tspan></text>
<text x="{W - 56}" y="58" font-size="14" letter-spacing="4" text-anchor="end" fill="{p['muted']}">TIER</text>
<text x="{W - 56}" y="92" font-size="20" font-weight="700" text-anchor="end">{tier}</text>
<text x="56" y="{H - 30}" font-size="13" fill="{p['muted']}">{dates[0]}</text>
<text x="{W - 56}" y="{H - 30}" font-size="13" text-anchor="end" fill="{p['muted']}">{dates[1]}</text>
</g>
</svg>"""
    return svg, r.count


THEMES = {"dark": "night", "light": "day"}


def n(k, word):
    return word if k == 1 else word + "s"
