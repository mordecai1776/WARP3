# Painter training — 2026-10-04

The existing Eye/master/action-pair architecture remains in use. This is not a
replacement transformer or diffusion model, and the changes do not by themselves
prove that the saved painter can already draw a recognizable cat.

## Teaching

Both the pop pair (normal and inverse networks) and the plain painter use the
same spatial objective for their 8x8 RGB looks: pixel squared error plus 0.25
times horizontal/vertical gradient error and 0.25 times pooled error at factors
2 and 4. The existing coarse-to-fine canvas lessons remain. Pop ability probes
use the same objective when evaluating proposed network changes. Other value
actions retain ordinary squared error unless they supply a spatial shape.

Reference confidence still comes from the existing Worth/weigher pipeline.
Painter batches interleave subject/source groups without dropping examples.
Bounded inverse-square-root group-count weights soften source imbalance while
preserving total learning weight and relative confidence within each group.
Datasets are sources; web references are grouped by website, not individual URL.
Memory admission and measured step sizing remain active on CPU and CUDA.

## Evaluation and curriculum

Before training, a round pins its canvas size and rotates about one fifth of
the subject's content groups into validation (at least ten distinct images are
required). Identical file bytes stay together. These references remain available
to Eye/concept learning but skip both fresh and replay painter lessons in this
round. Every group returns to painter training during the five-round rotation.
This is a **round holdout**, not a never-seen test set: old checkpoints may
already have trained on these references. Near-duplicate detection is not added.

In addition, the first eligible group of at least ten genuinely new content
groups reserves a deterministic one tenth as a permanent frozen evaluation
corpus for that subject. Content already present anywhere in the model's learned
history is ineligible, and byte-identical aliases stay together. Membership is
persisted in the picture checkpoint and never rotates. Frozen references skip
both fresh painter lessons and every replay lesson, while remaining available
to Eye/concept learning. They are scored separately as `frozen_quality` at the
same pinned size used before and after the round; they do not choose or train a
painter. This is a strict byte-identity guarantee, not near-duplicate detection.

Each painter and the saved best are compared using the same reference set,
size and three fixed seeds. Evaluation streams references instead of retaining
a large stack of resized images. Its score combines pixel, edge and pooled
errors, with the Eye's subject reader adding a bounded penalty of at most 0.02.
This weak semantic guidance is evaluation only; no reader score is backpropagated.
External readers continue judging the selected final output through the usual
read/search/record loop. Component measurements are in round `painter_quality`.

The default canvas sweep is 32, 48, 64, 96 and 128 pixels. After initial coverage,
it favors the greatest measured error, with periodic visits to less-practised
sizes. Explicit requested sizes win. Statistics advance once when a round is
judged, not whenever a diagnostic measures a drawing. Before/after comparisons
use the pinned size, even across restart. Tiny datasets use all references for
evaluation and have validation_count=0; they are not reported as held out.

## Restart and compatibility

Restart with the usual WARP2.bat. Network/checkpoint shapes and learned weights
are unchanged. Notes now store painter_training_version=2; older curriculum
statistics are recalibrated because their pixel-only scores are not comparable
to the new composite score. A round saved before the update gets a plan and a
fresh baseline if it resumes before painter practice. Rounds already beyond
practice receive the new teaching objective on their next practice turn.

Verification: 64 focused regression tests, two additional round/checkpoint
integration tests, and 23 broader Eye tests passed (89 distinct tests). This
includes actual training steps for both painters on CUDA, checkpoint roundtrips,
spatial loss gradients, pop probe consistency, source/confidence preservation,
holdout exclusion from replay, requested sizes and dataset acquisition.
Live cat-quality improvement still requires running and inspecting new rounds.

Each completed painter round now emits its reader candidate plus two same-size,
fixed-seed progress previews to the conversation and Pictures gallery. The
progress previews keep the same reference code and noise seeds across rounds;
they are marked unchecked. The candidate is independently drawn and submitted
to the readers.
