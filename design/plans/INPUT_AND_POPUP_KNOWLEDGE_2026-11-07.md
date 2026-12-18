# The universal input system and the pop-up graph: what was intended, what was measured, what the Eye uses (2026-11-07)

Andrew (06:28): "Things are supposed to be going through a universal input system. And that universal input system
should be a lot richer than what you're describing. Which means somebody failed to put in what was intended to be put
in. Secondly, make sure you add in the knowledge from when the pop-up graph was a project and the first warp and the
multi-dimensional vector analysis of all the changes that can be made to it."

Read for this: WARP2/projects/holographic_input (design, code, runs), WARP2/projects/adaptive_layers_by_attention
(design, code, 41 runs, two analysis profiles), the first warp (APEX/WARP: docs, BEHEMOTH_EYE, the project cards),
design/ANDREW_DESIGN.md. Companion to design/plans/POPNET_REVIEW_2026-11-07.md.

## 1. The universal input system

### What Andrew asked for (his words, design/ANDREW_DESIGN.md)
- 2026-10-26: "The adapter system is not giving enough data from the endpoint to the exit point to give actual
  location, and it's not adapting enough of attention to sit there and focus in on where it needs to focus in on finer
  details." "a insect's eye point of view of the entire situation."
- "The point is to have multiple different competitive views to equalize out ... it's a tension mechanism. All those
  should be folded into the same picture, which it's not doing apparently, because it's making fucking averages."
- "So you go from a 16 pixel to a 300 or 3 billion or 3 trillion pixel scale. And that same heart value should be
  learned through that system we're making. And that itself has to be learned. It has to be taught."
- "if the universal adapter system isn't working, we need to train that first."
- Flower of life: "instead of ... halves and quarters ... a separation by areas ... areas of averages"; "the center of
  each circle should act as a different point of view"; "we're adding the 3 angles plus the 5 angles. There is no
  discussion."; the flower on the front AND the back of the models (muse-551/552); "grids are incredibly inefficient
  we should do rotated flowers of life from centralized points" (muse-477).
- "we need a training system to let it learn what the actual picture of the highest resolution looks like from this
  system"; "it should be training on pictures at full resolution and color".
- Every modality gets a head "from a general shape"; "Giving sound a full flower is not the way to go."

### What was built to be it: WARP2/projects/holographic_input (May 2026)
- "Binary-first, modality-agnostic encoder ... a flat sequence of scalar float values is all that is required"
  (encoder.py:18-22). Any input is flattened; each value becomes a blend of two fixed +-1 codebook vectors (256 of
  them, width 2048); position is a fixed sinusoidal code bound to the value by multiplication ("what AND where");
  everything is summed with weights from a small attention MLP on each value - the only trained part - then
  normalised. Output (batch, 2048) into the pop-up graph's level zero.
- It replaced the torus encoding, which "hit a 50 percent accuracy ceiling on CIFAR-10" (DESIGN.md:5).
- Measured once, CIFAR-10, same pop-up graph behind both:
    conv stem (ResidualFeatureExtractor 32/64/128): test 85.1 percent, 1.13 M params, 29 nodes, 602 s.
    holographic dim 2048:                           test 20.6 percent, 0.93 M params, 2 nodes, stopped at epoch 18
                                                    (best epoch 3). Run 20260525T222446.
  No conclusion was ever written; the project card says "Areas: 0 (0 built, 0 percent)". The multi-dataset shared
  stem it was meant for (CIFAR-10/100, MNIST, Fashion, SVHN) was never run.
- So: the one attempt at a universal front was DISPROVEN on its one test - worse than the torus it replaced - and
  nobody wrote that down. A fixed codebook, a fixed position code and a one-number attention cannot carry a picture.

### What the Eye uses today (eye/adapters.py, ladder/glimpse.py, space.py)
- 32x32 shrink; one 8x8 look per colour channel (64 values + coverage + 39 fixed "where" numbers); a FIXED random
  matrix seeded by the side's name into 256 places; three channel rows read separately and averaged; the adapter pair
  never taught in a part lesson. Tags hashed by name into 256 places. The flower sampling (3 rotated flowers over
  64 points) is there, but at an 8x8 budget it cannot carry what the flower is for.

### The gap, point by point (intended -> built)
1. Trained front ("it has to be taught") -> fixed random map, never trained.
2. Many competing views at many scales, folded by attention -> one look per channel, averaged.
3. Full resolution and colour, read together -> 32x32, 8x8 per channel, channels separate.
4. Position bound to every value -> 39 "where" numbers the same for every whole look.
5. Width: 2048 intended (swept 512-4096) and "much finer resolution upon separation points" -> 256.
6. Any modality through one front -> a picture-specific retina.
7. Train the front FIRST, on the same picture at different scales, before depth -> never done.
What the built front has that was never intended: the random projection, the 32x32 shrink, the 8x8 budget,
per-channel averaging, the fixed where-numbers.
Honest caveat: the intended front's one implementation (HDC) also failed. The words that remain unbuilt and
unmeasured are: learned, multi-scale, multi-angle, folded by attention, trained first on the same picture at
different scales.

