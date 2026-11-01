<!--
=============================================================================
 Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/docs/WHITE_PAPER.md
 Used by   : the paper. CLAUDE.md §0 points here for the reasoning.
 Uses      : docs/ANALYSIS_PLAN.md (what may be claimed), BUILD_LOG.md (why
             each thing is as it is), docs/FINDINGS_V8.md (the prior run),
             docs/GRADED_NEGATIVE_ARM.md (the drafted follow-up).
 Description:
   THE PROTOCOL ACTUALLY BEING RUN — rewritten 2026-08-01 for v9.

   The previous version described CIFAR photographs, a single frozen champion
   and a 64,800-point surrogate search. None of that is what this project
   does, and it had been stale long enough that CLAUDE.md warned models away
   from it — a paper that must be labelled a trap is worse than no paper. It
   is preserved whole at docs/_retired/WHITE_PAPER_v5.md.

   Everything below is checked against the code at config sha 382461409c35.

   RESULTS ARE DELIBERATELY ABSENT. The run is live. §6 states what each
   outcome would mean and nothing more.
 User intention (Andrew 2026-08-01): "is there anything more we can improve to
   include the paper."
=============================================================================
-->

# One image, one network, and whether detection becomes measurement

**Protocol v9.** Draft — the run is in progress and no results appear here.

**Principal investigator:** Andrew DeWayne
**Implementation:** `APEX/WARP/projects/SINGLE_POINT_OF_TRUTH`

## Abstract

A network trained per-pixel on a single generated figure against generated
negatives learns to find that figure within a few hundred examples. We ask a
different question: does it become a *measure of difference* from that figure —
is its response ordered by how unlike something looks — and does that ordering
strengthen with depth? We train one small network per figure across a six-step
complexity ladder spanning one to five dimensions, four widths and four seeds,
to a common depth of 10,000 positive examples, with a selected subset continuing
to 100,000. We report re-formation of the figure inside its own extent,
specificity against unseen figures, and two ordering measures — over rendered
shape distance and over rotation. The analysis plan was frozen before the first
cell trained. We also report three methodological failures found during this
work that we believe generalise beyond it.

## 1. The question

The premise is not detection. A per-pixel network reaches its figure quickly and
that fact is uninteresting. The question is whether *the same training* produces
a graded response — whether a cube-trained network responds to an octahedron more
than to a segment, and to a segment more than to noise, in an order matching how
different those things actually look.

As a dependent variable: **the correlation between response and rendered
distance, as a function of training depth, across ascending figure complexity and
network width.**

**The ideal end state is the picture re-forming in the mask.** A map marking only
*where* the figure is has not done this, and the measurement is built so that
such a map scores exactly zero (§4.1).

## 2. Why generated images, not photographs

Every scene is generated: wireframes from an explicit vertex/edge table, surfaces
at declared spatial frequencies, void from mixed noise families.

- **Random cannot be memorised.** The void is inexhaustible and will eventually
  present every local feature a natural image would, making it the *complete*
  negative rather than a weak contrast. This is what licenses training on one
  image.
- **Distance is defined in pixels, not labels.** "How different does this look"
  is measured on the rendered images, so the ordering under test is not a
  re-description of a taxonomy we chose.
- **Nothing is downloaded.** The study does not depend on a dataset server, on
  masks surviving re-encoding, or on which images happened to come back.

## 3. Method

### 3.1 What is trained

One figure's wireframe at random size, position, orientation, colour and stroke
width (2–4 px) on a random void, at 384 px. Supervision is **per-pixel**: `+1` on
the stroke footprint, `−1` everywhere else.

Negatives, in an exact balanced 20-slot cycle: the figure's closest edge-count
partner, bare surface at three period bands, and bare void.

Every positive enters as **colour twins** — the same scene under two stroke
colours against one target — on both the positive and negative side, so colour
invariance is a penalised term rather than something the average may eventually
reach, and so colour *count* cannot itself become a class cue.

The loss weights both sides by inverse frequency from each batch's real positive
fraction, plus an anti-collapse tension that never rides the class weights.

### 3.2 The complexity ladder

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

### 3.3 The grid

`4 widths × 6 figures × 4 seeds = 96 cells`, batch fixed at 1, every cell to
exactly 10,000 positive examples on the same logarithmic rungs. One width is then
selected on memorisation and specificity **alone** — no ordering result enters
that choice — and its six figures × four seeds continue to 100,000. Alongside runs
an angle arm: nine figures crossing three families with three rotation dimensions,
four seeds, one width.

