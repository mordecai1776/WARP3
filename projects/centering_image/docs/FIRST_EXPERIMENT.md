# First experiment proposal

**Path:** `WARP2/projects/centering_image/docs/FIRST_EXPERIMENT.md`

- **Used by:** The future experiment runner and contributors implementing the first image model and centering trainer.
- **Uses:** `CENTERING.md`, the Eye's reusable pair structure, and retained run evidence.
- **Description:** A bounded initial test of learning from generated images and combined reader evidence.
- **User intention:** Prove to ourselves what centering training actually does.

## Question

Can a generator built from the Eye's structure learn to produce a requested visual subject through its own attempts and reader evidence? Does combining partial observations improve learning, including when difference measures must be derived?

## Proposed initial domain

Begin with small images of simple shapes, colors, positions, and spatial relations. This makes results inspectable and permits independent measurements. This domain is an implementation proposal, not a user-imposed restriction or a claim about natural-image performance.

Start with no learned generator weights and record the exact initialization. Readers supply existing recognition ability; the complete system therefore contains prior knowledge even when the generator begins untrained. Do not describe this as information appearing from nothing.

## Trial

1. Freeze the task set, model initialization, reader versions, update budget, passing criteria, and held-out tasks before comparing conditions.
2. Ask the model to generate an image. Save the task, image, and model checkpoint identity.
3. Obtain reader observations. Keep the raw responses even when they conflict or lack scores.
4. Derive and combine evidence, recording which observations support each derived difference. Keep uncertainty and unresolved disagreement visible.
5. Train model parameters using this attempt and evidence. Save the actual parameter change and resulting checkpoint.
6. Generate again and measure progress. Stop on the declared pass criterion or run budget; a budget stop is an inconclusive or failed run, not a pass.
7. Test the resulting model on held-out requests without further updates and through an evaluator whose answers did not enter training.

An independent evaluator may use exact shape geometry in this initial domain. Its target images or measurements must not enter training unless a separately labeled comparison condition explicitly allows them.

## Comparisons

Use matched initializations, tasks, and compute budgets. Run repeated deterministic initializations and report each result, not only the best run.

| Condition | What it tests |
|---|---|
| No parameter updates, same generation budget | Whether success exceeds repeated attempts alone |
| One reader | What one source of partial evidence contributes |
| Multiple complementary readers | Whether combining partial evidence improves learning |
| Readers without explicit difference scores | Whether derived differences can guide learning |
| Shuffled feedback across tasks | Whether relevant feedback, rather than update activity alone, explains improvement |
| Duplicated or systematically mistaken readers | How correlated errors affect evidence combination |

These comparisons are proposed stages, not a requirement to build every condition before the first runnable trial.

## Evidence to retain

Store each run under `WARP2/state/centering_image/<run_id>/`: configuration, source hashes, reader identities, task split, generated images, raw reader observations, derived evidence with provenance, training updates, checkpoint lineage, independent measurements, and stopping reason.

Report accuracy by subject and relation; attempts and compute to pass; held-out performance before and after training; retention of earlier subjects; and reader disagreement alongside independent accuracy. Training-reader acceptance and independent success are separate observations.

## Build order and current state

1. Inspect and exercise the Eye components needed for the image model; document the selected composition and output representation.
2. Build a minimal runnable generator and readers with traceable observations.
3. Implement one explicit centering update rule and a complete recorded training trial.
4. Run the matched no-update comparison and independent held-out evaluation.
5. Add the remaining evidence-combination comparisons based on what the first trial reveals.

Current state: the first native pixel-pair generator, local vision readers, loss-weighted block, recovery loop, and GUI are implemented. A live red-apple integration trial reached a reader-verified pass after online references were introduced; see `TRAINING_LOOP.md` and retained run evidence. Controlled comparisons and independent evaluation from this proposal remain outstanding.
