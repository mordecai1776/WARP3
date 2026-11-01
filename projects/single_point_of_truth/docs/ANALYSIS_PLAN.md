# WARP/projects/SINGLE_POINT_OF_TRUTH/docs/ANALYSIS_PLAN.md
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/docs/ANALYSIS_PLAN.md
#  Used by   : spot/analysis.py implements it; report.py prints its verdict;
#              CLAUDE.md points every model here before claiming a result.
#  Uses      : docs/FINDINGS_V8.md (what motivated each hypothesis).
#  Description:
#    WHAT MAY BE CLAIMED, DECIDED BEFORE THE RUN STARTS.
#  User intention (Andrew 2026-07-30): "Then resolve the two things," and then
#    "Well fix the new two things" — the primary was rebuilt from an endpoint
#    comparison into a trend at a stated depth after the endpoint form was
#    shown to pass on a pure-noise fine end at t = +10.2.
# ============================================================================

# Analysis plan — protocol v9

> **AMENDED 2026-08-02 — scene_version 11.** Figure size now spans 1 px to the
> whole canvas drawn LOG-UNIFORMLY, and the figure's centre may land on any
> pixel so it can be clipped by the frame. That changes what a POSITIVE IS, so
> the sha moved (382461409c35 -> ec14b08225ab) and rows from before are archived
> under `runs/v9_scale025_075_evidence/`, NOT pooled with what follows.
>
> **THE PRIMARY AND SECONDARY TESTS ARE UNCHANGED IN FORM**, and their MDEs
> below were computed from v8 and still apply — but they are now read on a
> DIFFERENT training distribution, so the v8-derived effect sizes are guidance
> rather than prediction. The measurement PROBES deliberately do not follow
> training down: they stay in a declared band (cfg.probe_size_min_scale to
> probe_size_max_scale, 0.25-0.75) and wholly inside the frame, because reform
> reads a map against the figure's own extent and the registration search
> re-renders it at other scales — both assume the whole figure is present.
> Measured: 50% of training scenes now contain a figure under 24 px and 52 of
> 200 reach a border, while 9 of 9 probe scenes remain readable.
>
> **WHAT THIS BUYS AND WHAT IT COSTS.** It closes a gap between the registered
> range and the data: `geometry_of` clamped `side = max(24, ...)`, so the old
> range's bottom half never existed. It also means the training distribution and
> the measurement distribution now differ ON PURPOSE, and that must be stated
> wherever a result is reported.

**Frozen 2026-07-30, before the first v9 cell was trained.** Changing anything
below after the run has started does not refine this analysis; it makes a
different one, and `BUILD_LOG.md` must say so.

## Why this document exists

v9 measures 132 cells against five headline numbers at twelve depths. That is
**660 per-cell p-values per rung**, and the report redraws after every cell.
Under a complete null, ~33 of them sit under p = 0.05 every single time.
Anyone scanning that grid for the largest number will find one, and it will
look exactly like a result.

This is not a hypothetical. v8's shape ruler produced **44 cells under p = 0.05
out of 1,152**. Read cell by cell: "44 models learned to grade by shape." Read
correctly: 3.8% against a null rate of 5% — *fewer than chance*. That same grid
did contain a real effect, and it was found by aggregating across cells, not by
finding the best one.

So: aggregate first, correct for multiplicity, never quote a cell.

## The unit of analysis is the CELL

A cell is (arm, figure, node width, seed) — one trained model. It contributes
twelve rows, one per rung, and those twelve are **the same model measured
repeatedly**. They are not twelve observations.

Every inferential number below uses **one value per cell**. Pooling rungs
instead inflates n twelve-fold and every t with it; on a synthetic check where
the true per-cell effect was identical, pooling three rungs moved t from +2.73
to +4.89.

Which rung that value comes from differs by tier, and deliberately. The
**primary** takes exactly the common depth, because a test whose effect grows
with depth cannot average cells measured at different depths. The **secondary**
family takes each cell's deepest rung, because those tests ask whether an
effect exists at all rather than how it scales.

## PRIMARY — one test, stated in advance

> **Does the shape ruler's ordering depend on the surface period?**
>
> Per cell, the **rank correlation between rendered surface period and grade
> across the whole swept curve** (5 rungs, 6.0 → 48.0 px). One-sample against
> zero over ladder cells, **at exactly 10,000 positive examples**.
>
> **Predicted direction: positive.** The ruler orders by shape on a coarse
> surface and weakens or inverts as the surface period approaches stroke width.
>
> α = 0.05, two-sided. **No multiplicity correction, because there is exactly
> one primary test and it was named before the run.**

### A trend, not two endpoints

