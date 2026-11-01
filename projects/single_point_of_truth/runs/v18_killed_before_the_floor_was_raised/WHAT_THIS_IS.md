# The run Andrew killed on 2026-08-02, ~20 minutes in

scene_version 18, config sha b3c9aee4004c, curve v4.
Session 20260802T170948-3538. Killed during pass 1 of 18, 404 cells.

## Why it was killed

The smallest size each figure trained at was its distinctness floor at
DISTINCT_FLOOR = 0.50 — the point where a rival figure accounts for exactly
half its fine structure, which is the MOST AMBIGUOUS size it has rather than
the smallest unambiguous one.

Rendered and looked at, the segment's floor was 4 px: four pixels of ink,
below `reform.MIN_PIXELS = 32`, so it was training on scenes no probe could
ever score. It had passed the distinctness test only because at 4 px every
other figure is a dense blob and a segment is three sparse pixels — it was
distinguished by HOW MUCH INK THERE IS, which is the shortcut this project
has fought since the ink-matching days.

## What changed for scene_version 19

- DISTINCT_FLOOR 0.50 -> 0.65 (no rival accounts for more than about a third)
- a second gate: the figure must carry >= reform.MIN_PIXELS of ink

Floors rise across the whole roster, 1.6x to 2.5x; the segment goes 4 -> 14 px.
0.75 was measured and rejected: cell24 would need 399 px and hypercube6 414 px
against a 384 px canvas, leaving both with no trainable band at all.

Nothing here is comparable to anything after it.
