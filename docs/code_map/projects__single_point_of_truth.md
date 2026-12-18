# `projects/single_point_of_truth`

59 files of code (23,320 lines), 40 test files (6,766 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/single_point_of_truth/_retired_code/cutouts.py` (379 lines)

THE TWO NEW INGREDIENTS, as clean separate parts. cutouts/    an OBJECT and its true silhouette. cat_000.png is the object's pixels; cat_000_mask.png is 255 inside the object and 0 outside. No original background travels with it. materials/  uniform material photographs — one flat texture per file, nothing to recognise, just a surface. WHY THIS REPLACES THE OLD DATASET. The truth used to be a rectangular crop, so the training target said "+1 on this rotated square" and a large part of that square was scene background the model was being taught to call truth. Every per-pixel claim was measured against a box. With a real silhouette the target is the object's own shape, and the three regions of a scene — void, material, object — become separately measurable. SOURCES, and why these. nateraw/pascal-voc-2012   real photographs with per-class pixel masks.

- **Used by:** run_all.py / deep.py at startup; scene.py; tests.
- **Uses:** urllib, PIL, numpy; spot/data.py (_get retry helper).
- **User intention:** "We need things cut out of images and backgrounds ... clean separate parts ... We just need less than 100 of them so we just need a dataset of cut out labels and one of uniform backgrounds of materals."

### `projects/single_point_of_truth/_retired_code/gui_seven_tab.py` (807 lines)

THE SEVEN-TAB GUI, kept whole. Four of its tabs — Map, Champions, Learning, Runs — were built for the old node x batch SWEEP, and read runs/sweep/{config,cell,label}_report.jsonl and champions.json. Nothing writes those files any more. They drew "concept signal", "learned fraction", "mastery" and "label definable", none of which are measurements this experiment takes. They rendered empty and looked like results that had not arrived yet. Andrew: "we need to clean up the visuals and all of it. It all looks messy. It needs to be a clean test and give all of the data is simple clean terms." The replacement is three tabs — MASKS, GRID, NUMBERS. The drawing PRIMITIVES were not retired. The temperature ramp, the colour key, the fixed-zoom control and the photo blitter were carried across intact; they were the parts that worked.

- **Used by:** nothing. Retired 2026-07-26.

### `projects/single_point_of_truth/_retired_code/noise_line_families.py` (84 lines)

THE VOID FAMILIES THAT DRAW LINES, kept whole rather than deleted. `stripes` and `cellular` were in the void mixture for a good reason at the time: the void had to be the COMPLETE negative, so that "has orientation" and "has hard edges" could not by themselves say "this is not the truth". With a photographed object as the target that was the right call. The target is now the OUTLINE OF A PLATONIC SOLID, and Andrew's specification for the field it sits in is explicit — random in every way "that includes no lines". A void that draws oriented bands and straight Voronoi boundaries is putting the target's own primitive into the background, at an amount nobody chose. The pattern zone now carries the line structure instead, where its frequency is a declared parameter.

- **Used by:** nothing. Retired 2026-07-26.
- **Uses:** numpy (as it did when live).
- **User intention:** "the background that should be random in every way that includes no lines and the colors should be even in there randomness."

### `projects/single_point_of_truth/_retired_code/search.py` (714 lines)

_(no description in its header)_


### `projects/single_point_of_truth/_retired_code/spot/analysis.py` (451 lines)

The measures that lay out HOW/WHEN/IN WHAT CIRCUMSTANCE a single point of truth learns against the void, and what the VOID RATIO does. Two pieces: random_baseline — the same architecture UNTRAINED (a random network): its mem-void separation is the floor. A trained model that does no better than this has not learned (the prune criterion). circumstance_summary / void_ratio_effect — post-hoc rollups over the report rows: which factors learn, and what lowering the void does.

- **Used by:** battery.py (the sweep), gui.py, tests.
- **Uses:** torch (guarded, only in random_baseline); spot/{model,truth, negatives,augment,config}; numpy.
- **User intention:** "Lay out how and when and in what circumstance it learns against the void and what increasing or decreasing that void ratio does ... stop when it does no better than a random network."

### `projects/single_point_of_truth/_retired_code/spot/battery.py` (427 lines)

THE CLEAN SYSTEMATIC TEST. Node count and batch size are their OWN systematic axes (not a surrogate champion search): node smallest-first, batch by +1 (1,2,3,...). At EVERY (node, batch) cell, each factor config is trained as SEVERAL REPLICAS (different seeds) and AVERAGED — a single model is never a result; the true average over replicas is. Each config's replica fraction that beats its random-network null is its learned_fraction. After each cell the learned replica-models are the anchors for the label- definition test (do outputs define labels, with how few). Top configs ("champions") are reported as averages with spread, several of them.

- **Used by:** run_all.py, RUN_SPOT.bat, tests.
- **Uses:** spot/{config,train,analysis,labeling}; stdlib.
- **User intention:** "Batch by one, not a ladder. Node/batch separate from any champion search. Several of the same model for a true average — several champions, never one."

### `projects/single_point_of_truth/_retired_code/spot/capacity.py` (330 lines)

WHAT CAN THIS MACHINE ACTUALLY HOLD — measured on the real device, with a real training step, at each node count. WHY THIS EXISTS. The ladder was the string "1:1,4:2,13:4,13:1". Batch stopped at 4 because a 4 had been typed, not because anything ran out of memory. Nothing had ever asked the GPU a question. That is exactly the hard limit the project's Adaptive principle forbids: the number should come from the machine, and the design should make the constant unnecessary. HOW THE CEILING IS FOUND. The batch ladder (1, 2, 4 ... MAX_BATCH) is walked at each node count and the search stops at the first size that does not fit. Four details matter: A REAL STEP, NOT A FORWARD PASS. Peak memory is in the BACKWARD pass — the stored activations plus the gradient plus the optimizer state. A probe that only ran forward would report a ceiling roughly double the truth and OOM hours into the run.

- **Used by:** deep.py (builds the model ladder), tests.
- **Uses:** torch (guarded); spot/{config,model,balance}. Deliberately NOT compose/truth — see _try_batch on why the probe's data is synthetic.
- **User intention:** "Its batch size should go up to where the computer can handle and then increase node count ... let the batch hit the ceiling then when the node count changes set it back to one and then let it hit the ceiling, and do so for every node change."

### `projects/single_point_of_truth/_retired_code/spot/compose.py` (145 lines)

Scene builder — a thin bridge onto the project's `embed_in_void` (which floats the AUGMENTED truth at a random scale + position inside a genuinely larger random-pixel canvas, 128x128 by default). A POSITIVE returns the canvas AND the truth's footprint mask (from embed_in_void's metadata), so the per-pixel target is +1 exactly on the truth and -1 on the noise. A NEGATIVE is an all-random canvas of the same size (target -1 everywhere). No double-embedding — one canvas, the real footprint.

- **Used by:** train.py (samples + per-pixel targets), gui.py (viz), tests.
- **Uses:** numpy; spot/{config,determinism,augment}.
- **User intention:** "Keep it training on the image floating in a bigger random image."

### `projects/single_point_of_truth/_retired_code/spot/data.py` (293 lines)

The data step, as small as the test. The core experiment trains ONE image against VOID (random pixels) — so all we need are a few real images to serve as the single points of truth; a labeled probe set measures the premise, and a non-void pool supports only the void-ratio alteration. The core negative is generated void. Fetches a small CIFAR animal sample from the HF rows API. Every source image is sha-bound in the manifest.

- **Used by:** run_all.py, RUN_SPOT.bat, tests.
- **Uses:** (stdlib) urllib, json, hashlib, io; PIL.
- **User intention:** "It is a simple test ... train against a void negative, that is it."

### `projects/single_point_of_truth/_retired_code/spot/diagnose.py` (129 lines)

WHY IS IT STUCK — measured, not inferred. Runs a handful of steps at a few node counts and reports, per layer: the activation spread and the GRADIENT NORM. That distinguishes the two live hypotheses, which look identical from the outside: DEAD NETWORK   gradients ~0 at every layer. The map is constant because no signal survives the forward pass (e.g. GroupNorm over a single channel divides a near-constant feature map by its own ~0 std and emits zeros). Then no loss can help; the architecture has to change. SADDLE         gradients are healthy but cancel at the balanced point. Then the loss is fine and only symmetry-breaking is needed. It also prints the balanced loss's analytic gradient at the model's own output level, so a saddle is identifiable on sight.

- **Used by:** DIAGNOSE.bat (seconds, not days).
- **Uses:** torch; spot/{config,truth,compose,model,balance}.
- **User intention:** Two guesses at the collapse have now cost two runs. Measure it.

### `projects/single_point_of_truth/_retired_code/spot/gpu_compose.py` (318 lines)

A WHOLE BATCH, BUILT ON THE DEVICE. The torch counterpart of spot/compose.py — positives, negatives and their per-pixel targets, never touching the CPU and never crossing the bus. WHAT IT MIRRORS, deliberately, from the numpy path: - the truth is rotated into an EXPANDED box so no angle clips a corner, and the footprint is the rotated quadrilateral, not a bounding box - contrast and chroma are normalised to a TARGET drawn from one shared distribution, measured over the picture's own pixels only, so no photometric statistic identifies the truth (this is what closed a 0.768 AUC hue tell) - a negative is a mixed void, plain white noise, or a REAL photograph that is not the truth, augmented and embedded exactly as a positive is - every draw is counter-seeded, so a batch replays on this device WHAT IT DOES NOT PROMISE. Byte-identity with the numpy path.

- **Used by:** train.py (via the batch source), tests.
- **Uses:** torch; spot/gpu_noise.py.
- **User intention:** the GPU sat idle while the CPU spent ~11 ms per canvas. The work belongs where the compute is.

### `projects/single_point_of_truth/_retired_code/spot/gpu_noise.py` (278 lines)

THE VOID, ON THE DEVICE. A torch port of spot/noise.py. WHY. Measured on Andrew's RTX 5060, canvas generation costs ~11 ms EACH and does not fall as batch grows — 245 s to advance one 64-batch model by 178 steps, with the GPU idle the whole time. Threads do not overlap on that box, and processes are the wrong answer on Windows: PyTorch uses `spawn` there, and worker startup under spawn is a long-standing performance problem (pytorch#12831, pytorch#153594) that our 735 feeder rebuilds across the ladder would pay over and over. So the work moves to the device that is already sitting idle. Every family is a tensor operation — FFT spectra, interpolated lattices, site distances, sines — and none of it needed to be on the CPU in the first place. DETERMINISM, AND HOW IT CHANGES.

- **Used by:** gpu_compose.py; tests.
- **Uses:** torch; spot/noise.py (FAMILIES, ROUGH_FAMILIES — one registry).
- **User intention:** "look online for similar problems and look for a better fix" -> chose the GPU port over processes (bad on Windows) and over a cheaper CPU void.

### `projects/single_point_of_truth/_retired_code/spot/labeling.py` (310 lines)

THE PREMISE, measured. Each model is trained on ONE image vs the void; this reads its OUTPUT on many DIFFERENT labeled images. The MAIN question uses exactly one frozen model: can its single scalar output define the labels? `labels_definable` therefore begins at k=1. Curves for k>1 are combination continuations, never substitutes for the exhaustive one-model result.

- **Used by:** battery.py (the premise test), gui.py, tests.
- **Uses:** numpy; torch (in read_outputs); spot/{model,truth}.
- **User intention:** "If a single model trained with a single image can be trained to a point where its results on different images can be used to define labels ... and can it be done with as little of them as possible." Trained against the void.

### `projects/single_point_of_truth/_retired_code/spot/negatives.py` (58 lines)

The negative space. VOID with probability cfg.void_fraction (fresh random pixels — the rawest not-this, maximum entropy), else a NON-VOID real image from the pool padded with its own augment. Every draw is counter-seeded (replayable). Void is a system-wide factor, never a triangulation variable.

- **Used by:** train.py, evaluate.py, tests.
- **Uses:** numpy; spot/{config,determinism}.
- **User intention:** "The void ... just a factor that affected the entire system" · "new each time randomly generated pixels."

### `projects/single_point_of_truth/_retired_code/spot/phase.py` (165 lines)

ANDREW'S TWO VALIDATION POINTS, measured on UNSEEN images. The scalar concept measure (eta2) was inherited from a paper written before this went per-pixel, and it asks a question the literature says is blocked: recovering SEMANTIC CLASS from one image. Asano, Rupprecht & Vedaldi (ICLR 2020, arXiv:1904.13132) showed a single image with strong augmentation learns EARLY conv layers as well as millions of labelled images, but the deep-layer gap "cannot be closed". Our numbers match that exactly: localization ~+1.5 and reformation ~+0.3 (low-level, works), concept eta2 ~0 (semantic, blocked). So this module measures the per-pixel premise instead — the model as a MEASURE OF DIFFERENCE from its one image: POINT 1 — MEMORIZATION looks like a PURE WHITE SIGNAL. A memorizing model sees every image as itself: the map saturates hot across the whole probe.

- **Used by:** train.py (per-probe measurement), gui.py (readout), tests.
- **Uses:** numpy; spot/reform.py.
- **User intention:** "The point is to ... hit past the memorization phase into the thing being trained being treated as a concept so the model can act as a measure of difference from said image ... first the memorization which will probably see other images as itself so it will give a pure white signal ... in the end we should have an image that matches the image in the mask to a great degree but of different colors."

### `projects/single_point_of_truth/_retired_code/spot/pool.py` (81 lines)

THE IMAGE-NEGATIVE POOL — real photographs that are NOT the truth, loaded once and shared. WHY A REAL IMAGE HAS TO APPEAR ON THE NEGATIVE SIDE. Until now every negative was noise of some kind. That means "does this window contain natural image content at all" answered the training objective outright — the largest remaining shortcut in the setup, and a strictly easier question than "is this MY picture". The model can score +1 on any photograph and still be perfect on the training distribution. Putting real images in the negatives makes picture-vs-noise useless and forces the only question the paper is actually about: is this ONE picture here. WHY IT IS CACHED AND LOCKED. The prefetch feeder builds canvases on several threads, so a lazily-populated module global would be a race: two threads could both see it empty and both decode 30 PNGs, and a half-filled list could be read mid-write.

- **Used by:** compose.py (image negatives), tests.
- **Uses:** numpy, threading; spot/truth.py (load_truth).
- **User intention:** "what is trained as negative has that as well along with a normal white noise background and random image added as well to where it comes up some times."

### `projects/single_point_of_truth/_retired_code/spot/prefetch.py` (172 lines)

THE BATCH FEEDER — builds each step's canvases AHEAD of the step that needs them, on worker threads, so canvas generation stops being the thing the GPU waits for. WHY IT EXISTS. The void used to be one call to `uniform()` and cost nothing. It is now a mixture of several generator families per canvas (FFT spectra, fractal octaves, Voronoi cells) — deliberately, because a cheap void was the shortcut the model was solving instead of the picture. Measured cost: 11 ms per 192x192 canvas, which at batch 4 caps the run at ~8.6 steps/s of DATA ALONE regardless of how fast the GPU is. Over a week that is the difference between topping out near 10^6 steps and running well past it, and depth past the grok point is the whole point of the ladder. So the fix belongs here, not in a weaker void. WHY THREADS ARE SAFE HERE — AND WHY THIS DOES NOT BREAK THE DETERMINISM LAW.

- **Used by:** train.py (the inner training loop), tests.
- **Uses:** numpy, concurrent.futures; spot/compose.py.
- **User intention:** Chose "add prefetch first" over starting the week-long run, to buy back the depth the mixed void cost. The run must still hit well beyond the grok point, and every result must stay replayable.

### `projects/single_point_of_truth/_retired_code/spot/profile_run.py` (210 lines)

WHERE THE TIME ACTUALLY GOES, measured on THIS machine. WHY IT EXISTS. The run is slow and every explanation offered so far was an extrapolation from numbers measured somewhere else — a 2-core sandbox with no GPU. From that I concluded first that data generation was the bound, then that the prefetch was doing nothing in parallel. Both were arithmetic on a borrowed constant, and the second was wrong on its face: threads give 1.71x on two cores here, so they clearly do parallelise. A slow run has exactly four candidate causes and they call for opposite fixes, so guessing between them is worthless: CANVAS GENERATION     the CPU cannot feed the GPU. Fix: cheaper void, or more workers, or processes instead of threads. THE PREFETCH          workers exist but do not overlap (GIL-bound, or starved by torch's own threads). Fix: processes. THE GPU STEP          the model itself is the cost.

- **Used by:** PROFILE.bat (seconds, no side effects on runs/).
- **Uses:** torch (guarded); spot/{config,truth,compose,prefetch,model, balance,battery,train}.
- **User intention:** "it is running slow see what is up."

### `projects/single_point_of_truth/_retired_code/spot/reform.py` (122 lines)

THE END-STATE TEST — does the picture RE-FORM in the mask? The per-pixel score map is not merely a detector output. If the model has compressed the one truth into a concept, its map over the footprint should reproduce the STRUCTURE of what is actually there — the picture reforming inside the mask. This module measures how much of the image has re-formed. Three numbers, because one of them alone would lie: reform        Pearson r between the map and the image structure inside the truth's footprint. High = the map has the picture in it, not just a blob over its location. reform_null   the SAME correlation computed on pure-void canvases, where by construction there is no picture to re-form. This is the brightness/contrast shortcut's score: a model that merely tracks luminance correlates here too. reform_excess reform - reform_null. THE number.

- **Used by:** train.py (per-probe measurement), gui.py (readout), tests.
- **Uses:** numpy.
- **User intention:** "The end result in a perfect example would be the picture reforming with the mask and that should be tested for. That is the reason why we went per pixel."

### `projects/single_point_of_truth/_retired_code/spot/run.py` (42 lines)

One detector, one truth — for inspecting a single braid. The full experiment runs through spot.battery / RUN_SPOT.bat.

- **Used by:** a single-detector run (debugging / inspection).
- **Uses:** spot/{config,train}; (stdlib) argparse, json.

### `projects/single_point_of_truth/_retired_code/spot/truth.py` (35 lines)

THE single point of truth: one image, sha-bound to its source bytes, resized and normalized to [-1,1]. The sha rides every checkpoint and metric so no run can silently swap its truth.

- **Used by:** augment.py, train.py, evaluate.py, triangulate.py, tests.
- **Uses:** (stdlib) hashlib, pathlib; numpy; PIL (guarded).
- **User intention:** "A single image with a single label" — everything positive descends here.

### `projects/single_point_of_truth/_retired_code/train_old.py` (707 lines)

The BATCHED braid: one optimizer step = a mixed batch of `batch_size` positives (+1) and `batch_size` negatives (-1) in a single update — the paired signal that leaves the zero-attractor the 1:1 alternation sat in. The optimizer honors the internal factors (lr, momentum). Samples are ABSOLUTE-index addressed (resume-safe). Every checkpoint carries the config sha (all internal factors inside) and the truth sha. MEMORIZATION TRACKER: mem/void/nonvoid + t_memorize.

- **Used by:** run.py, battery.py, tests.
- **Uses:** torch (guarded); spot/{config,determinism,truth,augment, negatives,model}; (stdlib) json, pathlib, time.
- **User intention:** "Fix by training in batches ... account for learning rate ... test across all changeable factors."

### `projects/single_point_of_truth/spot/__init__.py` (5 lines)

_(no description in its header)_


### `projects/single_point_of_truth/spot/_retired_phase2/evaluate.py` (34 lines)

Single-detector similarity spectrum — score a probe folder with the one ratio, grouped by filename prefix. Kept for single-run inspection; the battery uses triangulate.cross_score for the ensemble picture.

- **Used by:** run.py, tests.
- **Uses:** torch (guarded); spot/{truth,config}; numpy.

### `projects/single_point_of_truth/spot/_retired_phase2/gates.py` (90 lines)

THE OBVIOUS STOPS: each concept gets a VALIDATE / NULLIFY / PENDING gate with its evidence number — memorization, batch-escape, triangulation (vs its own random-init baseline), needs-combination, semantic-recovery — so the cross-test yields several clear points of failure by construction.

- **Used by:** battery.py, gui.py, tests.
- **Uses:** (none — pure logic).
- **User intention:** "Obvious stops that will validate or nullify our concepts at that level."

### `projects/single_point_of_truth/spot/_retired_phase2/semantics.py` (72 lines)

Does signature space recover REAL meaning? A fixed taxonomy of the six animal labels (tree path distance) is correlated (Spearman) against the distances between label centroids in signature space, projected as a scatter — cat should sit nearer dog than frog.

- **Used by:** battery.py, gui.py, tests.
- **Uses:** numpy only.
- **User intention:** "Add in the thing from before to be analyzed and tested for and projected in a graph."

### `projects/single_point_of_truth/spot/_retired_phase2/triangulate.py` (185 lines)

Triangulation, measured on FROZEN detectors. Each detector is one anchored point of truth; an image's SIGNATURE is its vector of ratios across all of them. cross_score(use_checkpoint=False) scores the UNTRAINED random-init net = the step-0 baseline (understanding = lift over random features, not over chance). accuracy_vs_detectors sweeps 1..max models — one alone to the whole ensemble (a label is detected by a combination, never one).

- **Used by:** battery.py, gui.py, tests.
- **Uses:** numpy; torch (inside cross_score); spot/{model,truth}.
- **User intention:** "Use just one model as well ... test against one to the max amount. The models should be frozen ... a mapping of a change of features."

### `projects/single_point_of_truth/spot/_retired_surrogate_search/battery_surrogate.py` (1,125 lines)

THE MAIN TEST. Start at a single node and train ONE image against 100% generated void across the network's changeable factors. For each model: - compare against a RANDOM network (same architecture, untrained); - train every registered factor cell to a validation success gate or the absolute optimizer-step ceiling; 100% discrimination is memorization, not an endpoint; - screen every 2,000 steps on validation probes; - open an independent confirmation split once, and only for a frozen model that passes three consecutive strong validation checks; - control the final family of candidate tests with Benjamini-Hochberg; - save learned checkpoints for registered conditional fallbacks. Lower void and multiple-model analyses remain locked until the exhaustive one-model/pure-void family is complete and has no confirmed success.

- **Used by:** run_all.py, RUN_SPOT.bat, tests.
- **Uses:** spot/{config,train,analysis}; (stdlib) argparse, json, shutil, pathlib, dataclasses.
- **User intention:** Every clause of "it should first test a single node ... across the changeable factors ... stopped when no better than a random network ... any improvement should let it continue ... save the models ... test up to where it trains up to 100% with the augments."

### `projects/single_point_of_truth/spot/alarm_order.py` (222 lines)

THE FALSE ALARMS, GROUPED, BROKEN DOWN AND PUT IN ORDER - steps 2 to 5 of Andrew's five (BUILD_LOG 2776 kept each alarm, step 1). An alarm is how much a network taught one figure called an unseen figure its own. group     - figures whose alarms rise and fall together over every run and depth are one group: each figure is joined to the figure its alarms follow most closely, and the joined chains are the groups. Nothing is set: the alarms decide. break down - each figure's make-up is measured from its own geometry: its dimension, corners, edges, whether it is curved, and the corners of its outline as seen (the most common outline over turns). For each group, the parts every member shares with the taught figure are what that group's alarm is made of (the cube's outline is a hexagon: the hexagon shares the outline).

- **Used by:** `python -m spot.alarm_order <rows.jsonl> ...` (writes results/ALARM_ORDER.md); tests/test_false_alarms_are_grouped_broken_down_and_ordered.py.
- **Uses:** spot/solids.py (geometry, dimension, orientation_dimension, random_rotation, ALL_FIGURES - each figure's own measured make-up); the alarm rows written by state/diagnostics/kg35/pictures_ladder.py (alarm_by_figure, pictures, depth, truth); numpy; (stdlib) json, sys, itertools, pathlib.
- **User intention:** "Each one of those false alarms is a representation of what is there. It can be classified, it can be broken down, it can be synthesized. The same way, there are is. The main thing is we need to break things down and get things in order." (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.3).

### `projects/single_point_of_truth/spot/allocate.py` (103 lines)

_(no description in its header)_


### `projects/single_point_of_truth/spot/analysis.py` (437 lines)

THE ONLY PLACE ALLOWED TO SAY SOMETHING IS SIGNIFICANT. WHY IT EXISTS. v9 measures 132 cells against five headline numbers, at twelve depths each. That is 660 per-cell tests per rung. Under a complete null, 33 of them come back under p=0.05 every single time the report is drawn, and the report draws it after every cell. A person — or a model — scanning that grid for the biggest number WILL find one, and it will look exactly like a result. This is not hypothetical for this project. v8's shape ruler produced 44 cells under p=0.05 out of 1,152. Read cell by cell that is "44 models learned to grade by shape". Read correctly it is 3.8% against a null rate of 5% — fewer than chance, and the honest summary of the whole grid was "nothing here". The same grid ALSO contained a real effect, and it was found by aggregating, not by finding the best cell.

- **Used by:** report.py (the verdict block), deep.py (end of run), tests. Anything that wants to make an INFERENTIAL claim about a run.
- **Uses:** (stdlib) statistics, math; spot/report.py for row access.
- **User intention:** "Then resolve the two things" — the second being that 660 per-cell tests invite reading the best cell as a finding.

### `projects/single_point_of_truth/spot/augment.py` (399 lines)

The positive space: label-preserving transforms of the truth, then "truth is present" compositing at variable scale/location on fresh void. This teaches presence of the single north-star concept rather than only whole-frame resemblance. Every choice is counter-seeded and replayable.

- **Used by:** train.py, negatives.py, evaluate.py, tests.
- **Uses:** (stdlib) itertools, math; numpy; spot/{config,determinism}.
- **User intention:** "That picture and all possible augments ... an augmented image chosen at random between all kinds of augments that keep said label."

### `projects/single_point_of_truth/spot/balance.py` (131 lines)

THE FLUID BALANCE. Both sides are weighted: the truth's footprint is the POSITIVE side; the random background around it AND the whole random void canvas are the NEGATIVE side. Background outnumbers footprint about 6:1, which made "say -1 everywhere" very nearly optimal — the collapse we measured, parked at exactly the area-weighted best constant (-0.72). Two layers, both continuous: 1. INVERSE-FREQUENCY BASE. Weights come from the ACTUAL positive fraction of each batch, recomputed every step. Nothing is hardcoded: when the truth lands large the weights relax on their own, when it lands small they tighten on their own. The design removes the need for the limit rather than imposing one. 2. TENSION. A scalar in [0,1] that rises when the model is STUCK and loosens as it trains.

- **Used by:** train.py (per-step loss weighting), gui.py (readout), tests.
- **Uses:** (stdlib) math. NO torch, NO numpy — pure scalar math so the whole mechanism is testable without a GPU or a training run.
- **User intention:** "We should weight both sides. The random image and the random background as negative and the image as positive. We will just have the weights increase if it gets stuck and loosen as it trains. This should be a fluid system."

### `projects/single_point_of_truth/spot/complexity.py` (191 lines)

_(no description in its header)_


### `projects/single_point_of_truth/spot/config.py` (551 lines)

ONE frozen configuration. EVERY factor that shapes the experiment lives here — the training factors AND the internal parts of the model (learning rate, activation, normalization, optimizer momentum, init gain) — so a run is fully described by (config, truth image) and its sha256 IS its identity. Nothing about the model is implicit; every internal part is a named, controllable factor that the sweep can hold or vary.

- **Used by:** every spot module — it is the complete experiment description.
- **Uses:** (stdlib) dataclasses, hashlib, json.
- **User intention:** "Account for all the factors of the internal parts of the model. Account for learning rate ... test across all changeable factors with the node thing the same." n_nodes is the ISOLATION variable; the rest are factors.

### `projects/single_point_of_truth/spot/deep.py` (1,403 lines)

THE RUN. A grid of cells, advanced together, measured at every pass. THE GRID is nodes x batch x six generated figures spanning dimensions 1 through 5. Node and batch step by ONE because the question there is where behaviour changes, and doubling could only ever say "somewhere between 4 and 8". The third axis is an exact complexity ladder rather than a fetched image lottery. THE BUDGET IS STAGED. All 96 cells reach 10^4 positive examples at equal depth. One common node/batch architecture is then selected using only memorization and specificity—never either ruler—and its six complexity figures continue together to 10^5. This preserves the 1D-to-5D deep comparison while removing 90 redundant deep tracks. DEPTH. Memorization lands under 10^3, the grokking window opens near 10^5 and reaches parity near 10^6 (Power et al., arXiv:2201.02177). The full selected six tracks reach 10^5.

- **Used by:** run_all.py. There is ONE bat and it takes no arguments.
- **Uses:** spot/{config,solids,train,allocate,paths,report}.
- **User intention:** "lets make the grid self adaptive per step with the same ammount."

### `projects/single_point_of_truth/spot/determinism.py` (57 lines)

THE DETERMINISM LAW in one place. Randomness is confiscated, not merely reduced: every module that needs "chance" asks here for a counter-seeded generator, so the same step always produces the same bytes.

- **Used by:** model.py, train.py, negatives.py, augment.py, tests.
- **Uses:** (stdlib) os, random; numpy; torch (only inside harden()).
- **User intention:** "As little randomness as we can ... keep that in mind when deciding what internal parts to use."

### `projects/single_point_of_truth/spot/device.py` (117 lines)

Hardware accelerator and device allocation abstraction for training. Resolves compute device by executing a real kernel, and announces the compute hardware loudly at startup.

- **Used by:** train.py, regrade.py, deep.py (the startup banner). Nothing in this project may pick a device any other way.
- **Uses:** torch (guarded).
- **User intention:** "does it run on the gpu and is the bat ready to run"

### `projects/single_point_of_truth/spot/ensemble.py` (1,026 lines)

ALL EIGHT MODELS LOOKING AT ONE SCENE AT THE SAME TIME. EIGHT since 2026-08-02: the roster gained `circle` and `sphere`, the project's first curved figures. The sphere is the one whose reading is known in advance — its silhouette is identical under every rotation, so the angle ruler must read exactly zero on it. Nothing else on the roster can say what a broken angular measurement looks like. Every measurement in this project so far asks ONE model about scenes. But the design trains one model per figure, and Andrew's stated end state is an ensemble of single-concept models forming a multi-concept map — same concept one colour, background black. That map cannot be read from any single cell, so nothing in the run has ever looked at it. THE CHEAP DECISIVE QUESTION IT ASKS FIRST: DO THE MAPS DIFFER AT ALL?

- **Used by:** deep.py (interleaved after a cell, like regrade), report.py, tests/test_ensemble.py.
- **Uses:** numpy, torch (guarded); spot/{model,scene,reform,smear, solids,device,config}.py.
- **User intention:** "We should also do test with combined models." And 2026-07-24: an ensemble of single-concept models producing a multi-colour concept map, background black.

### `projects/single_point_of_truth/spot/expressible.py` (1,397 lines)

THE DUAL — CAPABILITY TO EXPRESS THE FORM IN THE PIXEL FIELD, READ FROM BELOW AND FROM ABOVE. TWO ARMS, TWO DERIVATIONS, AND THEY MEET. Neither is the other's mirror and neither is a rescaling of the other; they are limited by different things and they are computed from different facts. BOTTOM-UP   `express`. MEASURED, by rasterising. At small sizes the grid cannot carry the form — a cube and an octahedron are the same handful of pixels — and capability climbs as pixels are added. Limited by the GRID. This is an ACHIEVEMENT: it says what the raster demonstrably does hold. TOP-DOWN    `contain`. DERIVED, in closed form, no raster at all. Once the figure outgrows the frame the picture holds a FRAGMENT, and structure that is not in the frame cannot identify anything. Limited by the FRAME. This is an UPPER BOUND: it says what could at best still be there.

- **Used by:** motion.py (per-figure size floor and the trained band), scene.py (via motion), report.py, gui.py, tests/test_expressible.py, run_expressible.py.
- **Uses:** numpy; spot/{solids,determinism,paths}.
- **User intention:** "lets do a dual from a top down and expected bottom up of capability to express in the pixel field." "We will just have one at x and one at 10 x size. as a ratio of course" "add a soft search to infinity ... and if something falls outside of expected account for" / "wait 20 to 100" "lets also hve the pattern continue in 100 to 1000 and in that pattern from 10000 and so on ...

### `projects/single_point_of_truth/spot/figures.py` (377 lines)

THE PAPER'S PLATES, GENERATED FROM THE RUN'S OWN ROWS. Every number in this project reaches a person through REPORT.txt or the GUI, and neither can go in a paper. Figures drawn by hand from a printed table are figures that can disagree with the data, and this project has already been wrong three times about what its own numbers said. So the plates are generated from `rung_report.jsonl` and `ensemble.jsonl` directly, and regenerating them is the only way to change them. SVG, AND THAT IS A DEPENDENCY DECISION. This project depends on torch, numpy and Pillow, and the README says so in as many words. matplotlib is the obvious tool and it is a large new dependency for something the stdlib can do: an SVG is text, it is vector so it stays sharp at any print size, it diffs, and it needs nothing installed. The cost is that axes and ticks are written by hand below, once. DETERMINISTIC.

- **Used by:** run_all.py (written at startup and at the end of a run), tests/test_figures.py. Nothing imports it during training.
- **Uses:** (stdlib only) json, math, pathlib, statistics; spot/paths.py, spot/report.py for loading, spot/patterns.py for the swept axis.
- **User intention:** "is there anything more we can improve to include the paper."

### `projects/single_point_of_truth/spot/flat_kind.py` (101 lines)

FLAT BECAUSE SURE, OR FLAT BECAUSE EMPTY. Andrew (2026-12-08 22:35) reads a curve going flat as the point sought - all uncertainty ruled out. A network under weight decay went flat the other way: every weight pulled to nought, so it answers nothing about anything (BUILD_LOG 2767 notes). Each row is read as: empty  - every score is exactly what a network that answers nothing gives: finds 0.5 (chance), label, void and alarm 0. Not a number chosen: what a map of noughts scores. sure   - it tells everything apart with nothing left in doubt: it finds its figure in every taught and every new picture (finds 1.0), and scores void and unseen figures below nought. moving - anything else.

- **Used by:** `python -m spot.flat_kind <rows.jsonl> ...` (writes results/FLAT_KIND.md); tests/test_flat_because_sure_is_told_from_flat_because_empty.py.
- **Uses:** the rows written by state/diagnostics/kg35/pictures_ladder.py (taught/held finds and labels, void, alarms, by depth); (stdlib) json, sys, pathlib.
- **User intention:** "gone flat. That should be the real value we're seeking towards. Going flat means all of the uncertainty in the equation has been ruled out." (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.5).

### `projects/single_point_of_truth/spot/grade.py` (287 lines)

IS IT A RULER, OR JUST A BOUNCER. The premise says the model becomes a MEASURE OF DIFFERENCE from its one image — that things which are not the truth should be scored by HOW FAR they are from it. Everything measured before this asked yes-or-no questions: can it find its figure, does it leak onto an unseen one. A model that answers "not you" to a near-identical shape and to a wildly different one, with equal force, passes both and fails the premise. So this asks the ordered question: does the score fall off IN STEP WITH the distance? NOBODY DEFINES "DIFFERENT" — THE PICTURES DO. The distance between two shapes is measured from their own rendered wireframes, averaged over many orientations, as a rotation-free radial ink profile. This matters more than it sounds.

- **Used by:** train.py (the third measurement), report.py, gui.py, tests.
- **Uses:** numpy; spot/solids.py.
- **User intention:** "can you think of a stick like that" — after correctly rejecting the version where I picked what "different" meant and then checked whether the model agreed with me.

### `projects/single_point_of_truth/spot/gui.py` (1,513 lines)

SEVEN TABS. Nothing else. MASKS    the two scenes, big: training and test, each as scene / score map / zones. This is what gets asked for every single time. TRAINING every mask class batches draw, including all material scales. HISTORY  prior maps from retained measurement rungs for the active cell. COMPARE  the latest equal-depth cross-complexity dataset. FIELDS   one row per movement coordinate: isolated variants, bit cost, and the model's sensitivity when only that coordinate moves. GRID     the experiment as an experiment — six 4x4 node-by-batch matrices, one per figure, for each result. NUMBERS  the two numbers and the four levels for the live cell. WHY IT SHRANK FROM SEVEN. Four tabs — Map, Champions, Learning, Runs — belonged to the old sweep and read report files nothing writes any more.

- **Used by:** run_all.py.
- **Uses:** (stdlib) tkinter+ttk, json, time, pathlib; spot/{paths,report}.
- **User intention:** "we need to clean up the visuals and all of it. It all looks messy. It needs to be a clean test and give all of the data is simple clean terms."

### `projects/single_point_of_truth/spot/model.py` (218 lines)

SpotNet — per-pixel, fully convolutional, stride 1, in MAXIMAL UPDATE PARAMETRIZATION (muP). WHY muP, AND WHY IT IS NOT A DETAIL. n_nodes is the isolation variable of this whole experiment: the grid sweeps it and asks what changes. Under STANDARD parametrization the optimal learning rate SHIFTS WITH WIDTH (Yang & Hu, Tensor Programs V, arXiv:2203.03466), so a width sweep at one fixed learning rate does not measure width — it measures width tangled with how wrong that learning rate happens to be at each width. Any null result on the node axis would have been uninterpretable. MEASURED HERE, not just cited.

- **Used by:** train.py, regrade.py, gui.py, tests.
- **Uses:** torch (guarded); spot/config.py.
- **User intention:** "We need to get a higher view on this. Look online for the solution. Try to track it down to the math proofs that should direct us to the best result for our situation."

### `projects/single_point_of_truth/spot/motion.py` (481 lines)

EVERY VARIATION OF MOVEMENT IS ITS OWN FIELD. Movement used to be one lump called "augmentation" — one entropy number, one thing the model was supposed to be invariant to, and no way to ask WHICH movement it was failing on. That made a whole domain unanalysable: when a cell struggled, "the augmentation" was the answer, and it named five different things at once. So each variation is now a FIELD, and a field is three things together: 1. A COORDINATE. It has a value in every draw, stored by name, so a scene is a record rather than a side effect of an rng. 2. A COST. It has its own bit count, and those costs are not equal. Orientation is one canvas angle for the segment and the full SO(d) freedom for every higher-dimensional figure. 3. A MEASUREMENT. Because a scene is a record, one field can be varied with every other field held EXACTLY fixed.

- **Used by:** scene.py (draws and renders every figure through this), complexity.py (per-field bits), train.py (per-field sensitivity), report.py, gui.py, tests.
- **Uses:** numpy; spot/{solids,determinism}.
- **User intention:** "lets just have every varation of movement be a field to study." Following: "make sure all shapes rotate in only there dimensions." Every figure keeps its intrinsic dimension. The 1D segment has one necessary exception at projection: its axis is embedded at an angle in the 2D canvas, otherwise it is permanently horizontal and the lowest-complexity cell silently lacks an orientation field.

### `projects/single_point_of_truth/spot/noise.py` (394 lines)

THE VOID, MADE HARD TO BACK-TRACK. Measured on the previous run: the void was `uniform(-1,+1)` per pixel — WHITE noise, neighbour correlation -0.004, against natural images at +0.72 to +0.91. "Does this region have any spatial correlation at all" separated positive from negative perfectly, and that is a first-layer smoothness detector, not a concept. Separation kept climbing while structure match sat frozen at -0.21: the objective was being solved by a statistic with nothing to do with the picture. So the void now spans MANY generators, and each canvas MIXES several of them at random weights, at random spatial scales, with random per-channel coupling.

- **Used by:** compose.py (negatives + the field a positive floats in), augment.py (embed_in_void background), negatives.py, tests.
- **Uses:** numpy; spot/determinism.py (counter_rng).
- **User intention:** "We need to change the random to include all other noise types and more than one source of random and different sources combined. If we cant get true random we can at least make the back track to learn the generation more complicated."

### `projects/single_point_of_truth/spot/paths.py` (100 lines)

WHERE RUN STATE LIVES — one resolver, so code and state never share a directory and nothing writes into OneDrive during a run. WHY. The project tree sits on OneDrive. This run creates 80 directories at once and then writes a checkpoint, a metrics line and a viz snapshot into each of them, every rung, for days. On 2026-07-26 the first cell finished in 55.5 s and then nothing was written for over three minutes; scene cost was measured identical across all five solids, so the pause was not the work. OneDrive has already caused this class of failure in this tree twice — new-directory corruption (ERROR 267 / WinError 87), which is why APEX_LOCK_DIR exists, and stale truncated reads through the mount. So run state goes to LOCAL disk by default. The code stays where Andrew keeps it; only the churn moves. The resolved path is printed at startup so it is never a mystery where the numbers went.

- **Used by:** deep.py, train.py, run_all.py, gui.py, report.py, tests.
- **Uses:** (stdlib) os, pathlib.
- **User intention:** clean — "no data in programs will be left to interfere with new data", and code and state never share a directory.

### `projects/single_point_of_truth/spot/patterns.py` (327 lines)

THE SET PATTERNS — what replaced the photographed materials. A pattern is a surface with an EXACTLY KNOWN spatial frequency and no content: stripes, a grid, a checker, rings, dots. It is the ground the partner solid is drawn on, and together they are the MATERIAL zone, which the target scores -1. WHY PATTERNS AND NOT PHOTOGRAPHS. The photographed materials were meant to be featureless surfaces and were not: all forty files came back as repeating weaves — braided, knitted, interlaced, honeycombed — measuring 0.60 to 0.89 on periodicity, with folds and strands that are exactly the short oriented segments a first layer responds to. They fed the model the same simple features the target is made of, scattered in places that mean nothing.

- **Used by:** scene.py (the MATERIAL zone), gui.py, tests.
- **Uses:** numpy.
- **User intention:** "instead of material we will use set patterns with a different platonic solid projection on it. Both with the random background as before."

### `projects/single_point_of_truth/spot/photos.py` (203 lines)

THE MODELS LOOKING AT REAL PHOTOGRAPHS, WHILE THEY TRAIN. Everything this experiment trains on and every scene it is measured on is GENERATED — wireframes, declared-frequency surfaces, mixed-family void. Nothing in the run has ever shown a model a photograph, so nobody has been able to watch what the per-pixel map does with real texture as depth increases. That is what this is for. THIS PRODUCES NO SCORE, AND THAT IS DELIBERATE. A photograph has no target mask. There is nothing to be right about, so there is no AUC, no excess, no p-value, and nothing here ever reaches a row, a report or a test. It is a LOOK, not a measurement. Every other number in this project earns its place by having a proven endpoint beside it — a location-only map reads 0.00, a generic-edge map reads 1 — and a photograph can offer neither. That distinction is load-bearing.

- **Used by:** train.py (_write_viz, once per measured rung), gui.py (PHOTOS tab), tests.
- **Uses:** numpy, torch (guarded), PIL (guarded); photos/ in the project.
- **User intention:** "I just want to see the models do a test on a regular image to see what that looks like. It should be a complicated of a image as can be found." And then: "I told you I want to see it in the training put it in there with 5 other pictures."

### `projects/single_point_of_truth/spot/reform.py` (446 lines)

DOES THE PICTURE RE-FORM IN THE MASK. THE MEASUREMENT THIS PROJECT WAS MISSING. Everything else here reduces the per-pixel score map to ONE NUMBER and then asks questions of that number: does it rise on the figure, does it leak onto an unseen figure, does it fall off with shape distance. Session 20260727T115113 answered the last of those over 1,152 measurements and the answer was exactly nothing — grade_p median 0.49, 3.8% under 0.05, which IS the null distribution. A scalar cannot carry a shape. If the model has learned the figure, the evidence is in the MAP, and nobody was reading the map. WHAT IT ASKS. Inside the figure's own extent — and ONLY inside it — do the stroke pixels outscore the empty pixels? Restricting to the extent is the whole point, because it removes the easy half of the problem.

- **Used by:** train.py (the fifth measurement), report.py, gui.py, tests.
- **Uses:** numpy; spot/zones.py (auc, zone ids), spot/scene.py (LABEL).
- **User intention:** "The ideal end state is THE PICTURE RE-FORMING IN THE MASK. That is why this project went per-pixel, and it MUST be tested for ... a map that merely marks the truth's LOCATION scores 0.00 and deserves no credit." Restored 2026-07-30 after the file was lost in the v8 rewrite.

### `projects/single_point_of_truth/spot/regrade.py` (369 lines)

RUN THE RULER OVER MODELS THAT ARE ALREADY ON DISK. Every rung of every cell is saved as weights (train.py writes <cell>/models/step_*.pt), so a measurement invented later can still be applied to training that already happened. That is the whole reason those snapshots exist, and this is the first thing to cash them in. WHAT IT PRODUCES. One row per saved snapshot, written to runs/regrade.jsonl in the project tree: the cell, the step, the ruler score, its p-value, and the same score for an untrained net of that shape. So the question "when did it start grading, if ever" can be asked of the whole trajectory at once rather than only of the live cell. IT IS INTERLEAVED, NOT A GATE. The first version ran the whole backfill before training started: on an existing tree that is ten to twenty minutes during which the real work has not begun and nothing is on screen.

- **Used by:** run_all.py, at startup, automatically. NOT a separate entry point — there is ONE bat and everything runs from it.
- **Uses:** torch; spot/{paths,config,model,scene,grade,report}.
- **User intention:** "DO NOT SEPRATE THE BATS EVER THE PROGRAM SOULD ONLY HAVE ONE THAT IT RUNS FROM BUILD THAT INTO THE FIRST BAT AND HAVE IT SHOW UP IN THE GUI"

### `projects/single_point_of_truth/spot/report.py` (726 lines)

THE ONE PLACE THAT DECIDES WHAT A RESULT LOOKS LIKE. THE EXPERIMENT IS A GRID, SO IT IS SHOWN AS A GRID. 96 cells scrolling past as one line each is not a result anybody can read; the question is "where in node x seed x complexity does anything happen", and that is a picture, not a list. One 4x4 matrix PER TRAINING FIGURE — eight of them since circle and sphere joined the roster — answers it at a glance. THE COUNT IS NEVER WRITTEN DOWN. SOLID_ORDER and SHORT both follow solids.TRAIN_FIGURES, because a copied roster has now gone stale in five separate places in this codebase. THE GRID IS NODES x SEEDS, one matrix per figure, with the seed spread printed beside every row. Batch was the second axis through v8 and is retired: across 1,152 measurements it moved no headline by more than the noise of a single cell.

- **Used by:** deep.py (console), gui.py (the GRID tab), tests.
- **Uses:** (stdlib) json, pathlib; spot/{paths,solids}.
- **User intention:** "we need to clean up the visuals and all of it. It all looks messy. It needs to be a clean test and give all of the data is simple clean terms." And earlier: "It should only have 2."

### `projects/single_point_of_truth/spot/run_all.py` (252 lines)

The generated-figure experiment behind one door. The GUI opens immediately while a worker resumes the adaptive node x batch x complexity grid. Nothing is downloaded.

- **Used by:** RUN_SPOT.bat.
- **Uses:** spot/{config,deep,device,ensemble,figures,gui,paths, expressible,motion}; (stdlib) threading, pathlib.
- **User intention:** "a simple test ... run from a bat."

### `projects/single_point_of_truth/spot/scene.py` (759 lines)

THE FOUR-ZONE SCENE. Every canvas is built from named regions and the region of every pixel is known exactly — not estimated, not eroded from a damaged mask, but generated: VOID     the random field. Isotropic, evenly coloured, NO LINES. PATTERN  a set pattern of declared frequency: the surface. PARTNER  the outline of a DIFFERENT generated figure. It is a training negative on void and an unseen figure on the test surface. LABEL    the outline of the TRAINING figure. The only +1 in training. WHY A FOURTH ZONE. Andrew asked for three levels — void, material, label. PARTNER is split out of the material because it is the level that decides the question. A model that has learned "there is a line here" scores the partner's strokes exactly like the label's. A model that has learned the FIGURE scores them like the pattern.

- **Used by:** train.py (batches), zones.py (evaluation), gui.py, tests.
- **Uses:** numpy; spot/{noise,solids,patterns,determinism}.
- **User intention:** "For the training target we are going to use a outline of a platonic solid against the background to where the pixels of the solid outline are the positive ... Then instead of material we will use set patterns with a different platonic solid projection on it. Both with the random background as before."

### `projects/single_point_of_truth/spot/smear.py` (340 lines)

HOW BLURRED IS THE RE-FORMED PICTURE — the readable scale for `reform`. WHY THIS EXISTS. On 2026-07-30 Andrew looked at the live mask and said the account he had just been given did not fit it. It did not. `reform` was reading +0.77 across 185 rows and was being reported — by me, and by `report.verdict` — as the picture re-forming. Fed a PERFECT wireframe deliberately blurred, `reform.read` returns: cube:  r=0 1.000   r=1 0.992   r=2 0.935   r=3 0.831   r=4 0.714 r=6 0.551   r=8 0.429   r=12 0.225  r=16 0.153 Every live figure sat at 2-6 px equivalent, mostly 3-4, against a stroke 2-4 px wide. The map was the wireframe smeared by about one to two stroke widths — a glow along the edges, which is what was on the screen. THE ENDPOINTS DID NOT CATCH IT AND COULD NOT. `reform` carries two proven controls on every row: a location-only map reads 0.00, a perfect map reads 1.00.

- **Used by:** train.py (_measure, beside reform.calibration), report.py (headline, grids, verdict), tests/test_smear.py.
- **Uses:** numpy; spot/reform.py (extent, read, reformed_map), spot/scene.py (LABEL, via reform).
- **User intention:** "What you just said does not fit the mask I am watching." Then: "Then lets correct this."

### `projects/single_point_of_truth/spot/solids.py` (961 lines)

THE TRAINING TARGET IS NOW GENERATED, NOT FETCHED. Five platonic solids, projected to 2D and drawn as an OUTLINE. The pixels of that outline are the positive; nothing else is. No download, no dataset, no crop, no silhouette to repair, and no resolution to lose — every figure is rasterised at the canvas's own resolution, so "do not shrink them in the slightest" is satisfied by construction rather than by a setting somebody has to remember. WHY THIS IS THE RIGHT INSTRUMENT.

- **Used by:** scene.py (both zones), patterns.py, train.py, deep.py, gui.py, tests.
- **Uses:** numpy; spot/determinism.py (counter_rng).
- **User intention:** "For the training target we are going to use a outline of a platonic solid against the background to where the pixels of the solid outline are the positive ... This will give us known points of complexity ... This way there will be no way that the outside factors of selection of data can change the result."

### `projects/single_point_of_truth/spot/train.py` (1,415 lines)

TRAIN ON ONE GENERATED FIGURE, MEASURE FINDING, SPECIFICITY AND GRADING. A step is a batch of scenes. A POSITIVE is the truth figure's wireframe on the random void, target +1 on the stroke pixels and -1 everywhere else. A NEGATIVE is the PARTNER figure on the same kind of void, a bare declared- frequency pattern, or bare void. Every negative pixel is -1. THE NEGATIVE IS WHAT MAKES THIS AN EXPERIMENT. The partner is the closest edge-count control. Cube against octahedron is the exact matched pair: same edge count, colour and stroke distributions, with matched total ink. So "there is a line here" cannot answer that cell; only arrangement can. THE MEASUREMENT IS THREE RESULT NUMBERS AND FOUR LEVELS. See spot/zones.py. MEMORIZATION is the truth solid on bare void — scenes it has never seen, but the same kind of scene it trained on.

- **Used by:** deep.py, tests.
- **Uses:** torch (guarded); spot/{config,determinism,solids,scene,zones, balance,model}.
- **User intention:** "This will give us known points of complexity and that combined with the increase of the batch and node size by one and with repeats should give us clear and concise data on what happens up to memorization and then what and how it evolves as it trains further."

### `projects/single_point_of_truth/spot/zones.py` (249 lines)

THE ONLY MEASUREMENTS. Two things, read off four zones. 1. finds_image — CAN IT POINT AT THE FIGURE. AUC of the pixel score, LABEL pixels against everything else. 0.5 is chance by construction. IT IS ALWAYS REPORTED BESIDE AN UNTRAINED CONTROL. An untrained network of the same architecture is not at 0.5: it responds to whatever pixel statistics the figure happens to have, and it measured 0.523 on one figure and 0.452 on another with a spread of 0.07 across seeds. Without that control a trained 0.51 reads as "learning" when it is a fresh net, and it did — a whole grid was read that way on 2026-07-26. The trained number alone is not evidence. See train.py:_untrained_baseline. 2. solid_separation — DOES IT GIVE DIFFERENT FIGURES DIFFERENT VALUES.

- **Used by:** train.py (the only evaluation), gui.py, tests.
- **Uses:** numpy; spot/scene.py.
- **User intention:** "This will give us known points of complexity ... clear and concise data on what happens up to memorization and then what and how it evolves as it trains further."

## Tests

- `projects/single_point_of_truth/_retired_code/test_scene_shortcut_photographic.py` - THE GUARD THAT SAVED THIS PROJECT TWICE, carried over to the new scene.
- `projects/single_point_of_truth/_retired_code/tests/test_capacity.py` - THE LADDER MUST BE MEASURED, NOT TYPED. The run reached batch 4 and stopped, and it stopped because the model list was the literal string "1:1,4:2,13:4,13:1" — a 4 someone typed. Nothing had ever asked the GPU what it could hold.
- `projects/single_point_of_truth/_retired_code/tests/test_difference_ordering.py` - THE PREMISE'S OWN MEASURE, guarded.
- `projects/single_point_of_truth/_retired_code/tests/test_gpu_shortcut_parity.py` - THE GPU PATH INHERITS NOTHING. It re-earns every guarantee. The torch canvases are NOT byte-identical to the numpy ones and never could be — different interpolation, different FFT, different RNG.
- `projects/single_point_of_truth/_retired_code/tests/test_model_alive.py` - THE DEAD-NETWORK TRIPWIRE.
- `projects/single_point_of_truth/_retired_code/tests/test_no_shortcut.py` - THE SHORTCUT TRIPWIRE — the one measurement that decides whether a run means anything. The per-pixel objective asks the model to mark WHERE the picture is inside a bigger canvas.
- `projects/single_point_of_truth/_retired_code/tests/test_prefetch.py` - THE DETERMINISM GUARD ON THE FEEDER. Moving canvas generation onto worker threads is only safe because every canvas is a pure function of its counter — nothing is drawn from a shared, advancing generator.
- `projects/single_point_of_truth/_retired_code/tests/test_spot.py` - 
- `projects/single_point_of_truth/tests/conftest.py` - 
- `projects/single_point_of_truth/tests/test_allocate.py` - THE THREE PROMISES THE ALLOCATOR MAKES, each guarded. CONSERVED  a pass spends exactly the budget a uniform pass would have.
- `projects/single_point_of_truth/tests/test_analysis.py` - THE INFERENCE RULES ARE THEMSELVES TESTED.
- `projects/single_point_of_truth/tests/test_balance.py` - 
- `projects/single_point_of_truth/tests/test_checkpoint_identity.py` - 
- `projects/single_point_of_truth/tests/test_colour_twins.py` - COLOUR TWINS CHANGE THE COLOUR AND NOTHING ELSE.
- `projects/single_point_of_truth/tests/test_common_depth.py` - Cross-complexity comparisons are equal-depth before adaptation.
- `projects/single_point_of_truth/tests/test_device.py` - 
- `projects/single_point_of_truth/tests/test_ensemble.py` - THE COMBINED-MODEL READING, PINNED AT BOTH ENDS. `owner_share` is the ensemble's headline: on a scene containing figure X, how often does X's own model outscore all five others on X's own strokes.
- `projects/single_point_of_truth/tests/test_every_module_imports.py` - THE ROT TRIPWIRE.
- `projects/single_point_of_truth/tests/test_expressible.py` - THE DUAL SCALE CURVE, AND THE FOUR DEFECTS IT ALREADY HAD. Every test in the second half of this file is a defect that was live and was caught by building the curve rather than by reasoning about it.
- `projects/single_point_of_truth/tests/test_false_alarms_are_grouped_broken_down_and_ordered.py` - Figures whose alarms rise and fall together are one group; each figure's make-up is measured from its geometry (the cube's outline has 6 corners, as the hexagon's does); the group that fires at the fewest pictures comes first; and what a firing figure shares with the taught one is named as a candidate concept of it.
- `projects/single_point_of_truth/tests/test_figures.py` - A FIGURE THAT DISAGREES WITH ITS DATA IS WORSE THAN NO FIGURE. These plates go in a paper, so the failure that matters is not a crash — it is a plate that renders beautifully and plots the wrong thing.
- `projects/single_point_of_truth/tests/test_flat_because_sure_is_told_from_flat_because_empty.py` - A row of exactly the scores a network of noughts gives is empty; a row that finds every taught and new picture and scores void and unseen figures below nought is sure; a run whose last step moved least is steady.
- `projects/single_point_of_truth/tests/test_grade.py` - THE MEASURING STICK HAS TO BE MEASURED FIRST.
- `projects/single_point_of_truth/tests/test_gui_draws.py` - THE GUI SMOKE TEST — every drawing path executed, with no display. WHY IT IS NEEDED.
- `projects/single_point_of_truth/tests/test_it_actually_learns.py` - THE TEST THAT WAS MISSING, AND ITS ABSENCE COST A WHOLE RUN. Forty-nine tests checked that the scene is built correctly, that no cheap statistic leaks, that every canvas replays, that the panels draw, that the budget is conserved.
- `projects/single_point_of_truth/tests/test_mask_history.py` - Every measured rung keeps its masks beside its model snapshot.
- `projects/single_point_of_truth/tests/test_motion.py` - 
- `projects/single_point_of_truth/tests/test_mup.py` - THE COORDINATE CHECK — the standard verification that a muP implementation is actually muP, and the thing that must pass before any result on the node axis is worth reading. WHAT IT DOES.
- `projects/single_point_of_truth/tests/test_no_undefined_names.py` - THE TRIPWIRE for undefined names.
- `projects/single_point_of_truth/tests/test_pattern_scale.py` - Material fineness is a named, balanced, recorded experimental variable.
- `projects/single_point_of_truth/tests/test_photos.py` - THE PHOTOGRAPHS ARE A LOOK, AND THE CODE HAS TO KEEP THEM THAT WAY.
- `projects/single_point_of_truth/tests/test_rotation_dimension.py` - EVERY SHAPE ROTATES IN ITS OWN DIMENSION AND NOWHERE ELSE.
- `projects/single_point_of_truth/tests/test_runtime_efficiency.py` - 
- `projects/single_point_of_truth/tests/test_scale_and_placement.py` - SCENE VERSION 11 — SCALE SPANS 1 px TO THE WHOLE CANVAS, AND THE FIGURE MAY LEAVE THE FRAME. Two of these tests guard failures that would be INVISIBLE in the data. `test_no_wraparound` is the important one.
- `projects/single_point_of_truth/tests/test_scene_solids.py` - THE GUARDS ON THE GENERATED SCENE.
- `projects/single_point_of_truth/tests/test_smear.py` - THE SMEAR SCALE MUST ROUND-TRIP, AND MUST REFUSE WHERE IT CANNOT READ. `spot/smear.py` exists because `reform` had two proven endpoints and an unlabelled middle, and the middle was read as the top.
- `projects/single_point_of_truth/tests/test_surface_sweep.py` - THE SURFACE AXIS IS IN PIXELS, AND THE CROSSOVER IS A NUMBER.
- `projects/single_point_of_truth/tests/test_the_run_actually_runs.py` - THE ENTRY POINT IS EXERCISED, NOT ASSERTED. THE GAP THIS FILLS, AND IT COST A FALSE ALL-CLEAR. On 2026-08-02 the whole suite passed — 378 tests — and `spot.train.train` crashed on its first call with `ValueError: unknown solid ''`.
- `projects/single_point_of_truth/tests/test_training_mix_cycle.py` - Every negative and material scale is guaranteed during training.
- `projects/single_point_of_truth/tests/test_void_has_no_lines.py` - THE VOID MUST NOT CONTAIN STROKES, and the colour draw must be even. The training target is now a wireframe.
