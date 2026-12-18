# The PopNet, read on 2026-11-07 (Andrew, 04:56: "evaluate the POP network itself and look at ways it could be better")

Read from the tree; the adaptive_layers package (the controller, bank, levels, optimizer) is not in the tree and is
known only by how pop_net.py uses it and by the build log.

## What a pair sees
- A concept pair never sees a picture. It sees a 512-wide row: the look's place in the shared space (256) beside
  the tags on that place (256) (concepts.py CONCEPT_INPUT, space.py SPACE_WIDTH, eye.py piece_rows).
- How a picture becomes that: the trial shrinks it to 32x32 (capability/trial.py PICTURE_SIDE); one look per colour
  channel on an 8x8 retina (heads/shapes.py RETINA) = 64 sampled values + 1 coverage number + 39 "where" numbers that
  are the same for every whole look (ladder/glimpse.py); those ~104 numbers go through a FIXED random matrix seeded
  by the side's name (adapters.py keeping_map) plus a learned leaning, then tanh. Tags are hashed by name into 256
  places with a sign (fronts.py named_vector).
- The three channel rows are read separately and their strengths averaged (eye.py:1251): no node ever sees red
  beside green. The adapter pair that makes the rows is never taught in a part lesson (adapters.align is only
  called by training.align_heads), so the random map stays random.
- Nodes: a bank of slots per level, 4 levels; node = tanh of a gated linear read of the level below
  (signed_model.py); born with one active node.
- Two poles: normal taught the one-hot, inverse taught the rest shared equally (targets.py); pair output =
  normal - share x inverse, share measured each batch from 0.25 (inverse_share.py). With two classes ("is"/"is
  not") the inverse target is the flipped label: the two poles learn the same boundary from different seeds.
- Loss: cross-entropy against a spread; AdamW (lr 0.0018, in the config outside the tree); one step per learn.

## Growth as built
- Grows at an epoch end only if the probe loss did not fall since the last epoch; the level is picked by the
  biggest pull of the loss on a would-be node (useful_growth.py gradient_map/pull); the node starts with zero
  incoming weights and its classifier column along that pull (GradMax).
- The guard tries the edit in place and refuses any rise of loss above 1e-6 on the probe batches (task_guard.py).
- Removal: least important first through the same guard; the removed node is folded into its best stand-in
  (compensate.py). Revive/keep-one/refresh-dormant (revive.py). Optimizer state dropped when a net idles (rest.py).
- No hard node cap in practice (max_nodes is raised to the bank at every rebuild); depth is bounded by max_levels
  (4, config); one add, one push, one merge per step.
- Set numbers on this path: BATCHES_PER_EPOCH 500, probe EACH 8, PROBE_ROWS 1024, HELD_BACK 256, SET_ASIDE 256,
  HOLD_EVERY 5, SAME 1e-6, the share's START/TRIED/RECORD_RATE/FLOOR/CEILING, importance KEEP 0.9, RETINA 8x8,
  SPACE_WIDTH 256, PICTURE_SIDE 32, max_levels 4, lr 0.0018, merge_close steps < 100, firing REPLAY 32 / ROUNDS 4.

## What makes it rigid (the chinks)
1. THE FRONT THROWS MOST OF THE PICTURE AWAY BEFORE ANY LEARNING. 3,072 numbers -> three 8x8 looks -> a fixed random
   projection into 256 of which ~65 directions carry picture. A one-level tanh net on a random projection of an 8x8
   thumbnail. A plain line fit on the same rows reached 98% train (BUILD_LOG 1257) and the Eye still could not pass
   a small convnet: THE CEILING IS IN THE ROWS, NOT THE NODES. CIFAR at 100 pictures needs edges and texture; the
   8x8 look has neither.
2. GROWTH, REMOVAL AND THE SHARE ARE JUDGED ON TRAINING ROWS. Part class pairs are taught with holdable=[False]
   (eye.py:1738), so the PopNet holds nothing back and check() returns the running training loss; for whole-set
   pairs the probe's 16 batches are the same kept set every step. The guard then refuses any removal that raises
   TRAINING loss by more than 1e-6: a node that fits noise never leaves. That is the 11x weights (part of the 11x
   is also empty bank slots counted as weights, trial.py eye_weights).
3. "GREEDY AND UNEVEN" IS PER-PAIR GROWTH WITH NO SHARED MEASURE. Each pair grows alone when its own loss plateaus;
   each sees ~1 positive in 10 rows with no side balance in teach_rows (Balance in concept_scale.py is only used by
   ConceptPair.learn). An easy or heavily negative class plateaus at "always not" and grows nothing; a hard one
   grows every epoch. Nothing compares a pair to the part's average - the owner's own signal.
4. HOLD-ONE-IN-FIVE BY ARRIVAL ORDER, not by class: with 6 pictures a class, one class can lose 2 of 6 to the hold
   and another none; the held pieces go to the growth trials, not to the pairs' own check.
5. THE PROBE IS THE TRAINING SET 16 TIMES for whole-set nets; harm is judged against 1e-6 on a loss whose batch
   noise is far larger.
6. Cadence: no edits before epoch 2; stream nets wait 500 batches; the row-making adapter is never taught.

## What a 10-class, 100-picture set looks like to it
20 unseen; 16 held; 64 taught -> 192 rows of 512; ten 2-class pairs (20 PopNets born at one node) each seeing
~19 "is" rows against ~173 "is not"; an epoch every 8 steps; growth judged on those same 192 rows; read-back = the
argmax of ten strengths. CIFAR 5% of 20 is one picture: chance, not a signal (10% for ten classes; 20% is the
commonest class's share of the test rows).
A small convnet's low-data curve on CIFAR-10 is about 20-25% at 100 pictures, ~40% at 1,000, flips/crops adding
5-10 points at 100; on Fashion-MNIST ~65-70% at 100. To match it at 100 the Eye needs: rows that keep edges and
texture; colour read together; each picture seen several ways; balanced positives; growth judged on unseen rows.

## Proposals, ranked by expected effect (each measured in one run: held-out right vs pictures seen on the same
set, active nodes vs score, seconds per picture)
1. Judge growth, removal and the share on HELD-OUT rows: give each class pair the part's held pieces (warp_eye.py
   -> PopNet.hold), the guard and check() read them when there are any, share.test uses them. Expect nodes to fall
   and the gap to close. [no structure change]