Depth is counted in **positive examples**, not optimizer updates, so batch size
cannot buy data. The batch axis was retired on evidence: across 1,152 prior
measurements every headline moved less between batch 1 and 4 than within a single
cell's seed noise.

### 3.4 Replication

Four seeds per cell. Stated separately because the prior version did not have it:
v8 enumerated *figures* into a variable named `replica` and wrote that index into
a field of the same name while running each cell once, so 1,167 rows advertised a
replicate axis that did not exist and every published number was a single draw.
Every number reported here carries a spread **across seeds** — never across
rungs, which are one model measured repeatedly.

## 4. What is measured

Every trained number is reported beside an **untrained control of the same
architecture**, because a fresh network sits at neither zero nor one-half on any
of these measures.

### 4.1 Re-formation, and its two proven endpoints

`reform` is the AUC of stroke pixels against hole pixels *inside the figure's own
extent box*, rescaled so the null is 0. Both endpoints are asserted on **every
measured row**, on the same scenes, through the same function:

- a location-only map — constant inside the extent — must read exactly `0.00`
- a perfect re-formation must read exactly `1.00`

A registered variant allows a shift of up to two stroke widths and a size within
10%, because a picture re-formed two pixels left is still a picture that
re-formed. Exact and registered are both reported and neither replaces the other:
the exact number keeps the sign, the registered one keeps the picture.

### 4.2 Smear — the scale that reads it

`reform` between its endpoints proved **unreadable by eye**, and that cost a wrong
claim (§7.2). `smear` supplies the reading: the perfect map for the same scenes is
blurred by each radius on a ladder, read through the same function, and the row's
own `reform` is inverted against that ladder. The answer is *"this map scores what
a perfect wireframe scores when blurred by N pixels"*, reported in the figure's own
stroke widths. The same inversion is run through a continuous fidelity measure;
when the two disagree the map is incomplete rather than smeared, and the row says
so. The scale refuses to interpolate where the ladder is flat.

### 4.3 Ordering

- **Shape ruler** — does response fall with rendered shape distance across 31
  figures never met, at each of five swept surface periods (6.0 → 48.0 px)?
- **Angle ruler** — does response fall with rendered angular distance as the
  figure rotates away, by rotation-group dimension?
- **Specificity** — how far an unseen wireframe outranks the surface beneath it,
  relative to the model's own demonstrated range. The trained figure is not
  present in the test scene, so nothing there should score `+1`.

### 4.4 Combined models

The design trains one network per figure, so a further question exists that no
single cell can answer: **do the six maps differ at all?** All six are run on one
scene; we report their mean pairwise correlation and the fraction of a figure's
own strokes on which its own model outscores the other five, against a chance
level of 1/M. Ties are counted rather than broken. Reported across all four
replicate groups with a spread.

If the maps are near-identical, what was learned is "a line is here" and the
ordering half of the premise is answered early and negatively.

## 5. The analysis plan, frozen before the run

`docs/ANALYSIS_PLAN.md` binds; in summary:

- **One primary test**, named in advance with a predicted direction: the rank
  correlation between surface period and shape-ruler grade, at exactly 10,000
  examples. α = 0.05, no correction, because there is one.
- **Eight secondary tests** as a declared family under Benjamini–Hochberg at
  q = 0.05, fixed in code so it cannot be widened after seeing data.
- **Everything else exploratory**, reported in full, never called significant.
- **Minimum detectable effects** computed from v8's independent spreads. The
  ladder resolves 0.0275 on the shape ruler and 0.0168 on memorisation, but only
  **0.2440 on specificity** — that test is underpowered by design, and a null on
  it is uninformative rather than evidence of absence. Declared in advance.
- **Per-cell p-values are never quoted.** 132 cells × 5 measures is 660 per rung,
  ~33 under 0.05 by chance alone. v8 produced 44 "significant" cells out of
  1,152 — 3.8% against a null rate of 5%, *fewer than chance*.

## 6. What each outcome would mean

*No results are reported here; the run is live.*

- **Ordering emerges and strengthens with depth** → a per-pixel presence
  objective suffices for a graded representation of similarity.