The first draft of this plan compared only the ends — grade at 48 px minus
grade at 6 px, paired within cell. That test **passes whenever the coarse end
is positive and the fine end is anything smaller, including pure noise.**
Simulated with a real ruler at the coarse end and nothing at all at the fine
end, it returned t = +10.2 and read SUPPORTED.

But "the figure is unreadable at 6 px" and "the ruler inverts at 6 px" are
different claims, and only the second is the hypothesis. At 6 px the surface
period is roughly twice a 3 px stroke, so unreadability is a live possibility
rather than a quibble. A rank correlation over five rungs cannot be
manufactured from one noisy end: noise carries no *ordering*, so the trend has
to be carried by the middle rungs too.

### At a stated depth, not "the deepest each cell reached"

Once the deep stage begins, 24 ladder cells sit at 100,000 examples while 72
remain at 10,000. v8 showed this effect **grows with depth**, so "deepest"
would average two different quantities and report the result as one. The
primary is evaluated at the common depth, where all cells are exactly
comparable. Whether the trend *strengthens* with depth is a separate declared
secondary.

### Why this is the primary

It is the only hypothesis v9 inherited with a direction attached and an effect
size already estimated from independent data. Re-tested on the v8 rows under
these rules — one row per cell, 96 cells — the endpoint form gives mean
+0.2165, sd 0.2556, **t = +8.30**.

**What would falsify it:** a mean at or below zero, or p above 0.05. Either
outcome means the v8 band split was an artefact of the uncontrolled rendered
period, which is itself a real and reportable finding about v8.

### What the primary does NOT claim

It tests *dependence* on surface period. Whether the ruler actually runs
**backwards** at the fine end is a stronger, separate claim, and it is in the
secondary family under its own name. Read it beside
`grade_p<finest>_contrast`, the mean response gap between a figure's strokes
and the surface beneath them at that period: **a grade of zero because the
figure was invisible is not a grade of zero**, and that column is what tells
the two apart.

## SECONDARY — a declared family, Benjamini-Hochberg at q = 0.05

Eight tests, each a one-sample aggregate over cells, all corrected together:

| # | test | field | arm |
|---|---|---|---|
| 0 | **ruler inverts at the finest surface** | `grade_p6_0` below zero | ladder |
| 1 | reform above untrained | `reform_excess` | ladder |
| 2 | reform registered above untrained | `reform_registered_excess` | ladder |
| 3 | angle ruler above untrained | `angle_grade_excess` | ladder |
| 4 | specificity above untrained | `test_false_alarm_ratio_excess` | ladder |
| 5 | angle ruler, arm | `angle_grade_excess` | angle |
| 6 | reform, arm | `reform_excess` | angle |
| 7 | trend strengthens from 10,000 to 100,000 | grade trend, paired within cell | ladder |

The family is fixed in `spot.analysis.SECONDARY_FAMILY` so it cannot be widened
after seeing the data.

**Benjamini-Hochberg rather than Bonferroni**, deliberately. These tests are
positively correlated — same cells, same rungs, related measures — and
Bonferroni would be so conservative that a real effect the size of v8's
dimension ordering could not survive it. BH controls the expected *proportion*
of false discoveries, which is the honest quantity when the purpose is deciding
what to look at next. The implementation reproduces the worked example from
Benjamini & Hochberg (1995) exactly, and holds the family-wise false-discovery
rate at 5.2% over 2,000 simulated pure-null families.

## WHAT THIS DESIGN COULD DETECT — minimum detectable effect

Added 2026-08-01, computed from **v8's spreads, not v9's**. v8 is an
independent run, so sizing v9 with its variance is not peeking at v9's results.
One value per cell at its deepest rung, 97 v8 cells; α = 0.05 two-sided, power
0.80, so MDE = 2.8016 · sd / √n.

| field | v8 sd | MDE at n = 96 (ladder) | MDE at n = 24 (arm) |
|---|---:|---:|---:|
| `grade` | 0.0875 | **0.0250** | 0.0501 |
| `grade_excess` | 0.0963 | **0.0275** | 0.0551 |
| `angle_grade_excess` | 0.2454 | **0.0702** | 0.1404 |
| `test_false_alarm_ratio_excess` | 0.8534 | **0.2440** | 0.4880 |
| `mem_finds_image_excess` | 0.0587 | **0.0168** | 0.0336 |

`reform_excess` has no entry because `reform` did not exist in v8. Its power is
unknown in advance and must not be asserted.

### What this says, plainly

- **The shape ruler is comfortably powered.** v8's real per-band effects were
  +0.113 (medium) and −0.103 (fine); the ladder resolves 0.0275. Both are ~4×
  the MDE, which is why the primary is the test it is.
- **The angle ruler is adequately powered on the ladder and marginal on the
  arm.** 0.0702 against 0.1404 — the arm can only see an effect twice the size
  the ladder can. That is the price of nine figures at one node width and it
  was accepted knowingly.