2. Make the row carry the picture: read a picture through its cascade's child looks (the ladder makes them), the
   channel rows as one row so a node sees colour together; teach the adapter pair in the part lesson so the map is
   learned, not random. Measure first with the row test: fit the rate-check standards on the Eye's own rows vs on
   raw pixels; if the line fit on rows is far under the convnet on pixels, the front is the ceiling. [structure:
   Andrew's call]
3. Balance the two sides in teach_rows (each side carries half, as concept_blocks.py already does). [no structure]
4. One growth signal per part: a pair grows only if its held-out loss is above the part's mean, furthest behind
   first; pairs below the mean offer removals. The owner's "bigger than average" rule applied to growth. [no structure]
5. Epoch end by measurement: no new low on the held-out loss over its window, in place of 500 / 8.
6. See each picture several ways: augment.py (already written, bench-measured) in part lessons.
7. Count weights honestly: only active nodes' weights; compact the bank on save.
8. Seconds per example: profile one _fit step (guard trials, the SVD per level per epoch, numpy glimpses).

## Not to change
Two poles combined in logit space with a measured share; signed tanh nodes; one-node birth; GradMax start; the
guard's "no harm at all" rule (only what it is measured on); fold-on-removal; revive/keep-one/refresh-dormant;
hash-by-name space for tags (right for tags, wrong only for pixels); the rate check's two tests.

## Read with: design/plans/INPUT_AND_POPUP_KNOWLEDGE_2026-11-07.md (the universal input system as intended and as tested, the pop-up graph project's measured results and the vector analysis, the first warp's lessons, and what the current build ignores). Its section 5 updates the proposals above.
