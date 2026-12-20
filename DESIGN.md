# Year world: design guide (v2)

The contribution year drawn as a small isometric world. One day is one tile. How much a day did
decides how much stands on its tile; the days around it decide what it looks like. Noise only
picks colours and variants inside a rule, never which rule applies.

This version replaces v1. The look (kit, palette, rules, example) is on the design canvas, which
is the visual reference. `tokens.json` holds the palette. `reference/` holds a Python
implementation of everything below (`gen.py` the rules, `world.py` the pieces); port it to the
generator rather than reading the canvas by eye.

## 1. Principles

1. **Readable.** Someone who knows the year finds it in the map: the seven day rows are the
   GitHub grid, busy days are built up, breaks are rivers, the busiest day carries the beacon.
2. **Coherent.** No tower in a field: a tile's style follows its neighbourhood (section 5).
3. **Normalised halfway.** A dead year never grows a skyscraper; a steady year of small days never
   looks empty (section 3).
4. **Simple.** A couple of defined tiles per level. Variety comes from colour (ground tones, roofs,
   walls), not from extra detail.
5. **Stable.** Same data, same picture. Seed is the login; noise is sampled at the absolute week
   number, so terrain moves with the year instead of reshuffling. No `Math.random`.

## 2. The grid

53 columns (weeks, oldest left) × 18 rows.

| Rows | Holds |
|---|---|
| 0–4 | back country: no data, grows from the days next to it |
| 5, 6, 7 | Sunday, Monday, Tuesday |
| 8 | the main road (the timeline) |
| 9, 10, 11, 12 | Wednesday, Thursday, Friday, Saturday |
| 13–17 | front country: no data |

Camera, tile size, frame and shading are unchanged from the handoff: elevation 28°, turned 14°,
tile 21.5 px, faces top 1.0 / front 0.8 / side 0.62.

## 3. Contributions → level (0–6)

```
busy    = 95th percentile of the year's active days (at least 1)
rel     = log(1 + count) / log(1 + busy)
abs     = log(1 + count) / log(1 + 40)          # BIG_DAY = 40
score   = ((rel + abs) / 2) ^ 1.3               # SPREAD = 1.3
ceiling = by year total: <30 → 1, <150 → 2, <600 → 3, <1500 → 4, <4000 → 5, else 6
level   = clamp(ceil(score × ceiling), 1, ceiling)   for count > 0; 0 for count = 0
t       = clamp(score × ceiling − (level − 1), 0, 1)  # position inside the level
height  = lo + (hi − lo) × t
```

| Level | Height (tiles) |
|---|---|
| 0 | flat |
| 1 | flat, or 0.3 |
| 2 | 0.5–0.65 |
| 3 | 0.8–1.2 |
| 4 | 1.4–2.4 |
| 5 | 2.6–4.8 |
| 6 | 5–10 |

Checked on four years: 1 contribution → one field; 62 (sparse) → levels 1–2; 1,038 steady, no big
days → levels 2–3; 7,623 (grinder) → levels 3–6. **Open:** `BIG_DAY`, `SPREAD` and the ceiling
thresholds should be checked against a few real profiles.

## 4. Level → tile

