# WARP2/projects/behemoth_eye/eye/training/NOTES.md

# Training — first version built 2026-09-19 (#108)

Andrew's words that shaped it:
- "The concept pairs and the action pairs will be trained independently then
  with the master and when a concept forms dependencies from the activation
  system when they are trained that unit will be used and trained the same
  will be the case for the action ones."
- "The point of the negative side is a later mechanism for self training."
- "the negative network is trained on the world so the better the system does
  the more likely its inverse is the right answer."
- "All concepts will be shared across modalities."

## Built (`stages.py`, and hooks on `Eye`)
| Stage | How |
|---|---|
| On its own | `Eye.teach` (whole piece); `teach_at` (places in a piece, against the parts away from them); `teach_nothing` (the activation layer rests); `Eye.teach_action` (after this answer, this choice). |
| Shared concepts | `align_heads`: each head's adapter learns to land a piece at its concepts (+1) and away from every other concept (-1). Taught on positives alone it collapsed every piece to one place (measured). That is why it is its own stage and pushes both ways. |
| With the master | `teach_master`: the master learns the conclusion the unit came to (the pooled tags). `train_with_master`: concepts taught on each piece, then the piece seen, then the master taught. |
| Dependency units | `teach_unit`: every pair of a unit taught on the same pieces in one pass. |
| Self-training | `self_train`: each pair's set-aside inverse readings, reversed, teach its networks. Each is weighted by how sure the inverse was × the share the pair earned; then the readings are let go. It runs every round of growth. |
| Held back | Machine pieces (`holdable=True`) have every fifth held back for measuring. A person's word never is. |

## Measured
- A concept taught on 16×16 pictures (64 bright and 64 dark taught, 32 held
  back) is right on all 32 held-back pieces after 80 rounds. At 60 rounds
  it was still undecided. Pairs learn slowly from one step per piece.

## Open (Andrew's)
- Examples for every shape, especially shapes with little natural data (3-D in time).
- Streaming: examples as a stream, weighted smoothly. Each teach is one
  step today.
- Whether the master's target should be the unit's conclusion (built) or
  something else, such as the next piece.
- The tensegrity setup for sparse sets (not started, needs Andrew).

## Tensegrity and raw concepts (#109)
Andrew: "tensegrity training will be the system to use small inputs" (full
design: `claude/tensegrity_training.md`).
- `../tensegrity/` — a round of tensegrity training on a small set.
- `Eye.train_set` — a concept trained on a small set by tensegrity, with
  synthetic data.
- `Eye.learn_raw` — raw concept training: one raw example plus synthetic data.
- `../warp_eye.py` — every WARP part keeps what it is taught. The WARP's Eye
  step trains each kept set by tensegrity.