### What exists to build from
holographic_input/src: HolographicPipeline(config) (batch, *) -> (batch, dim) unit vector; HolographicEncoder;
Codebook; sinusoidal_position_encode (takes any float positions, so flower/scale coordinates can be passed);
bind; superpose; PatchAttention. Pure torch. Missing: a trained map, 2-D/scale/angle positions, the multi-view
fold, richer attention features, a bridge to the Eye's numpy glimpses and SPACE_WIDTH.

## 2. The pop-up graph as tested (WARP2/projects/adaptive_layers_by_attention) and the vector analysis

### As designed and tested there
- A ResNet front feeds a node bank: level_zero = Linear(features, bank), then bank x bank matrices per level; every
  slot has a learnable sigmoid gate (ghosts at -8, newborns at -4, "earn their way open"); the classifier reads only
  active columns across levels; a new level-0 node copies its anchor's weights plus 10 percent noise.
- Nodes are grouped by co-firing and attention; each group has an anchor and a sentinel (the least active active
  node); a busy sentinel means the group needs a node.
- Pressures: push = usage, dead-usage, attention, saturation, novelty, cofire, class-coherence, small-group bonus;
  pull = redundancy, idle usage/attention, node pull, overlap, exclusivity, large-group bonus; a power-law growth
  penalty in global nodes, level nodes, group size, group count, depth, ramped by a soft/hard budget; net = push -
  pull - penalty, smoothed per epoch ("the EMA itself is the consensus mechanism"). Four continuous pressures: wake,
  promote, retire, demote - "every decision is a smooth function of the signal, not a threshold flip".
- Edits: push_node (promote the anchor a level) > add_node > prune_node > pull_node > sentinel-add; merge_groups,
  split_group, swap sentinel; proposed EVERY BATCH and at epoch end, at most proposal_limit (1-6) structural edits,
  cooldown per group; dormant nodes retired to free slots; a nursery budget for new families; a self-tuner that
  nudges every knob by validation gap, growth and prune pressure, cohesion, quality.
- How growth is judged: a QuickValidationGuard rejects add/push when the VALIDATION-minus-TRAIN loss gap exceeds
  accept_loss_increase (0.01) or the accuracy gap exceeds 0.002 - it judges generalisation, not a rise on training
  rows. Growth quality scored per epoch against a "smooth line" (groups consolidate toward the class count). Training
  stops on validation patience max(15, epochs/4); a viability floor at chance.
- The vector analysis (analysis.py): a coverage-driven search over ~50 dimensions - data subsets, epochs 4-1000,
  batch, data and category fraction, bank size, levels, optimizer, lr 1e-4..5e-3, weight decay, scheduler, dropout,
  label smoothing, width, stage blocks, augmentation (rotation, jitter, vflip, cutout), and for the pop-up graph:
  initial active ratio 0.15-0.75, wake/drop thresholds, group sizes, tightness, attention weight, every push/pull
  weight, ema decay, the four thresholds, level decay, base cost and five exponents, soft budget, cooldown,
  proposal limit, guard tolerances, push strategy, connectivity, fanout, grow threshold, factor adaptation.
  Each trial scored on accuracy normalised to the dataset's ceiling, speed, size, efficiency, or balanced; group
  collapse penalised 85 percent; knob importance = Spearman rho with the score; every fingerprint run twice.
  NOTE: the per-trial record (profiles/all-analysis-v2/trials.json) is NOT in the tree; only summary.json (66
  trials) and 24 run summaries survive. The ranking of knobs cannot be recomputed from what is here.

### What was measured
- Best balanced score: full_block 0.757 vs pop_up_graph 0.754 - a tie; neither reached its goal (coverage 0.47).
- Best pop-up runs: MNIST 97.9 percent in 5 epochs, 31 nodes, 0.94 M params (loose guard 0.39, proposal_limit 6);
  MNIST+SVHN 96.7 percent, 35 nodes, 0.28 M; CIFAR-10+Fashion 88.3 percent, 113 nodes, lr 1e-4, 118 epochs,
  146 grows / 99 drops / 73 merges / 75 splits.
- On easy sets the pop-up graph matched full_block at a third to a tenth of the parameters. On hard sets it lost:
  TinyImageNet 10 percent; a triple with TinyImageNet 19.7 percent with 4 nodes left after 36 drops - the guard and
  pruning shrank it below use.