| Level | Wild | Country | Town | City |
|---|---|---|---|---|
| 0 | biome (slow noise along the year): moor with lone pines, meadow with copses, broadleaf woodland, pine forest; density and lakes (moisture > 0.86) by moisture | grass (a small copse where it's wet) | lawn, park (1 in 3) | plaza |
| 1 | — | field (wheat, greens, plowed; crop per 3×3 patch) | shed | shop |
| 2 | — | farmhouse | house (roof per block) | rowhouse |
| 3 | — | — | tall rowhouse | block |
| 4 | — | — | midrise | midrise |
| 5 | — | — | — | tower, one setback |
| 6 | — | — | — | tower, two setbacks, sometimes a mast |

A dash can't happen: level 3+ always makes its own tile a town at least, level 5+ a city.
Fields are plain colour (no furrows). No hedges, plots, awnings, barns or roof units.

## 5. Neighbourhood

Every day spreads an influence: its level, minus 1 per tile of distance (Manhattan), out to 2
tiles. Every tile, day or not, takes the highest influence that reaches it:
**5–6 city, 3–4 town, 1–2 country.** Within 4 tiles of any active day it is at least country;
beyond that it is wild. The style changes, never the height. Wild land thins to a single tree where
it meets country.

**Outskirts.** Towns and cities grow past the day rows. Each day of level 3+ reaches the country
rows in its own and the neighbouring weeks: its level minus the distance, with the row distance
weighted 1.4–2.6 per week (slow noise). Fields and farms don't spread. A quarter of the lots stay empty.
Spilled buildings are midrise at most (level 4).

**Skyline.** Within levels 5–6 the height also follows how busy the week was (three-week sum, ranked
over the year): `t = 0.4 × t + 0.6 × rank`. The busiest stretches stand as downtowns. Heights stay
inside the level's range.

**Lots.** Towers and midrises shift up to ±0.06 tile on their lot and shrink up to 0.06 a side, so
blocks don't line up exactly.

## 6. Roads and water

1. **Rivers.** The three longest runs of 3+ weeks with nothing, between the first and last active
   week, become rivers across all 18 rows: 1 wide for 3–4 weeks, 2 for 5–6, 3 for 7 or more,
   centred in the gap. Water is one plain colour in
   two close tones (picked by smooth noise), no lines, no banks. Blue is used nowhere else.
2. **Main road.** Row 8, the whole year. Paved with pavements where the road tile is town or city,
   a narrow country road elsewhere, the avenue (wider, street lights) on the best streak, a bridge
   over water.
3. **Side streets** run on the edges between week columns, never on a tile. Above the road on even
   edges, below on odd, so they meet it as T-junctions; both sides only where both flanking tiles
   are city. A street runs outward only while a building stands beside it and ends halfway along the
   last one. Never within 2 rows of the map edge.
4. **Farm tracks.** In the country, a dirt track from the main road to each farmhouse, on the edge
   beside it. No other side roads in the country or the wild.

## 7. Special days

| Day | Drawn as |
|---|---|
| Busiest day | its building at the top of its level, with the beacon (blinks at night) |
| First active day | a milestone on the road verge in its week |
| Today | scaffolding and a turning crane, up to today's height so far (if today has under 3, the latest day this week that has 3+) |

## 8. Themes and motion

- **Night (dark):** buildings are dark masses; the warm accent `#E8B36A` is light only: lit windows
  (about 1 floor in 5, 3 in 4 in the last four weeks), street lights on the avenue, the beacon,
  headlights, one warm car.
- **Day (light):** no lights; windows are a cool grey; short shadows to the lower right
  (Ink at 13% opacity, clipped to the map).
- **Windows** are one dashed line per floor on the front face.
- **Motion**, all slow and stopped under `prefers-reduced-motion`: traffic on town and city roads,
  window flicker (night), water tones drifting, the crane turning, the beacon blinking.

## 9. Budget

At most ~400 KB and ~6,000 shapes per SVG. The 26-week example is ~2,300 shapes and ~230 KB,
so a full year needs care. Merge runs of same-colour ground into one polygon, and draw a street run
as one rectangle.

## 10. Still open

- **Labels.** The header (`A YEAR, BUILT`, total, active days, best streak, tier name) and the
  dates under the map keep the current monospace treatment. Proposed: the tier name comes from the
  ceiling (1 hamlet, 2 village, 3 town, 4–5 city, 6 metropolis).
- **Frame edge.** With the fixed origin (90, 200), the grid's bottom-left corner lands about 4 px
  outside the frame. Moving the origin about 20 px right fixes it.
- **Ruins.** Whether a town that is no longer active should decay (v1's open question) is not
  decided; v2 draws each day as it was.
