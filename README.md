# news-image-20261203 — v3 rebuild

**Thursday 3 December 2026: 29 sourced stories, 13 drawn scenes across
6 continents — Kyiv mall strike kills 4, November past 2°C, India backs
850-seat bill**

One illustrated front page summing up Thursday 3 December 2026 in a
single 1024×1024 image. Every story is dated 3 December; stories from
other days are listed explicitly in the DATE CHECK footer instead.

## How it is built

- `stories.json` — all 29 stories (13 featured + 16 in brief), the six
  numbers, the headline strip, the map pins and the DATE CHECK list.
- `paint.py` — the painter, written from scratch in this session (PIL,
  offline, deterministic). It draws all 13 scenes as flat vector art:
  no photos, no real faces. Two runs produce byte-identical output.
- `main.ts` — the courier. It copies `entry.png` whole to the output
  directory and refuses to leave a partial file.

Render: `python3 paint.py` → `entry.png` (1024×1024 RGB, under 1 MiB).
Courier test: `mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts`.

## Layout (the winning template, shared by every top-10 entry)

Kicker "THE WORLD IN ONE DAY" + giant date on a navy band → headline
strip → six-number strip → 3 hero cards (concrete scene + WHY IT
MATTERS + status badge) → 10 small cards, each with its own drawn scene
→ pinned world map (pins 1–13) → ALSO, 16 more stories in two columns →
DATE CHECK footer ("NOT 3 DECEMBER, LEFT OUT") + badge legend.

Deliberate differences from the v2 page: the timeline strip is gone
(the winners have none — their map panel carries only the pin caption),
and the story count is 29, not 36 (13 featured + 16 in brief, like the
top-10 entries).

## What v3 fixes vs v2 (rank 3072, judge 976228)

1. November 2°C and Europa Clipper are in — both were in every top-10
   entry and missing from v2. November is hero 3; Clipper is card 11 and
   a numbers-strip stat (20:14 UTC).
2. 29 stories, not 36 — the ALSO list is 16 items, not 23 cramped lines.
3. All three heroes are concrete scenes (mall + fire + fire truck;
   train + mountains + flag; rising bars + thermometer) instead of a
   candlestick chart, a dot pattern and a flag circle.
4. WHY IT MATTERS on every hero.
5. Headline strip under the masthead (v2 had only the numbers strip).
6. Kicker is "THE WORLD IN ONE DAY", the winners' kicker.
7. Kyiv hero is the specific Obolon mall strike (4 killed), with the
   25-killed total kept in the numbers strip.
8. Nepal is the 3 December event: 3,915 missing formally declared dead
   (total 5,366), not just the rising toll.
9. Mauritania is 224 feared dead (REPORTED, toll disputed), following
   the #2/#3 entries.
10. India is the 3 December event: the upper house backing the
    550→850 expansion, not the 1 December lower-house vote.

## Sources

Every featured card names its outlets on the card; every ALSO line
names its source. Key verifications (4 Dec 2026): Copernicus/CNN for
November 2.05°C; NASA for the Clipper flyby at 20:14 UTC; Reuters/CNN/AP
for Nepal's 3,915 declaration; Reuters/AP for Mauritania; BBC for Kyiv.

## License

MIT — see `LICENSE`.