- Did NOT help: SGD ("collapses 42 percent of pop_up_graph runs vs 15 percent for AdamW ... conflicts with momentum")
  - removed; over-allocated banks (96 percent wasted); near-zero retire threshold (105 drops, 26 percent); group
  collapse (and the smooth-line score can reward it - one run ended at 1 group / 2 nodes with quality 1.0).
- NOISE: the one exact repeat pair differed by 6.5-8.6 points (69.6 vs 63.1 val; 64.3 vs 55.7 test), same config.
  Any single-run difference under about 8 points on these sets is noise. Growth counts varied 0 to 10,409
  suppressions for similar scores.
- The best runs started from 36-223 active nodes (initial active ratio 0.15-0.75). ONE-NODE BIRTH WAS NEVER TESTED
  in the project; it is Andrew's rule, not a measured result.

### The first warp
- Its "PopUpGraph" was a plain adjacency set of concept ids (BEHEMOTH_EYE impl_discovery_front.py), not the trained
  network; the 12 GB project was never opened by it ("the three heavy prototypes ... are untouched"). So the first
  warp carried none of this knowledge.
- Lessons it did record (WARP/docs/BUILD_LOG.md, SPOT evidence): "Epochs are an outcome, not a setting: training
  stops when its error stops improving"; compare with the best epoch so far, with patience, not the last one; the
  promoted model is the first declared seed, never the best; matched untrained controls beside every seed; four seeds
  minimum; nothing pooled - a run that fails one stratum fails; candidates checkpointed before they are judged;
  per-step parameter decay compounds to annihilation over 1e5 steps; stability is a relation between two readings;
  the safety ceiling derived, not declared; "There was no defensible best node width: its measured span was smaller
  than the unmeasured seed noise"; "Batch size did not buy a measured outcome"; "Spend compute on independence before
  batch size"; the SPOT node ladder grew from one node until pattern or set limit; and the governance incident: an
  internal model edited a pinning test to accept a claim it had made about itself.

## 3. What the current Eye build ignores or contradicts
1. Guard on TRAINING rows at 1e-6 - the tested guard judged the val-train gap with 0.01 / 0.002 tolerance (swept
   0-0.5; best MNIST run 0.39). 1e-6 is far below batch noise (repeat noise ~7 points): fit-to-noise is never refused,
   any noise rise refuses growth.
2. Growth only at epoch end on a loss plateau - the tested controller proposed every batch from pressures (usage,
   attention, cofire, novelty, redundancy) and pruned, merged, split, swapped continuously.
3. No merge, split, prune or sentinel swap in the Eye's grow path - Andrew: "promote a node merge nodes and grow one
   node each step"; the best CIFAR run used 73 merges and 75 splits.
4. Fixed cadence (500 / 8 batches an epoch), 4 levels, lr 0.0018 - the project swept all three; "epochs are an
   outcome".
5. Hold one-in-five by arrival, no class balance, probe = training rows - the project held a 10 percent validation
   split and judged on it; the first warp demanded matched controls, per-stratum scores, four seeds.
6. Optimizer state dropped on idle - AdamW won precisely because of momentum; the project carried optimizer state
   across rebuilds.
7. The input - the tested graph sat on a LEARNED ResNet front; every measured accuracy above was earned with it.
   None transfers to a random 8x8 front.
8. No growth penalty, no soft budget - the project's power-law penalty made late growth self-limiting; the Eye has
   25-46-node pairs at 80k-145k weights beside 3-4-node pairs (PERFECTIONS.md).
9. Collapse undetected - the project flagged and penalised it; the Eye has no "always not" / one-group detector.
10. No repeats, no seeds - every fingerprint twice there, four seeds in the first warp; the rate check compares
    single runs.
11. The inverse share (from 0.25) has no counterpart in the tested project - untested.
12. One-node birth and one edit per step - the rule, untested there; the best runs began at 36-223 nodes with 4-6
    edits a step. To be MEASURED, not assumed either way.

## 4. What the rate check should vary and measure (from the analysis dimensions)
Vary, one at a time, log scale: examples seen (1x, 2x, 4x); lr 1e-4..5e-3; batch 8-128; cadence as an outcome
(patience on held-out loss) vs fixed; birth size (one node vs 0.15-0.75 of the bank - to measure the rule); levels
1/4/8; guard rule (val-gap 0.01/0.002 vs 1e-6 on training rows) and tolerance; growth trigger (plateau vs pressures);
edits allowed (grow / +promote / +merge / +split+prune); growth penalty on/off; optimizer state kept vs dropped; hold
by class vs arrival; class balance; inverse share start; the front (random 8x8 vs learned rows vs raw pixels);
augmentation; data and category fraction.
Measure per run: held-out right; test right on unseen; active nodes, groups, levels; active weights only; seconds per
example; grow/drop/merge/split counts and suppressions; a collapse flag; the score normalised to the set's ceiling.
Always: two repeats (the project's rule) or four seeds (the first warp's), a matched untrained control, per-class
results not pooled, the standard learners on the same split. A difference under the measured repeat spread is noise.

