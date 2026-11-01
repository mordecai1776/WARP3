# Single Point of Truth

> **READ `CLAUDE.md` FIRST, THEN `BUILD_LOG.md`.**
> Any model or person working this project starts there. `CLAUDE.md` carries
> Andrew's corrections and the current protocol; `BUILD_LOG.md` is the running
> record of every change and why. `docs/WHITE_PAPER.md` is the ORIGINAL
> protocol and is now largely historical — see the warning in `CLAUDE.md §2`.

**Protocol version 9.** Run it with `RUN_SPOT.bat`. Nothing is downloaded.

## The question

Can one network, trained on a single generated figure against generated
negatives, become a **measure of difference** from that figure — rather than a
yes/no detector for it?

The dependent variable is whether response is *ordered* by how different
something looks, and how that ordering moves with training depth.

## What is trained

One figure's wireframe, floating at a random size, position, orientation,
colour and stroke width on a random void. The negatives are its closest
edge-count partner, a bare generated surface, and bare void, in an exact
balanced 20-sample cycle. Supervision is **per-pixel**: +1 on the stroke
footprint, −1 everywhere else.

Every positive enters its batch as **colour twins** — the same scene under two
stroke colours against one target — so colour invariance is a penalised term
rather than something the average might eventually reach.

The complexity ladder is six figures spanning one to five dimensions:

| figure | d | V | E |
|---|---:|---:|---:|
| segment | 1 | 2 | 1 |
| triangle | 2 | 3 | 3 |
| cube | 3 | 8 | 12 |
| octahedron | 3 | 6 | 12 |
| hypercube4 | 4 | 16 | 32 |
| hypercube5 | 5 | 32 | 80 |

Cube and octahedron are duals with matched edge count and matched total ink, so
"a line is here" cannot separate them — only arrangement can.

## The grid

`4 node widths × 6 figures × 4 seeds = 96 cells`, batch fixed at 1, every cell
to exactly 10,000 positive examples on the same twelve logarithmic rungs. Then
one node width is selected on memorization and specificity alone — **no ruler
result enters that choice** — and its six figures × four seeds continue to
100,000.

Alongside it runs the **angle arm**: nine figures crossing three families with
three rotation dimensions, four seeds each, at one node width, to the same
common depth. See `spot/solids.ANGLE_ARM`.

## What is measured

Every trained number is reported beside an untrained control of the same
architecture, because a fresh network does not sit at zero on any of them.

| measure | question | 0 means |
|---|---|---|
| **reform** | inside the figure's own extent, do the strokes outscore the holes? | the map knows only *where* the figure is |
| finds | can it point at the figure at all | indistinguishable from untrained |
| false alarm | does an unseen figure read like its own | it can tell them apart |
| shape ruler | does response fall with rendered shape distance, over 31 unseen shapes | all non-truth treated alike |
| angle ruler | does response fall with rendered angular distance | invariant / unordered |

`reform` is the end-state test: it asks whether the *picture* re-forms, not
whether its location is marked. Both its endpoints are proven on every row —
a location-only map must read exactly 0.00 and a perfect re-formation exactly
1.00.

## What v8 found

Session `20260727T115113`, 1,167 measurement rows, 96 cells to 10,000 positive
examples. The full analysis is `docs/FINDINGS_V8.md`; the short version:

- **The shape ruler is real, and pooling hid it.** Across 96 independent cells
  at 10,000 examples: coarse surface −0.050 (t −3.3), medium **+0.113**
  (t +5.9, 14/96 cells significant), fine **−0.103** (t −6.2) — and the pooled
  average of the three, −0.009 (t −1.0), which is what v8 reported. Both halves
  grow monotonically with depth. The ruler works on a coarse surface and
  inverts as the surface period approaches stroke width.
- **The score was largely a colour response.** Isolated field sensitivity at
  10,000 examples: colour 0.135, width 0.019, orientation 0.014, size 0.011,
  placement 0.005.
- **What was learned was mostly "stroke vs. not."** Own figure +0.81, *unseen*
  figure +0.35, surface −0.05, void −0.90.
- **Training's effect on specificity is ordered by dimension.** 1D and 2D got
  *worse* with depth; 4D and 5D improved substantially.
- **The angle ruler carries real signal**, rising with rotation-group dimension
  — with the octahedron reading backwards, which v9's angle arm exists to
  resolve.

v9 is built from those five results. Every change is traceable to one of them;
`BUILD_LOG.md` records which.

## Outputs

Run state lives on local disk (`%LOCALAPPDATA%\BEHEMOTH_EYE\SPOT\runs`), never
in this OneDrive tree — see `spot/paths.py` for the incident that moved it. The
readable report is mirrored back into `runs/`.

| path | what |
|---|---|
| `runs/REPORT.txt` | the rendered grids, rewritten after every cell |
| `runs/rung_report.jsonl` | one row per cell per rung, the full record |
| `<run>/deep/<cell>/metrics.jsonl` | that cell's trajectory |
| `<run>/deep/<cell>/models/step_*.pt` | every rung's snapshot, resumable |
| `<run>/deep/<cell>/masks/step_*.npz` | score and target maps per rung |
| `<run>/deep/deep_selection.json` | the frozen architecture choice and its rule |

## Figures

`spot/figures.py` writes the paper's plates to `figures/` as SVG after a run —
no new dependency, vector for print, and deterministic, so the same rows give a
byte-identical file and a plate cannot drift from its data.

## Dependencies

torch, numpy, and **Pillow**. Pillow arrived with the PHOTOS tab and is the
only one beyond the first two; verified present on this machine
(12.2.0, Python 3.11) on 2026-07-30. If it is ever missing:

```text
py -3.11 -m pip install pillow
``` It decodes the images in
`photos/` for the PHOTOS tab. Without it the run is unaffected and every
measurement still happens — the tab simply says so at startup and in the panel,
rather than going quietly empty.

## Tests

```text
py -3.11 -m pytest tests/ -q
```

`py_compile` and `import` do **not** catch a missing import.
`tests/test_no_undefined_names.py` is the tripwire that does.

Protocol version 9 refuses version 8 checkpoints: colour twins changed what a
positive is, so a v8 model has never received the gradient v9 trains on.
