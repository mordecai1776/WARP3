# WARP/projects/SINGLE_POINT_OF_TRUTH/docs/FINDINGS_V8.md
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/docs/FINDINGS_V8.md
#  Used by   : CLAUDE.md, README.md, BUILD_LOG.md (the v9 entry), and every
#              model that needs to know what was actually measured before
#              proposing a change to the experiment.
#  Uses      : runs/rung_report.jsonl (session 20260727T115113, 1,167 rows).
#  Description:
#    WHAT THE LAST FULL RUN MEASURED. Every number here is computed from the
#    session's own rows, not remembered. v9 is built from these five results
#    and each of its changes names the one that motivated it.
#
#    FINDING 1 WAS REPORTED BACKWARDS ON THE FIRST PASS — from the pooled
#    grade, which is the average of three surface bands whose signs differ.
#    That average is not a summary, and reading it as one is the same class of
#    mistake this project has now made three times. Corrected 2026-07-30.
#  User intention (Andrew 2026-07-30):
#    "look at the data it made and lets keep that and make the experiment
#    better form that data."
# ============================================================================

# Findings — protocol v8, session 20260727T115113

**What ran.** 1,167 measurement rows. 96 cells (4 node widths × 4 batch sizes ×
6 figures), every cell to exactly 10,000 positive examples across twelve
logarithmic rungs. Then six cells at n3/b1 continued; three reached 31,623
before the run was stopped on 2026-07-30. 54.0 hours of GPU time,
1,059,501 positive examples, 19,610 examples/hour.

---

## 1. The shape ruler is NOT null. Pooling destroyed it.

**This finding was initially reported the wrong way round, from the pooled
number, and the correction is the most important thing in this file.**

The pooled `grade` is the average of three surface bands. Across 96
independent cells at 10,000 positive examples — one row per cell, so rungs
cannot inflate the count:

| measure | mean | sd | t | cells p<0.05 (expect 5) |
|---|---:|---:|---:|---:|
| `grade_coarse` | −0.050 | 0.147 | −3.3 | 1 / 96 |
| `grade_medium` | **+0.113** | 0.188 | **+5.9** | **14 / 96** |
| `grade_fine` | **−0.103** | 0.164 | **−6.2** | 1 / 96 |
| `grade` pooled | −0.009 | 0.087 | −1.0 | 2 / 96 |

The model **orders by shape difference on a medium surface** and orders
**backwards on a fine one**. The pooled number averages a real +0.113 against
a real −0.103 and reports nothing.

**And both halves grow with depth** — which is the dependent variable this
whole study is about, and the pooled number said it was flat:

```
rung      coarse   medium    fine
147       -0.012   +0.029   -0.036
1,000     -0.025   +0.115   -0.079
3,162     -0.026   +0.120   -0.085
10,000    -0.050   +0.113   -0.103
```

Monotone in both directions, and the sign is consistent across all six
figures: medium positive in 6 of 6, fine negative in 5 of 6.

### The mechanism is legible from the run's own surface measurements

| band | cycles/tile | rendered period | vs a 2-4 px stroke |
|---|---:|---:|---|
| coarse | 5.9 | 34.0 px | ~11× the stroke |
| medium | 8.9 | 19.9 px | ~6.6× |
| fine | 22.2 | 9.4 px | ~3.1× |

The ruler works while the surface is much coarser than the strokes and inverts
as the surface period approaches stroke width — the texture starts reading as
strokes. The crossing sits between 19.9 px and 9.4 px.

### Why this was missed for the whole of v8

Two separate errors compounded. The headline was the pooled average, which is
destructive when its components have opposite signs. And the bands were
declared in *cycles per tile*, while the tile is the figure's sub-frame whose
size is redrawn every scene from the figure-scale field — so the **rendered
pixel period, the quantity the effect actually depends on, was never held
fixed**. The bands were bracketing a variable they did not control.

v9 replaces them with a swept axis in pixels and reports the crossing as a
number. See `spot/patterns.SURFACE_PERIODS_PX` and `grade.crossover`.

## 2. The score was largely a colour response.

Isolated field sensitivity — the spread of the score when ONE movement field is
redrawn and the other four are held by value, divided by the model's own range.
Mean over all 96 cells:

```
rung     colour   width  orientation   size  placement
147       0.473   0.039     0.031     0.034    0.019
1000      0.258   0.026     0.017     0.020    0.013
10000     0.135   0.019     0.014     0.011    0.005
```

Colour moved the score **7 to 27 times** more than any property of the shape,
at every depth. It fell steadily — the model was becoming colour-invariant on
its own — but it was still dominant at 10,000, and every shape field was
already near zero from the first rung.

A score dominated by colour has little shape content to order with, which is
consistent with the ruler being weak, scale-dependent and easily inverted by a
texture that resembles strokes. It is not, as first written here, an
explanation for the ruler being absent — the ruler is present.

---

## 3. What was learned is "stroke vs. not", not identity.

Mean zone scores at 10,000 examples, over all 96 cells:

```
its own figure    +0.811
an UNSEEN figure  +0.349
a bare surface    -0.050
bare void         -0.896
```

The separation from surface and from noise is emphatic. The separation from
*another wireframe* is weak — the unseen figure gets 43% of the response the
model's own figure gets. By the run's own threshold only 18 of 96 cells
"know their figure".

---

## 4. Training's effect on specificity is ordered by dimension — and it is
   NEGATIVE at the bottom of the ladder.

False-alarm ratio, untrained control against trained at 10,000 examples.
Benefit is (untrained − trained): positive means training helped.

| figure | d | untrained | trained | benefit |
|---|---:|---:|---:|---:|
| segment | 1 | +0.060 | +0.356 | **−0.296** |
| triangle | 2 | −0.032 | +0.197 | **−0.229** |
| cube | 3 | +0.377 | +0.328 | +0.050 |
| octahedron | 3 | +0.325 | +0.275 | +0.050 |
| hypercube4 | 4 | +0.657 | +0.219 | +0.438 |
| hypercube5 | 5 | +0.466 | +0.077 | +0.389 |

Monotone in dimension. For the segment and the triangle, **an untrained network
was more specific than a trained one** — training made them worse, converging
toward a generic stroke detector. For the 4D and 5D figures training bought a
large, real gain.

This is an orderly result and it is the opposite of the naive expectation.

---

## 5. The angle ruler carries real signal, and the octahedron reads backwards.

`angle_grade`, pooled over 192 measurements per figure, trained against its own
untrained control:

| figure | rotation group | trained | untrained | excess | t | fraction > 0 |
|---|---|---:|---:|---:|---:|---:|
| segment | SO(2) | −0.010 | +0.002 | −0.012 | −0.9 | 0.51 |
| triangle | SO(2) | +0.026 | +0.025 | +0.001 | +0.1 | 0.54 |
| cube | SO(3) | +0.056 | +0.024 | +0.032 | +2.3 | 0.56 |
| **octahedron** | SO(3) | **−0.176** | −0.026 | **−0.150** | **−8.9** | 0.23 |
| hypercube4 | SO(4) | +0.052 | −0.074 | +0.126 | +9.1 | 0.70 |
| hypercube5 | SO(5) | +0.236 | +0.010 | +0.226 | +14.4 | 0.82 |

Read down the column it looks like a law: ordering by rendered angular distance
strengthens with the rotation group's dimension. The untrained controls are all
near zero, so this is a training effect, not geometry leaking through.

**But cube and octahedron are duals** — same SO(3), 12 edges each, matched total
ink — and they sit 0.18 apart, wider than most of the 2D-to-5D span. A law in
the dimension cannot produce that.

Two caveats that v8 cannot resolve:

- Per cell the effect is not significant (`angle_grade_p` median 0.44, 6.8%
  under 0.05). It appears only on pooling.
- It is flat with depth, so whatever it is, it arrives early.

---

## Three design defects the data exposes

### A. There were no replicates. Every number above is n=1 per cell.

`_grid_order` enumerated the six FIGURES into a variable named `r`, and every
row wrote that figure index into a field named `replica`. `GRID_REPEATS` sat at
1. So 1,167 rows advertised a replicate axis while no cell was ever run twice.