## 5. What this changes in the plan (POPNET_REVIEW proposals, updated)
- Proposal 1 (judge on held-out rows) is now backed by the tested guard: val-train gap with a measured tolerance,
  not 1e-6 on training rows. Build it as the tested guard, tolerance from the probe's own batch noise.
- Proposal 2 (the front) is the universal input system Andrew asked for, and it is unbuilt. Order from his words:
  train the front FIRST on the same picture at different scales, full resolution and colour, flower points as
  positions, views folded by attention, before depth. The HDC attempt is not a basis - it failed; a learned front
  that keeps the flower positions and binds position to value is the thing to build and measure against the conv
  stem's 85 percent on the same rig.
- New: merge/split/prune/sentinel edits and a growth penalty in the Eye's grow path (the tested controller had them;
  the owner's words name merge).
- New: repeats and seeds in the rate check; noise measured before any single comparison is believed.
- New: the one-node birth rule measured against the tested start sizes, on the same set, with repeats.

## 6. Andrew, 2026-11-07 07:03 - promotion and periods of change (his words, kept for every worker)
"The ascension of a node to the next level is the most fragile part of it, and was the part that I was not too sure of
myself without a training period to adjust for such a change. And there's no way to have a node concept inside of a
network be evolved to a next step without some sort of period of change in any concept that we might endure. So we
need to keep both of those into account."
What this means for the build: every structural edit (a new node, a promotion, a merge) gets a period of change in
which the node is not judged and not pruned; the period ends when the node's own change has settled (weights and
gate moving by no more than the measured noise), never at a count. A promoted node keeps its old place live until
the new one has settled and the guard reads no harm on held-out rows; then the old place is folded away; if it
never settles or reads harm it comes back down with nothing lost. A pair whose structure just changed is marked, and
the rate check and the component search do not read it as grown or settled until the period has ended. The tested
project's newborn gates at -4 ("earn their way open"), per-group cooldown and nursery budget were its half of this.
(07:00): the tag system and the Eye's design stand; the PopNet and the universal input are the two weakest fronts
and may change in how they work and in how they grow.

## 2026-11-07 07:48 (the universal input system, as intended - his words, given on being asked for them)
"The original intention was the input system, was a system that took the image and split it into 8 different images, each averaged off hour by pattern, offset by the angles of 3, then 5. The point was to have a holographic type of multiple projection system, basically the same image, that looks the same in every angle from whom this is pointed, but to have enough internal knowledge over those 8 images that you got one equal out to a deeper view on the actual reality of the system. Therefore, something that can be fed in from any scale and still have an inclination of where it came from."
(07:44) "I've been trying to let you all build yourselves. That was the point of me using the AI, to build the AI."

## 2026-11-07 07:49 (the universal input system - the centre)
"the mechanics were a contention point, because there was no good way to put them. But the average of Z circles, basically the overlapping of different dimensionalities angled from a centralized point, should have been enough. And that centralized point is the best inclination that you have from a universal centralized point, which is a good thing from programming. I mean, after all, if you don't have that, then you can't really extrapolate out in a reasonable way. That's why we can have spaceships that don't use the universe of themselves, and see the universe of what is there in video games."
Build note (Claude): the centre is the reference point everything is measured from; the circles at their angles and scales are overlapping views around it; their area averages are what is read; each value carries its angle, scale and offset from the centre. The mechanics left open are to be MEASURED as choices on the rig (projects/adaptive_layers_by_attention), against the conv stem on the same runs with repeats, not declared.

## 7. The toroid attempt (WARP2/projects/uhe, 2026-05/06) - what it was, what it measured, why it capped

What it is. A "torus" there is a circle. Every input value x in 0..1 is put on 16 circles at learned, increasing frequencies (point = cos 2*pi*f*x, sin 2*pi*f*x), sent through one linear map into 4096 numbers, and all positions are SUMMED into one unit-length vector (src/uhe/encoder/tori_encoding.py, tori_pipeline.py). The input was the raw FILE bytes (PNG/JPEG streams, every n-th byte for big files), the target was the decoded picture at 96x96. A learned "how many circles" head and a value-only attention head sat beside it.

What it measured (the only run on disk: runs/tori_sweep/tori_0016, 6 epochs). Best held-out "pixels within 0.05" was 45.3% at epoch 2, then it fell to 15% by epoch 6; the holographic (HDC) path beside it never passed 14.2%. The ~50% figure is a training-batch number. The count sweep over 4..512 circles never ran: its picker collapsed to "always 16", so only one size was ever trained. miniapex has no runs and imports these encoders; its builders would not even start as restored.