- **Re-formation strengthens but ordering stays flat** → the sharper and, we
  think, more likely result: *a per-pixel presence objective produces
  re-formation without ordering.* This is a finding about the objective as much
  as the network, because **the objective contains no gradation** — every
  negative is taught an identical `−1` whether it is the near-twin octahedron
  (rendered distance 5.25 from the cube), a segment (10.68), or bare void. The
  premise asks an ordering to emerge from a loss that flattens it. The follow-up
  separating *does it emerge* from *can it be taught* is drafted in
  `docs/GRADED_NEGATIVE_ARM.md` and is deliberately not part of this run.
- **Neither** → the ladder and the controls still stand as a method for asking.

## 7. Three methodological failures, and the guards that now prevent them

Reported because each cost a wrong claim, each was invisible to the tests that
existed, and each generalises past this study.

### 7.1 The destructive average

The shape ruler was reported as null for an entire protocol version. Across 96
independent cells it read **+0.113 on a medium surface (t +5.9) and −0.103 on a
fine one (t −6.2)** — and the pooled average of the bands, −0.009, is what was
reported. The effect was real, sign-dependent, and destroyed by the mean.

*Guard:* where components can differ in sign, the mean is not a summary. Check
whether the parts disagree before reporting an aggregate.

### 7.2 The unlabelled middle

`reform` carried two proven endpoints — location-only `0.00`, perfect `1.00` —
asserted and passing on every row. It read `+0.77` and was reported as the picture
re-forming. Fed a *perfect wireframe deliberately blurred*, the same function
returns 0.831 at 3 px and 0.714 at 4 px against a stroke 2–4 px wide: the live
value corresponds to the figure smeared by about one stroke width — a glow along
the edges, not a re-formed picture.

**Two proven endpoints bracket a measurement. They do not partition it.** The
whole family of smeared maps lives between them with no declared reading, and a
bracketed number was read as though it were the top of the bracket. Nothing
caught it except a person looking at the mask and saying it did not match the
description he had been given.

*Guard:* before trusting a number between two endpoints, ask what *else* produces
that value — then build the scale that says which (§4.2).

### 7.3 The replicate axis that was not one

Described in §3.4: 1,167 rows named an axis that enumerated figures while each
cell ran once.

*Guard:* the replicate axis is a distinct field, written into every checkpoint,
and asserted by a test. It recurred once more during this work — the
combined-model reading shipped reading a single replicate group — which is why
the guard is a test and not a convention.

A fourth, smaller, in the same family: a rank statistic that did not average ties
returned an arbitrary order for a constant map. The identical error reappeared in
the combined-model attribution, where `argmax` would have handed every pixel of
six *identical* models to whichever figure was listed first, reporting a perfect
score for models that are indistinguishable.

## 8. Reproducibility

- The full configuration is a dataclass whose SHA-256 **is** the run's identity
  and names its directory; changing what a scene or a positive *means* bumps an
  explicit version field, so weights trained under different semantics cannot
  silently resume.
- All randomness comes from a counter-based RNG keyed by `(seed, counter,
  stream)` with a stable hash — never a global RNG, never Python's salted
  `hash()`, which is per-process and broke replay once.
- Every rung of every cell is saved, so a measurement invented later can be
  applied to training that already happened; the smear scale was applied
  retrospectively to rows recorded before it existed.
- The compute device is verified by executing a real matrix multiply and reading
  the result back, not by asking whether a driver is present.
- Dependencies are torch, numpy and Pillow. Figures are generated as SVG from the
  run's own rows by `spot/figures.py`, deterministically — the same rows produce a
  byte-identical file — so a plate cannot drift from the data it claims to show.

## 9. Limitations

- One image per network is the design, not an approximation of a larger dataset;
  nothing here speaks to multi-class training.
- Figures are wireframes on synthetic backgrounds. The models are shown real
  photographs during training and their maps displayed, but a photograph has no
  target mask, so nothing from it is scored and none of it is a result.
- Specificity is underpowered (§5) and will not resolve small effects.
- The combined-model reading was not pre-registered, and its rows are not
  independent of the cell rows they are built from.
- Depth reaches 100,000 positive examples on a selected subset. The grokking
  literature places parity near 10⁶ (Power et al., arXiv:2201.02177); every rung
  is retained so that extension can begin from saved models rather than
  retraining.

## 10. Prior versions

The v8 run and what it measured: `docs/FINDINGS_V8.md`. Every v9 change traces to
a specific v8 result, and `BUILD_LOG.md` records which. The v5 protocol — a
different study, kept whole — is `docs/_retired/WHITE_PAPER_v5.md`.