- **SPECIFICITY IS UNDERPOWERED, AND THIS IS THE ONE TO DECLARE.**
  `test_false_alarm_ratio_excess` carries sd 0.853, so the smallest resolvable
  mean shift is 0.244. The value observed early in v9 is −0.166 — **smaller
  than the MDE**, meaning that number cannot be resolved from zero by this
  design no matter how the run finishes. A null there is *uninformative*, not
  evidence of absence, and it must be reported as such rather than as "no
  effect". The ratio is noisy because it is a ratio of two small quantities;
  fixing that needs a different estimator, not more cells.

Stating this before the results exist is the point. Reading a null on
specificity afterwards as though it were a finding is exactly the mistake this
plan exists to prevent.

## EXPLORATORY — everything else

Reported in full, never called significant. This includes:

- every per-cell p-value in every grid;
- the shape of the swept grade curve beyond the single ordering statistic the
  primary reduces it to;
- `grade_crossover_px` — a **descriptive** estimate of where the ruler inverts,
  with its bracketing rungs and crossing count. It has no test attached: it is
  the number the experiment exists to produce, not a hypothesis about it;
- **the PHOTOS tab** — real photographs run through each cell's map at every
  measured rung, beside an untrained control. A photograph has no target mask,
  so there is no AUC, no excess and no p-value, and nothing from it reaches a
  row, a report or any test. It is a look. It is also the most persuasive thing
  in the window and the only thing in it with no ground truth, which is exactly
  why it is named here rather than left to judgement;
- `grade_p<period>_contrast` — whether the figure was readable at all at each
  swept period. A diagnostic, not a test, but the primary and the inversion
  test are both uninterpretable without looking at it;
- the family × dimension structure of the angle arm;
- `reform_shift_px` and `reform_scale`;
- **`smear_px` / `smear_stroke_widths`** — how blurred the re-formation is,
  from `spot/smear.py`. It is a **monotone re-expression of `reform`** and
  carries no information `reform` does not already carry, so it cannot be
  significant and is not in the secondary family. It exists because `reform`
  +0.77 was read as a re-formed picture for 185 rows when it was the wireframe
  smeared by about one stroke width, and "+0.77" is unreadable by eye while
  "1.3 stroke widths" is not. Added AFTER this plan was frozen, and it is
  listed here rather than quietly used because a scale added mid-run is exactly
  the kind of thing that becomes a claim by accident;
- **the COMBINED-MODEL reading** — `spot/ensemble.py`, one row per rung in
  `runs/ensemble.jsonl`: `ensemble_agreement`, `ensemble_owner_share` against
  its own chance level, and the joint map's smear beside a single model's. It
  is a genuinely new question rather than a re-expression, but it was NOT
  pre-registered, it has no stated effect size and no correction, and the
  ensemble rows are not independent of the cell rows they are built from. It is
  a look with controls, and it is the design of the next experiment, not a
  result of this one.

  It IS now replicated: every complete seed group is read and the headline
  carries `_sd` across seeds, with each replicate's own value in `per_seed`.
  That removes the n=1 defect it shipped with — it does NOT promote it out of
  exploratory, because being correctly measured and being pre-registered are
  different things;
- **`smear_registered_*`** — the same scale applied to `reform_registered`, on
  the same ladder. Exploratory for exactly the reason `smear_*` is: a monotone
  re-expression of a number already in the plan;
- every comparison between figures, node widths or depths not listed above.

An exploratory result is a reason to design the next experiment. It is not a
finding, and the next run's plan is where it can become one.

## Stopping and peeking

The depth ladder is fixed in `spot/deep.py` before launch. **The run does not
stop early because a result looks good**, and the primary is evaluated once,
at the end of the equal stage and again at the end of the deep stage — the
report renders the analysis block continuously so the run can be monitored, but
a mid-run reading is not a decision point and no result is claimed from one.

Every cell is checkpointed at every rung, so extending depth later is always
available and is always a *new* pre-registered question, not a continuation of
this one.

## Controls that must hold, or nothing above is readable

These are asserted on every measured row, not once in a test suite. If any
fails, the run is broken and its numbers are void:

| control | must read |
|---|---|
| `control_location_only_reform` | exactly 0.00 |
| `control_reformed_reform` | exactly 1.00 |
| `control_location_only_reform_registered` | exactly 0.00 |
| `control_reformed_reform_registered` | exactly 1.00 |
| `control_specific_false_alarm_ratio` | exactly 0 |
| `control_edge_false_alarm_ratio` | exactly 1 |

The registered reform floor is the load-bearing one. Registration takes a
maximum over a search, which is precisely the shape of an operation that
manufactures a positive from noise. A location-only map carries no information
about the figure whatsoever; if it ever comes back above 0.00 after that
maximum, the search is inventing structure and every registered number in the
run is void.
