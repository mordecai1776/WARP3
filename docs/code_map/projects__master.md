# `projects/master`

15 files of code (3,339 lines), 18 test files (2,343 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/master/batches.py` (175 lines)

The named permanent training sets — one master and one per specialty — that accumulate and are never replaced, with the master built by taking turns across the specialty sets under stated quotas.

- **Used by:** projects/master/tests/test_batches.py; later, the trainer, which reads a batch and feeds it through stream.py one example at a time.
- **Uses:** projects/master/selection.py (what may enter). Stdlib otherwise.
- **User intention:** "we need the master batch and a batch for each specialty. These batches will have all the training that the model will ever do in one big run."

### `projects/master/confidence.py` (264 lines)

Where a confidence number is allowed to come from, in the order the sources deserve to be believed, kept in bins rather than as a bare float, and refitted against a held-out set that is never trained on.

- **Used by:** projects/master/tests/test_confidence.py; later, everything the master learns, because every training example carries one of these numbers as its weight.
- **Uses:** stdlib only (dataclasses, math). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path.
- **User intention:** "train on what it got wrong with the confidence tag and other tags from the system." So the confidence tag is load-bearing — it weights training — and a weight that quietly stops meaning anything is worse than no weight, because it still looks principled while it does damage.

### `projects/master/curriculum.py` (227 lines)

The stages the master learns, in order, and the gate between them. The order is by how well a stage can be CHECKED, not by how hard it is, and the verifier class of a stage decides whether it may be trained until right or only once.

- **Used by:** projects/master/tests/test_curriculum.py; later, the master's training loop, which asks this what it is allowed to work on and how hard it is allowed to try.
- **Uses:** stdlib only (dataclasses). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path.
- **User intention:** "First we need it to learn basic knowledge so we need a training path for it to know all of what the models in computer know." The basic knowledge is the machine, the tree and the record — the three things that can be checked exactly — and nothing from outside is learned until those are.

### `projects/master/negatives.py` (201 lines)

Every failed attempt kept, in a store of its own, never as training text — admitting only the near misses, and serving them for exactly three things.

- **Used by:** projects/master/tests/test_negatives.py; later, the verifier's training, the preference signal, and the correction examples.
- **Uses:** stdlib only (dataclasses, hashlib). NOTHING from warp2.
- **User intention:** "these batches will have all of the positive and negative examples." Put to him with what WARP's own harvest.py header records — 402 rows that were 82% failures, 20 of 402 bound to a verified artifact, a final harvest of {"failed": 132, "passed": 1} while four skills were marked "ready" — and he chose a separate store with three sanctioned uses.

### `projects/master/nest.py` (193 lines)

One set of weights serving several capacity sizes nested inside each other, smallest first, so all sizes together cost the memory of the largest alone and choosing a larger one is free and reversible.

- **Used by:** projects/master/tests/test_nest.py; projects/master/selector.py asks which slice to serve a concept at and this says what a slice IS; later, the trainer, which runs one.
- **Uses:** stdlib only (dataclasses). NOTHING from warp2 and NO tensor library — this file is the shape and the accounting, which are exactly testable and are what the design's claims rest on. What runs the arithmetic is a backend, and the seam is stated below.
- **User intention:** "a very small model… restricted down into as low of a form as possible and only be given room to grow in small amounts when it has been reasonably proven impossible to learn said thing with the amount it has."

### `projects/master/repetition.py` (228 lines)

How many times a fixed set may be trained on before the returns vanish and the damage starts: the default held at four passes, saturation detected from the training accuracy rather than assumed, and an out-of-distribution evaluation kept out of every set so the cost of repeating stays visible.

- **Used by:** projects/master/tests/test_repetition.py; later, the trainer, which asks this before every pass whether to take another one.
- **Uses:** stdlib only (dataclasses). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path.
- **User intention:** "These batches will have all the training that the model will ever do in one big run." One big run is not one unbounded run — this file is where the number of times through is decided and where the decision is shown its own cost.

### `projects/master/replay.py` (262 lines)

What the master has already learned, kept where it can be shown again; the calibration set kept where it can never be trained on; and the consolidation that stops the first from growing without bound.

- **Used by:** projects/master/tests/test_replay.py; later, the streaming trainer, which draws every batch through here so that learning one thing cannot quietly cost another.
- **Uses:** stdlib only (dataclasses, hashlib). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path.
- **User intention:** The master trains continually, on everything, forever. That is precisely the setting in which a network was measured losing plasticity until it performed like a shallow one. This file is the part that stops it.

### `projects/master/runner.py` (261 lines)

The evaluation runner for the master model. Evaluates knowledge retention and recall stage-by-stage across the curriculum, records scores, and advances standing in the curriculum.

- **Used by:** projects/master/tests/test_runner.py; the master's evaluation and training loop.
- **Uses:** curriculum.py (STAGES, standing, next_stage, is_passed); stdlib json, pathlib, datetime.
- **User intention:** "First we need it to learn basic knowledge so we need a training path for it to know all of what the models in computer know."

### `projects/master/selection.py` (192 lines)

What is admitted to a training set, decided by the three things this machine already produces free and that cannot go stale: did it pass execution, does the set still cover every band and specialty, and how often has the model forgotten it.

- **Used by:** projects/master/tests/test_selection.py; projects/master/ batches.py, which asks this what may enter a set.
- **Uses:** stdlib only (dataclasses, hashlib). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path.
- **User intention:** "The batches will be selected by how much they affect the models when training." Put to him with the measurement — influence scored 0.1-7.3% where plain embedding similarity scored 97.7%, at this exact model size and setup, and goes stale within one training cycle — and he chose correctness, coverage and forgetting instead.

### `projects/master/selector.py` (218 lines)

Per-concept uncertainty as a running average; a persistence streak; a reservation the governed stage may commit or refuse — and what it commits is WHICH SLICE, so being wrong costs nothing and can be taken back.

- **Used by:** projects/master/tests/test_selector.py; later, the master's nest, which is asked by this which capacity to serve a concept at.
- **Uses:** stdlib only (dataclasses). NOTHING from warp2. The uncertainty mechanic is adopted from the eye's DiscoveryFront, deliberately unchanged in shape.
- **User intention:** "only be given room to grow in small amounts when it has been reasonably proven impossible to learn said thing with the amount it has." That proof is far easier to make honestly when the consequence of being wrong is reversible, which is why the commit is a selection and not surgery.

### `projects/master/stream.py` (152 lines)

The chunk translated into a weighting: the gradient average's half-life held constant in TOKENS rather than in steps, so the same tokens produce the same learning at any micro-batch size.

- **Used by:** projects/master/tests/test_stream.py; later, the master's trainer, which draws every step through here so that the size of a batch changes the throughput and never the learning.
- **Uses:** stdlib only (dataclasses, math). NOTHING from warp2, and deliberately no tensor library — this file is the arithmetic of the schedule, which is testable exactly and on any machine.
- **User intention:** "nothing is done in chunks. Everything is done at a gradient that can be weighted or done by exact mathematical principal for the situation… we will have it take in data in a stream instead of in chunks."

### `projects/master/teachers.py` (186 lines)

Routing a task to exactly ONE teacher and being graded by it while generating — never averaging several, because averaging teachers that disagree was measured to make a small student monotonically worse.

- **Used by:** projects/master/tests/test_teachers.py; later, the master's distillation, which is where new capability actually comes from.
- **Uses:** stdlib only (dataclasses). NOTHING from warp2 — the fleet's real standing is passed in, so this file can be proven on its own and the fleet stays the one owner of what a model is worth.
- **User intention:** "we need a training path for it to know all of what the models in computer know." This is that path, and the shape of it is the whole finding: not "learn from all of them" but "learn from the right one, one task at a time".

### `projects/master/trust.py` (231 lines)

What each evaluator's verdict is worth, measured from its own record of passing work that was wrong and failing work that was right, with an honest prior before it has a record and execution gating everything.

- **Used by:** projects/master/tests/test_trust.py; later, the master's train-until-right loop, which may only retry against an evaluator this file says can be trusted to say no honestly.
- **Uses:** stdlib only (dataclasses, math). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path.
- **User intention:** "as long as their is an evaluator that is trusted and when not it will only train once same as the other model." So trust cannot be a word somebody applies to an evaluator — it has to be a number the evaluator earned, and losing it has to change what the loop is allowed to do.

### `projects/master/until.py` (248 lines)

Try, be checked, and try again — bounded, and only where the evaluator has earned the right to be the thing that says no. Every attempt, including every failure, comes back as an example carrying its own complaint.

- **Used by:** projects/master/tests/test_until.py; later, the master's own training, which is the one thing in this machine allowed to try a thing more than once.
- **Uses:** projects/master/trust.py (whether an evaluator may be looped against at all), projects/master/confidence.py (what each attempt is worth as an example). Stdlib otherwise.
- **User intention:** "it will continue to try then train on what it got wrong with the confidence tag and other tags from the system and then try again until it passes… as long as their is an evaluator that is trusted and when not it will only train once same as the other model."

### `projects/master/veracity.py` (301 lines)

The truth tag: given the evidence gathered for one claim, a signed score from -1 to +1 saying which way the evidence points and how much of it there is, with certainty made unreachable from the open web by design.

- **Used by:** projects/master/tests/test_veracity.py; later, the research path of the master, which scores anything learned from the open web before it is allowed to weight training.
- **Uses:** stdlib only (dataclasses, math, re). NOTHING from warp2 — the proof runner puts only this folder and the test folder on the path, so an artifact that imports the tree cannot be verified.
- **User intention:** "we need to add in a true tag for online research that goes from -1 to 1." Read against the standing law that outside evidence informs and never proves: this file is that law written as arithmetic rather than as a sentence somebody has to remember.

## Tests

- `projects/master/tests/conftest.py` - 
- `projects/master/tests/test_batches.py` - The named permanent sets held to the two rules that are structural: a set accumulates and is never replaced, and the master is assembled by taking turns across the specialty sets rather than pooled or written to.
- `projects/master/tests/test_confidence.py` - Tests for the confidence artifact.
- `projects/master/tests/test_curriculum.py` - 
- `projects/master/tests/test_master_centroid_training.py` - Tests for the Centroid Cluster Training and Eye Unification integration within the Master controller.
- `projects/master/tests/test_negatives.py` - Every failed attempt kept in a store of its own and never as training text: only the near misses that ran and failed an assertion are admitted, and they serve exactly three things — the verifier, a binary preference signal with the too-alike pairs dropped, and corrections that train as positives.
- `projects/master/tests/test_nest.py` - The nest held to the two claims the whole design rests on: every size together costs what the largest costs alone, and moving between sizes costs nothing — which is what makes "grow only when proven necessary" a proof burden anybody can actually meet.
- `projects/master/tests/test_repetition.py` - How many times a fixed set may be trained on before the returns vanish and the damage starts: the default held at four passes, saturation detected from the training accuracy rather than assumed, and a held-out evaluation that is never in any set so the cost of repeating stays visible.
- `projects/master/tests/test_replay.py` - 
- `projects/master/tests/test_runner.py` - Tests for the master curriculum evaluation runner.
- `projects/master/tests/test_selection.py` - Selection held to the three signals it is allowed: execution decides admission, coverage across every difficulty band and specialty decides the shape, forgetting ranks within a band — and the estimate of how much an example moves the model refuses rather than returning a weak number.
- `projects/master/tests/test_selector.py` - The front held to the safeguard it was built around — it notices and reserves and never commits — plus the two things that make the design honest: the commit is reversible, and every decision is recorded beside what a fixed schedule would have chosen instead.
- `projects/master/tests/test_stream.py` - The stream held to the one property it exists for: the same tokens produce the same learning at any batch size. Plus the two refusals — gradient accumulation and batch-dependent normalisation — which are the two ways the chunk comes back.
- `projects/master/tests/test_teachers.py` - Routing held to the finding it exists for: exactly one teacher per task, chosen per KIND from what that teacher has actually been worth, with the record moving on what happened rather than on what the teacher claimed.
- `projects/master/tests/test_trust.py` - 
- `projects/master/tests/test_until.py` - The loop held to its two bounds: it stops, and it may only be pointed at an evaluator that has earned the right to say no.
- `projects/master/tests/test_until_writes_no_real_state.py` - A pass with no state folder given writes nothing where it is run from; its expansion goes to a throwaway folder outside the tree.
- `projects/master/tests/test_veracity.py` - The truth tag held to the four things that make it honest: ten copies of one story are one voice, a split is unresolved rather than weakly true, age moves a claim toward nothing rather than toward false, and certainty is unreachable from the open web whatever the evidence looks like.