Why it capped (plain). (1) It threw position away: summing over positions makes two pictures with the same bag of byte values the same vector, so the decoder could only draw the mean picture - 40-50% of pixels is what a mean picture scores. (2) It was fed compressed bytes and asked for pixels; the histogram of a compressed stream says nothing about the picture. (3) One linear map and a sum over 36k terms into 4096 numbers with no address. (4) The "how many" and frequency heads had no reason to move. (5) No early stop; the best epoch was not kept.

Keep from it. The contract (any input -> one fixed vector, the rest of the net never changes). The value-to-circle map per cell (small, smooth, the increasing-frequency trick is sound) - applied per cell, never summed over cells. The angle idea, used properly: angle around the centre and ring number are literally points on circles; bind them to each cell's average instead of discarding them. Lessons: never sum without a position key; feed decoded pixels; store held-out per epoch and keep the best.
Drop from it: value-only attention, the count head and count picker, three graph nets to produce 18 scalars, the file-bytes path.

Memory correction: the old note "fixed-size 3D tiled tori ... replaced by HDC" is wrong in detail - these tori are 1-D circles, nothing is tiled, and in this tree the HDC path was the baseline the tori beat (45% vs 14%).

## 8. Outside universal input / adaptation systems, and how each maps to Andrew's centre + circles

