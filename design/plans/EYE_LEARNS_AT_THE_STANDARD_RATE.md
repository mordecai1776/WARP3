# The Eye learns at the rate of the current standard

Written 2026-11-05 (Claude, asked by Andrew).

## His words

2026-11-05 00:26: "we need to make sure that the eye learns at the rate of the current standard with cavoites for the
difference of design. if it is now we need to figure out why and correct. That needs to be built into the warp as
well as the capability search that adds all of all of this for new modalities or concepts that others have proven
that they can do."

## First measurement (2026-11-05, state/control/commands/out/rate3.txt)

fashion_mnist, 10 classes, the same pictures (32x32, colour) for every learner, a fresh Eye:

| examples to learn from | Eye | nearest match | line fit (logistic) | small CNN |
|---|---|---|---|---|
| 80 | 10% | 55% | 60% | 70% |
| 240 | 8% | 63% | 75% | 78% |

The Eye is at chance. Two faults found so far:
1. A part with more classes than wake for one read (MAX_ACTIVATED_CONCEPTS, 8) stopped with KeyError — every
   task of more than 8 classes could never be read. Fixed 2026-11-05 (a class that did not wake counts nought).
2. EyePart.learn teaches each class ONE step per lesson on the kept set; the standard learners get hundreds. The same
   fault was found and fixed for the say pair on 2026-11-02 (BUILD_LOG 1102: 134 steps to say one phrase).

## What gets built

### 1. The rate check — warp2/capability/rate_check.py
Every Eye try (try_eye_on_tasks) also teaches standard learners on the SAME split, the same pictures at the same
size, and notes all of them beside the Eye:
- nearest match (no training — the floor any learner should pass),
- a line fit (logistic regression),
- a small standard CNN for pictures / a small MLP for vectors.
Each is given the same examples; the note keeps right-on-unseen for each, and how much time each took.
**Caveats for the difference of design**, kept in the note, not hidden:
- the Eye starts at one node and grows (the CNN starts full size), so its first lessons are compared by examples
  seen, and again after its growth turns;
- the Eye wakes at most MAX_ACTIVATED_CONCEPTS classes per read;
- the Eye also keeps everything it learned for other tasks (the standards learn one task and are thrown away).
The gap to the standard is "standard right minus Eye right", read on the learning curve (the same try at 1x, 2x,
4x the examples), not one number.

### 2. What others have proven — warp2/capability/proven.py
For each task and dataset, the hub's models trained on that dataset, with the scores their cards report
(model-index results; e.g. a CNN at 93.7% on fashion_mnist). Kept in the KG (public side) as "proven:" facts with
their source, so the warp knows how far a task can go and how far the Eye is from it.
New modalities or concepts: the capability search already walks every task the hub lists; it now also fetches what
was proven for each, and opens a project only where others have shown it can be done.

### 3. Why it is behind, and the correction — warp2/capability/why_behind.py
When the Eye is behind the standard on a try, measured probes, cheapest first, each with its evidence kept:
1. Can it learn its own training pictures? (No: it is not being taught enough — steps, rate, the one-step lesson.)
2. Does it get better with more lessons on the same pictures? (Yes but slowly: steps per lesson are the limit.)
3. Does every class wake when read? (MAX_ACTIVATED_CONCEPTS.)
4. Do its inputs differ between classes at all? (the 8x8-blur fault of 2026-10-25 would show here.)
5. Does it fit the training pictures but fail new ones? (Held-out: growth or overfitting.)
The probe that explains the gap is written to the build queue as a work item with its evidence — a builder (the
warp's own, the hourly run, or Claude) corrects it; the next try measures again. A correction that changes the Eye's
structure or training goes to Andrew first (his rule of 2026-10-17).

### 4. The first correction (from probe 1-2)
Teach a part's lesson until its classes are right on the kept set or the turn ends — the same `_fit` the say pair
uses since BUILD_LOG 1102 — instead of one step. Measured before and after with the rate check.

## Order
Rate check (1) -> first correction (4) -> why-behind probes (3) -> proven scores and the capability search (2).
Each: test that fails on old code, archive, BUILD_LOG, design test of his words.