This violates the project's own oldest standing rule — *"Never average away the
individual model. Several replicas, always averaged. One model is never a
result"* — and it is why the shape-ruler table swings ±0.2 between neighbouring
cells with no pattern. The run had never measured its own noise, so there was
no way to say whether the octahedron anomaly was structure or a seed.

### B. The batch axis bought nothing. It cost 4× the grid.

Means at 10,000 examples across all figures and node widths:

```
              b1      b2      b3      b4
finds      +0.469  +0.484  +0.484  +0.495
alarm      +0.223  +0.263  +0.231  +0.251
shape      -0.013  +0.007  -0.010  -0.023
angle      +0.036  +0.112  +0.088  +0.016
spread     +0.391  +0.392  +0.382  +0.372
```

Every span is inside one cell's seed noise. Depth is already counted in
positive examples, which removes the interesting part of batch size. The only
thing it bought was quieter loss (late-loss sd 0.369 at b1, 0.225 at b4), and
loss is not a result here.

Node width did little better: at 10,000 the angle grade moved
+0.124 / +0.020 / +0.044 / +0.063 over n1..n4 — a span smaller than the 0.376
between octahedron and hypercube5.

### C. `mem_finds_image` is saturated, and the map was never read.

`mem_finds_image_excess` reaches +0.43 at rung 147 and +0.49 at 10,000 — 68×
more data for 0.06. It is ceiling-bound and carries almost no information after
the first rung, yet it was the headline.

Meanwhile `spot/reform.py` — the "does the picture re-form in the mask" test
that `CLAUDE.md §2` calls mandatory — did not exist in the tree. It was lost in
the v8 rewrite. **The scalar ruler is null, but the map was never graded.**

---

## What v9 does about each of these

| v8 finding | v9 change |
|---|---|
| 1 — the ruler inverts with surface period, and the bands never held that period fixed | surface period becomes a swept axis in PIXELS (`patterns.SURFACE_PERIODS_PX`), and `grade.crossover` reports the inversion point as a number with a bracket |
| 1 — pooling destroyed the effect | the pooled grade is demoted to a diagnostic; the swept curve is the result |
| 2 — colour dominant, and a scalar carries no shape | `spot/reform.py` grades the MAP inside the figure's own extent, with proven 0.00 / 1.00 endpoints |
| 5 — the angle measurement cannot see its own target effect | angle bases 3 → 9 (21 → 63 points), halving a control spread of 0.186 that exceeded the 0.182 gap it tests; paid for by trimming the field study from 75 scenes to 30 |
| 2 — colour 7-27× every shape field | colour twins: each positive enters its batch twice, same target, different stroke colour |
| A — n=1 everywhere | the batch axis becomes a 4-seed replicate axis at identical cost; every reported number gets a spread |
| B — batch explained nothing | batch fixed at 1, retired as a named constant so the decision stays visible |
| 5 — angle signal, octahedron anomaly | the angle arm: 3 families × 3 rotation dimensions × 4 seeds, so dual-vs-dual is measured at d=3, 4 and 5 |

One defect found while restoring reform, and fixed: `zones.auc` did not average
ties, so a constant map returned an arbitrary rank rather than 0.5. It had
never been fed a constant, so it never bit — but reform's location-only control
is constant by construction and must read exactly 0.00. `grade.py` had already
been fixed for the identical defect, where a bouncer once scored +1.00.

---

## What this data does NOT say

- It does not say the premise holds. It says a real, depth-growing ordering
  exists on coarse surfaces and reverses on fine ones, measured through a
  scalar produced by a largely colour-driven map. The effect sizes are small
  (+0.113 against a cell sd of 0.188) and the surface period they depend on was
  never controlled. v9 controls it, reads the map as well as the scalar, and
  takes colour out — after which the same measurement means something
  different and has to be made again.
- It does not license reading the pooled grade from any earlier run. Wherever
  the components can have opposite signs, that average is not a summary.
- It does not say depth is irrelevant. It says depth up to 10^4.5 does not move
  the scalar ruler. The grokking literature puts the window near 10^5 and
  parity near 10^6 (Power et al., arXiv:2201.02177); v8 stopped short of both.
- It does not say node width does not matter — only that its effect is smaller
  than the seed noise the run never measured.