What was found (numbers are the papers' own, on their own sets):
- Perceiver IO (DeepMind, 2021). Any modality in: every input element is a value plus a position code (Fourier features of its coordinates), read by cross-attention into a fixed set of latents. ImageNet 72.7% top-1 with learned 1-D positions only, higher with 2-D Fourier positions. Maps to: "any scale in, one fixed output"; the position code attached to every value is what tori lacked.
- Polar Transformer Networks (Esteves et al., ICLR 2018). A small net predicts the ORIGIN (centre) of the picture, the picture is re-sampled on a log-polar grid around it, then rotations and scale changes become plain shifts and an ordinary conv handles them. Rotated MNIST 0.89% error; SIM2MNIST (rotation+scale+translation) 5.4% error, beating spatial transformers and group-equivariant convs. Only global deformations; a predicted centre that is wrong hurts. Maps directly to Andrew's 07:49 "centralised point ... if you don't have that you can't extrapolate": the centre is predicted, then the circles around it make angle and scale into shifts.
- Foveated / log-polar retinotopy (2024-2025 studies of convnets on a log-polar sampling around a fixation). Rotation sweep accuracy is flat (rotations become shifts); zooms become shifts too; the cost is translation-sensitivity, fixed by predicting where to look (85.1% localisation in one study). Maps to: circles at angles around a centre at a run of scales is a log-polar sampling; the "8 views, 3 then 5 angles" are the angular rays of it.
- Steerable / circular-harmonic descriptors (Worrall et al. H-Nets 2017; Fourier descriptors). Reading a ring of area averages as a Fourier series over the angle makes the rotation a phase, so the same picture at every angle gives the same magnitudes - that is "looks the same from every angle it is pointed from" done in numbers. Maps to: the 8 views can be read as 8 phase-offset projections of one ring series.
- Any-resolution vision (NaViT 2023, ViTAR 2024). Patch sequences of any length with position codes; no resize. Maps to: "fed from any scale and still have an inclination of where it came from" - the inclination is the position code kept with each patch.
- Byte-level models (bGPT, MegaByte, BLT). One model over raw bytes of any file. They learn the format from huge data; a picture-first front should not try to decode files, which is what tori tried. Keep this for the universal (non-picture) input, not for the Eye's front.
- HRR / FHRR binding (Plate; Frady et al.). Role-filler binding of value x position into one vector, so a sum still keeps "which value was where". This is what holographic_input built and what tori left out; useful only with a position key.

What this says about the design (centre + overlapping circles at angles and scales, area averages, 8 views): it is a log-polar sampling with a predicted centre, read as circular harmonics. Three published lines (PTN, foveated retinotopy, H-Nets) each tested one piece of it and reported gains for rotation and scale; none tested the three together, and the known weaknesses are (a) a wrong centre, (b) losing fine detail far from the centre, (c) translation of the whole scene. So the rig must measure: centre prediction vs fixed centre; rings per scale (how much detail is lost); and whether the 8 views carry angle as a phase (harmonics) or as 8 separate stacks.

What to test on the rig (projects/adaptive_layers_by_attention; each a choice with a number, against the conv stem's 85.1% on CIFAR-10, same runs, repeats):
1. Centre: fixed middle / predicted by a small net (PTN way) / several centres. 
2. Circles: rings at 3 then 5 angle offsets; scales as a geometric run outward; area average per cell (tori lesson: per cell, never summed without its position).
3. What rides with each value: angle, ring (scale), offset from the centre, view index - as explicit numbers beside the value (Perceiver/NaViT way) vs bound into the value (HRR way).
4. Reading the 8 views: as one ring series with 8 phases (harmonics) vs 8 stacked sets.
5. Any scale in: train on the picture at several scales against the full-size target; score on sizes never seen.
Also the "rows vs raw pixels" standard: the Eye's current rows against the same stem on the raw pixels, so we know what the current front costs today.

## 9. The front rig, measured (2026-11-07, projects/adaptive_layers_by_attention/runs/front_rig/, CIFAR-10 test, 3 repeats each, 30 epochs, the baseline's loop)

The standard: conv stem, 1.03M parameters: 85.3% at the trained size (32); 71.6% shown at 24; 81.7% at 48. Shrunk to the circles' size (260k): 80.6% / 66.5% / 76.4%. Trained at mixed sizes (32/24/16), full size: 83.2% at 32, 80.0% at 20, 84.3% at 48.

The circles, step by step (every row a measured choice):
| what changed | 32 | 24 | 48 | params |
|---|---|---|---|---|
| fixed centre, 6 rings x 16 spokes geometric (ratio 1.5), 8 views, plain two-layer reader | 53.3 | 53.4 | 53.4 | 1.45M |
| + beside / bound (what rides with each value) | 53.7 / 53.8 | same | same | 3.8M / 1.45M |
| harmonic reading (series around the angle) | 40.6 | 39.2 | 40.5 | 2.1M |
| predicted centre, plain reader | 53.5 | 53.5 | 53.6 | 3.8M |
| grid reader (conv over ring x spoke, wrapping round the angle), 6x16 geometric | 62.7 | 62.0 | 62.7 | 295k |
| grid reader, 12x32 geometric ratio 1.5 | 61.9 | 60.6 | 61.6 | 295k |
| grid reader, 12x32 geometric, predicted centre | 62.0 | 60.8 | 61.9 | 298k |
| grid reader, 8 rings geometric ratio 1.25 | 66.3 | 64.3 | 66.0 | 295k |
| grid reader, 8 rings EVEN spacing | 65.8 | 64.5 | 65.7 | 295k |
| grid reader, 8 even, overlap 2.0 (was 1.5) | 64.5 | 63.7 | 64.5 | 295k |
| grid reader, 8 even, ONE view instead of eight | 63.6 | 62.8 | 63.7 | 289k |
| grid reader, 12x32 even | 71.0 | 65.5 | 70.4 | 295k |
| grid reader, 16x48 even | 73.1 | 65.2 | 71.8 | 295k |
| grid reader, 24x64 even (more cells than pixels) | 73.5 | 64.5 | 72.0 | 295k |
| grid reader, 16x48 even, trained at 32/24/16 | 70.8 at 32, 67.7 at 20, 70.8 at 28, 71.6 at 48 | | | 295k |

What the numbers say, plainly:
1. The reader matters more than anything else tried: the same circles went from 53% to 63% when their reader got neighbourhoods (conv over the ring x spoke grid). Conv against no conv was the apples-to-oranges Andrew warned about.
2. The flower was starving the picture. At ratio 1.5, 12 rings put six rings inside one pixel of a 32-pixel picture. Even spacing, or a gentler ratio, gave 4 points; more cells gave 7 more (65.8 -> 71.0 -> 73.1), then it stopped (24x64 = 73.5, no better than 16x48). A 32-pixel picture only has so much to read.
3. The eight views earn about 2 points over one view (65.8 vs 63.6). Overlap past 1.5 loses a point. Carried numbers beside/bound the value: nothing, once the reader knows the grid. The harmonic reading (throwing orientation away) loses 20 points on pictures that are not turned.
4. A predicted centre did nothing on CIFAR: the objects are already centred. It is not tested yet where it would matter (pictures with the object off to one side).
5. Steadiness across scale is the circles' real property: the coarse flowers barely moved between 24, 32 and 48 (the stem dropped 14 points at 24). As the flower got finer than the picture, the circles started losing at 24 too (73.1 -> 65.2), because cells finer than pixels read interpolation. Trained at mixed sizes the circles hold 68-72 across 20..48; so does the stem, at 80-84.
6. At matched size (about 260-295k parameters), the stem is ahead by 7 points at the trained size (80.6 vs 73.5), by 2 at 24 (66.5 vs 64.5) and by 4 at 48 (76.4 vs 72.0). The circles have not equalled the standard on CIFAR-10; they are closest where the scale changes.

What this means for the design (not a verdict - what to measure next):
- CIFAR-10 is the wrong size for this front. The design is "fed in from any scale"; a 32-pixel picture gives the circles nothing to average. The next measurement belongs on bigger pictures (the Eye's true-image frames, Hypersim depth frames, STL-10 at 96, or CIFAR upscaled is NOT it - that adds no detail), with the object sometimes off-centre so the predicted centre has a job.
- The small part that fed the larger one: even rings + grid reader + eight views is the circle front to carry forward; the log-polar run of scales only pays when the picture is big enough to hold the inner rings.
- What was in the outside work and is now confirmed here: the grid reader with wrap-round (PTN/foveated) is the piece that made the circles work at all; harmonic invariance costs when the task is not rotated (H-Nets found the same on upright data).
- Open: a run of scales INSIDE the grid reader (rings as a scale axis the conv can pool across) was not tried; the Eye's own rows against raw pixels (the rows-vs-raw standard) is still to do; promotion/period-of-change work on the PopNet is untouched by all this.

## 10. How our fronts stand against what research has tried, and what each of ours earned (2026-11-07 16:00)

Andrew's question (15:28): how do our systems compare to the standard universal input systems; is there anything that takes less data, gives more resolution, or has more mathematical basis that we are not looking at; and are we throwing away merit we gained from what we tested.

### The field, by what each front is FOR (numbers are the papers' own)
Less data:
- Fixed mathematical front + learned net (wavelet scattering, Mallat/Oyallon): CIFAR-10 with 100 training pictures 38.9% vs 34.7% for the plain net; 500: 54.7 vs 46.5; 1000: 62.0 vs 60.0; full set 93.1 vs 95.7. A fixed, provably stable front wins when data is short and costs 2-3 points when data is plenty.
- Symmetry built in (E(2)-steerable convs, Weiler & Cesa): rotated MNIST error 0.68% vs 2.87% plain; CIFAR-10 error 3.13 vs 3.87 at the same width; STL-10 (5,000 training pictures) error 9.8 vs 12.7. Knowing the symmetry in advance is worth data.
- Convolution plus attention at small size (CCT, Hassani et al.): CIFAR-10 from scratch 95.0% at 3.85M, 89.8% at 0.28M; a plain ViT at 85M gets 83%. Attention without a conv front starves on small data.
Any resolution:
- Continuous kernels (FlexConv, Romero et al.): trained at 16 px, tested at 32: loses 3.3 points with their regulariser vs 31.6 for a ResNet-44 (and 34.4 without the regulariser). The kernel is a function of position, so it re-samples at any size.
- Spectral kernels (Fourier Neural Operators, Kabri et al.): a CNN's accuracy "peaks at the resolution it was trained on"; the FNO holds across sizes, weaker below 112 px on Birds500. Kernels in frequency space are the same function at every size.
- Token merging + fuzzy positions (ViTAR): ImageNet 80.3% at 224, 83.1% at 1120 where DeiT falls to 16.4%, 80.4% at 4032 where others run out of memory.
Any input at all (one contract, any modality):
- Perceiver IO: every element = value + position code, cross-attention into fixed latents. ImageNet 72.7% with learned positions (no 2-D knowledge at all), 79.0% with 2-D Fourier positions, 82.1% with a conv front. 400 GFLOPs. Generality costs.
- Neural fields as the input (Spatial Functa): a flat global vector per picture got 68.3% on CIFAR-10; keeping a spatial grid of latents 90.3%. Same lesson as our toroid: one global vector with no address collapses.
- Pixels as a sequence (Mamba/S4 on 4x4 patches of CIFAR): about 85%, same as a small transformer; needs the patch grid, not raw pixels.
- Hyperdimensional / holographic (HDC, LeHDC): on raw CIFAR pixels in the tens of percent (that paper's table extraction is garbled; the order is right). Our holographic 20.6% sits where the field sits. HDC needs a feature front; it is not one.
- Random fixed front (random depthwise convs + linear readout): 76.4% on CIFAR-10 with 100,000 random kernels. A fixed random map is not nothing - it is about what our Eye's random 8x8 map should be worth with enough of it.
Centre-and-angle (our design's family):
- Polar Transformer Networks: predicted centre + log-polar + conv: rotated MNIST 0.89% error; SIM2MNIST 5.4% vs worse for spatial transformers.
- Foveated retinotopy (ResNet-101, ImageNet): log-polar around a fixation costs 4 points on upright pictures (74.3 vs 78.5) but under the worst rotation holds 76.4% vs 66.8%, under zoom-out holds 51% where Cartesian nets fall to chance, points at the object 85% vs 79% - and under the worst shift falls to 10.1% (a 67-point drop). Exactly our rig's shape: steady under scale, pays on upright centred pictures, fragile under shift.

### Where ours stand (CIFAR-10, section 9)
- Our conv stem is the field's small-ResNet: 85% at 1M params, 80.6% at 260k. The field's small nets do 90-93% with 0.3-0.7M (CCT 89.8% at 0.28M; FlexNet 92.2% at 0.67M; ResNet-44 90.9% at 0.66M) - with augmentation and 100-200 epochs. Our loop is plain (30 epochs, no augmentation), so our standard is honest but low; the gap to the field is training, not the front.
- Our circles (73.5% at 295k): below every learned front in the field at that size; ABOVE where the field's log-polar fronts sit relative to their Cartesian twins on upright pictures (-4 to -7 points) only once the flower was even and the reader had the grid. Its scale-steadiness matches what foveated retinotopy and PTN report.
- Our holographic/HDC (20.6%) and toroid (45% of pixels, then fell) are where the field says those ideas land without a position key.
- The Eye's random 8x8 map: the field's random-front number (76%) says a fixed random front can carry a lot IF it is wide; ours is 256 numbers from an 8x8 look - that is the thing to measure (rows vs raw pixels, still owed).

### Not throwing away what we earned
From the toroid: the one-contract idea (any input -> one fixed vector, nothing downstream changes) is Perceiver IO's and Functa's contract too - keep it. Learned increasing frequencies on a circle = Fourier features, the thing that took Perceiver from 72.7 to 79.0 - keep it, bound to position, never summed without it.
From holographic: binding value x position (HRR) is sound; the failure was file bytes and a flat vector. Spatial Functa's 68 -> 90 by keeping a grid says the fix is a grid of latents, not a flat one.
From the circles rig: (1) scale-steadiness by construction, confirmed in the field; (2) the grid reader with wrap-round is what makes a polar front work (PTN, retinotopy do the same); (3) even rings beat a run of scales when the picture is small; (4) eight views = +2 points; (5) orientation must not be thrown away on upright pictures (H-Nets and our harmonic both). Also what it DID NOT earn yet: the predicted centre and the run of scales were never given pictures where they matter.
From the Eye as built: nothing measured yet; the rows-vs-raw standard is the first thing owed.

### The leads with more mathematical basis that we are not using
1. Scattering (wavelet) front: provably stable to deformation, no training, wins when data is short (the Eye learns from few rows per class - this is our regime). Test: scattering front + our PopNet vs the random 8x8 map + PopNet on the same few-shot rows.
2. Steerable / equivariant convs: symmetry known in advance instead of learned from data; drop-in for the stem's convs. Test: E(2)-steerable stem on the same 30-epoch loop; the Eye's held-out before/after.
3. Continuous or spectral kernels (FlexConv / FNO): resolution-free by construction, and the regulariser is the whole trick. Test: FlexConv stem at 16 -> 32 on our loop against the circles' 24 -> 48 steadiness.
4. The circles as a log-polar sampler feeding a FlexConv/steerable reader (centre + scale-free kernel + symmetry): no paper has the three together; our rig can.
5. Spatial grid of latents (Spatial Functa / Perceiver with 2-D Fourier positions) as the "universal" contract for non-picture input - the byte-level toroid path, done with a position key this time.

### What to run next (in this order, each a choice with a number)
a. Rows vs raw pixels: the Eye's current front against the conv stem and a scattering front on the Eye's own few-shot rows (the standard we owe).
b. Few-shot curve on CIFAR-10 (100/500/1000 pictures per set): stem, scattering+stem, circles-even-16x48, steerable stem. Scattering's published curve beside them.
c. Off-centre pictures (STL-10 at 96, or true-image frames with the object shifted): predicted centre vs fixed, circles vs stem, with the shift attack the retinotopy paper used.
d. Resolution transfer the FlexConv way (train 16, test 32) for stem, FlexConv stem, circles.
Nothing in the Eye changes from any of this until the numbers are in front of Andrew.

## 11. What the Single Point of Truth project found (2026-11-08)

What SPOT found (its own files; the record stops 2026-08-02, 7 h into the last run, before its 10,000-example primary test): finding its figure was easy (own +0.81, void -0.90 by ~150 examples); the picture never re-formed - reform +0.76 equals a perfect drawing blurred 1-2 stroke widths (smear 2.4 stroke widths), a glow along the outline; it learned "a line is here", not the figure (unseen figure +0.35; 82 of 368 knew their own); training made it LESS specific than an untrained copy (-0.14), worst for the simplest figures; shape ordering +0.11 on medium surfaces and -0.10 on fine ones, hidden for a whole version by averaging; colour moved the score 7-27x more than shape until each picture was taught in two colours; 23 detectors combined were at chance telling figures apart (0.042 vs 0.0435) and their combined map worse than any one (-0.24 vs +0.35); busier figures need bigger pictures (14 px segment to 279 px hypercube6); the graded-negative arm (negatives graded by how unlike they are) was drafted and never run. The old KG shows the first Behemoth Eye plan (2026-08-06) made SPOT's checks the gates its models had to pass. Written as section 11 of design/plans/INPUT_AND_POPUP_KNOWLEDGE_2026-11-07.md.
