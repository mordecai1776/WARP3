# The graded-negative arm — a DRAFT protocol, not part of the running study

> Status: **drafted 2026-08-01, not registered and not built.** Nothing in this
> file may be cited as a result. `docs/ANALYSIS_PLAN.md` governs the run that is
> live; this describes a *different experiment* that would need its own
> registration before a single model is trained.

## The observation that motivates it

`spot/scene.target_map` is:

```python
np.where(zones == LABEL, 1.0, -1.0)
```

Measured across a full 20-slot negative cycle for a cube:

```
POSITIVE cube                        target range  -1.0 .. +1.0
negative octahedron (the near twin)  target range  -1.0 .. -1.0
negative bare surface                target range  -1.0 .. -1.0
negative bare void                   target range  -1.0 .. -1.0
```

By this project's own rendered-distance ruler those negatives are **not**
equally far from the cube — octahedron 5.25, hypercube5 6.24, segment 10.68 —
and the loss calls all of them maximally wrong. The tanh head and the MSE toward
±1 push the same way: intermediate values are penalised.

**So the premise asks an ordering to emerge from an objective that actively
flattens it.** Nothing in training ever says the octahedron is nearer than
noise. That is not a defect — it is what makes the question interesting, and it
is the honest form of *does a measure of difference EMERGE*. But it means a flat
ruler is the objective's default rather than a surprise.

The live run's numbers divide exactly along that line (93 cells, rung 147):

```
what the objective trains
  reform above untrained            +0.789   t +34.0
  finds above untrained             +0.416   t +34.2
what the objective never trains
  specificity above untrained       -0.161   t  -1.8
  angle ruler above untrained       -0.044   t  -2.9
  solid separation above untrained  -0.050   t  -3.7
  shape-ruler trend                 +0.004   t  +0.1
```

At launch depth that says only that the loss is doing its job. It is written
down because of what it would mean at 100,000.

## The two questions, which are not the same

| | question | who answers it |
|---|---|---|
| **A** | Does an ordering EMERGE from a flat presence objective? | the live run |
| **B** | CAN an ordering be taught, if the objective supplies one? | this arm |

**B is the easier question and it is not a substitute for A.** If B succeeds it
shows the architecture is *capable* of carrying a graded response — which is
worth knowing precisely because it makes a null on A informative rather than
ambiguous. A null on A with a null on B says the network cannot represent the
ordering at all. A null on A with a success on B says it can, and the flat
objective is what prevented it. Those are different conclusions and the live run
alone cannot separate them.

## The change, in one paragraph

The positive target is unchanged: `+1` on the truth's stroke footprint. The
NEGATIVE target stops being a constant `-1` and becomes a function of how far
the rendered negative is from the truth:

```
target_on_negative_strokes = -1 + 2 * exp(-d / tau)
```

where `d` is the **rendered** distance already computed by `spot/grade.py` —
pixels, not vertex counts, for the reason that module documents — and `tau` sets
how quickly similarity decays. Background stays `-1` everywhere. At `d = 0` the
target is `+1` (it is the truth), and it falls smoothly toward `-1` as the
figure becomes unlike the truth. `tau` is the one new constant and it must be
declared before the run, not fitted.

## What must be held fixed, or this proves nothing

- **Identical everything else.** Same figures, same ladder, same augment grid,
  same seeds, same depth schedule, same `scene_version` semantics for the
  positives. One factor moves.
- **The paired control is the live protocol**, not a fresh baseline. The
  comparison is graded-negative vs flat-negative at matched depth and matched
  architecture, run in the same session.
- **`scene_version` and `augment_version` must bump.** This changes what a
  negative MEANS, and CLAUDE.md §3 requires it. A run that resumes flat-target
  weights under a graded target while reporting as if nothing changed is the
  failure that rule exists to prevent, and it has happened here once.
- **The rulers stay measured exactly as they are.** `grade`, `angle_grade`,
  `reform`, `smear`, and the ensemble's `owner_share` are unchanged code. If
  the measurement moves at the same time as the objective, neither result is
  attributable.

## The obvious way this is circular, and what to do about it

`grade` scores the model by rank correlation against rendered distance. If the
model is TRAINED on rendered distance, then a high `grade` says only that
training worked — it is a training-set metric wearing the name of a test.

**So the primary readout for this arm cannot be `grade` on the trained
distances.** It must be *held-out figures whose distances were never used as
targets*: train the graded target using only the negatives in the training
cycle, and read the ruler on the 31 unseen shapes as now. Generalisation of the
ordering, not its reproduction. This is the single most important design
constraint in this file and the arm is worthless without it.

A second, cleaner readout: **hold out a distance BAND.** Train with negatives
drawn from near and far, never middling, and test whether the response
interpolates through the gap. A network that has learned a metric fills the gap;
one that has memorised two target values does not.

## What would falsify it

- Ruler on unseen shapes stays at chance while training loss falls → the
  ordering was fitted to the training negatives and did not generalise. This
  arm's success condition is not met.
- The held-out distance band is not interpolated → the model learned two
  clusters, not a metric.
- `reform` degrades materially against the flat-target control → the graded
  target bought ordering by giving up the re-formation the project is aimed at,
  and the trade must be reported as a cost rather than buried.

## Cost

One node width, six figures, four seeds, to the common depth of 10,000 — the
same shape as the angle arm, `6 x 4 = 24` cells. It does NOT need the deep stage
to answer B; if the ordering is teachable it will be visible well before
100,000, and if it is not visible by then the deep stage is not the fix.

## Not started

No code has been written. `spot/scene.target_map` is untouched, and the live
run's objective is exactly as registered. Building this requires a new
`docs/ANALYSIS_PLAN` section fixed before the first cell trains, and the
decision about `tau` recorded before any result is seen.
