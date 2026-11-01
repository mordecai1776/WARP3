# WARP/projects/SINGLE_POINT_OF_TRUTH/CLAUDE.md
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/CLAUDE.md
#  Used by   : EVERY model/agent that touches this project, before any edit.
#  Uses      : BUILD_LOG.md (what changed and why),
#              docs/FINDINGS_V8.md (what the data says),
#              docs/WHITE_PAPER.md (THE PAPER, rewritten 2026-08-01 for v9).
#  Description:
#    The read-first pointer. This file exists because a model worked this
#    project for days without ever opening the white paper sitting in docs/,
#    and shipped a shallow restatement of the study back to its author.
#    It was rewritten on 2026-07-30 because it had itself gone stale: §4 pointed
#    at four files that no longer existed, which is the same failure one level
#    up.
#  User intention (Andrew 2026-07-25):
#    "Make something to point models to it in the project."
# ============================================================================

# READ THIS BEFORE TOUCHING ANYTHING

## 0. Where the truth is, in order

1. **This file** — the current protocol and Andrew's standing corrections.
2. **`BUILD_LOG.md`** — every change and its reason, newest at the bottom.
   2,500+ lines. Read the last two entries at minimum.
3. **`docs/FINDINGS_V8.md`** — what the last full run actually measured. v9 is
   built from it; do not re-derive it from a conversation summary.
4. **`docs/ANALYSIS_PLAN.md`** — what may be CLAIMED, frozen before the run.
   One primary test, one corrected secondary family, everything else
   exploratory. Read it before calling any number significant.
5. **`docs/WHITE_PAPER.md`** — THE PAPER, rewritten 2026-08-01 to describe the
   protocol actually being run. It is no longer a trap. Results are
   deliberately absent while the run is live; §6 says only what each outcome
   would mean. The old v5 protocol (CIFAR, a frozen champion, a 64,800-point
   surrogate search) is kept whole at `docs/_retired/WHITE_PAPER_v5.md` — read
   it for the reasoning, never for the design.

A directory listing costs one command. Do not infer the design from the source
and do not work from a summary.

## 1. What this is, in one paragraph

One network is trained per-pixel on ONE generated figure — its wireframe
floating at random scale, position, orientation, colour and stroke width on a
random void — against generated negatives. The question is not whether it can
detect the figure (it can, by 147 examples). The question is whether it becomes
a MEASURE OF DIFFERENCE from that figure: whether response is ordered by how
different something looks, and whether that ordering strengthens with depth.

## 2. Andrew's corrections — these win over anything in the white paper

- **Random cannot be memorized.** Void is inexhaustible and will eventually
  present every local feature a natural image would. It is the COMPLETE
  negative, not a weak contrast. This is why ONE image against random is
  sufficient, and it defuses the paper's "natural-image shortcut" concern.
- **There is no champion.** The paper's single frozen champion is wrong for
  this study. The purpose is to test across every adjustable thing; the
  selection that exists is a BUDGET DEVICE, per node width, and no ruler
  result is allowed to influence it.
- **The dependent variable** is the correlation between similarity of outputs
  and HOW MUCH IT TRAINS, mapped over ascending complexity and node width.
- **THE IDEAL END STATE IS THE PICTURE RE-FORMING IN THE MASK.** That is why
  this project went per-pixel and it MUST be tested for — `spot/reform.py`.
  A map that merely marks the truth's LOCATION scores 0.00 and deserves no
  credit. This is asserted as an exact equality on every measured row and in
  `tests/test_reform.py`.
- **Per-pixel supervision**, not the paper's scalar head. Training stays a
  per-pixel target (+1 on the footprint, −1 on background). Andrew,
  2026-07-24: "train on the image as it has been, just how it is presented
  needs to change."
- **The loss weights BOTH SIDES, fluidly.** Inverse-frequency from each batch's
  real positive fraction, plus a tension that rises on collapse. **Tension must
  never ride the class weights** — that was tried and it merely MOVED the
  basin (best constant −0.72 → +0.60, and the model followed it there).
  See `spot/balance.py`.
- **Rotation is a full turn** in the figure's own dimension, plus flip.

## 3. Standing rules

- **Never average away the individual model. One model is never a result.**
  This rule was in force through all of v8 and v8 broke it: the grid builder
  enumerated FIGURES into a variable called `r` and wrote it into a row field
  called `replica` while running each cell exactly once. 1,167 rows advertised
  a replicate axis that did not exist. `seed_index` is the real one now, and
  `tests/test_common_depth.py` guards it.
- **Determinism is law.** All randomness from `spot/determinism.counter_rng(
  seed, counter, stream)`. Never a global RNG. Never `hash()` on a stream name
  — Python salts it per process, and that broke replay once already.
- **Nothing frozen where it should vary.** Training samples, displayed samples
  and probe placements must all vary; held-out probe sets must not. A literal
  counter needs a comment justifying it.
- **Nothing stale may pose as live.** `runs/error.txt` is cleared at startup;
  the GUI refuses a `viz.json` older than the window; the untrained-baseline
  cache is keyed on a measurement-protocol number so a cache written before a
  measurement existed cannot silently drop that measurement's control. Two
  exchanges were lost to versions of this.
- **`py_compile` and `import` DO NOT catch a missing import.** Run
  `py -3.11 -m pytest tests/` — `tests/test_no_undefined_names.py` is the
  tripwire that does.
- **NEVER READ A CELL.** 132 cells x 5 measures is 660 per-cell p-values per
  rung, ~33 of which fall under 0.05 under a complete null. v8 produced 44
  "significant" cells out of 1,152, which is 3.8% against a null rate of 5% —
  fewer than chance. `spot/analysis.py` is the only module permitted to say
  something is significant, and `docs/ANALYSIS_PLAN.md` fixed what it may say
  before the run started.
- **TWO PROVEN ENDPOINTS BRACKET A MEASUREMENT. THEY DO NOT PARTITION IT.**
  `reform` carried a location-only control at exactly 0.00 and a perfect
  re-formation at exactly 1.00 on all 185 rows, both passing, and its middle
  was still read as its top: +0.77 was reported — by a model and by
  `report.verdict` — as the picture re-forming, when a perfect wireframe
  blurred by 3–4 px scores the same and the stroke is 2–4 px wide. Nothing
  caught it except Andrew looking at the mask and saying it did not fit.
  Before trusting a number between two endpoints, ASK WHAT ELSE PRODUCES THAT
  VALUE. `spot/smear.py` is that question made permanent for this one.
- **THE OBJECTIVE HAS NO GRADATION IN IT.** Every negative is taught the
  identical `-1` regardless of how near it is — octahedron 5.25 from the cube,
  segment 10.68, bare void — so the premise asks an ordering to emerge from a
  loss that flattens it. This is not a bug; it is what makes the question
  "does difference EMERGE" rather than "can it be taught". But it means a flat
  ruler is the default, and a null there is a finding about the OBJECTIVE, not
  only about the network. See `docs/GRADED_NEGATIVE_ARM.md`.
- **WHERE COMPONENTS CAN DIFFER IN SIGN, THE MEAN IS NOT A SUMMARY.** The v8
  shape ruler read +0.113 on a medium surface and -0.103 on a fine one, and the
  pooled average of the two was reported as "null" for the whole of v8. That is
  the third destructive average this project has been caught by. Before
  reporting an aggregate, check whether its parts disagree.
- **THE DEVICE IS PROVEN, NEVER ASSUMED.** `torch.cuda.is_available()` reports
  that a driver was found, not that this build can launch a kernel — APEX has
  already lost time to a pip resolution that swapped in `torch 2.12.1+cpu`,
  where the only symptom was slowness. `spot/device.py` runs a real matmul and
  reads the result back, and `run_deep` prints the answer before it trains.
  Nothing else in this project may pick a device; a test enforces that.
- **Every trained number carries an untrained control.** A fresh network sits
  at neither 0 nor 0.5 on any of these measures. A whole grid was read as a
  finding on 2026-07-26 before the control was run.
- **Dehydrate, never delete.** Runs are sha-named and resumable; moving a run
  aside is fine, deleting it is not.
- **Changing what a scene or a positive MEANS bumps `scene_version` /
  `augment_version`** in `spot/config.py`. It has already happened once that
  the meaning changed, the sha did not, and eight configs resumed weights
  learned from different data while reporting as if nothing were wrong.

## 4. Where things are

| path | what |
|---|---|
| `RUN_SPOT.bat` | the one human entry point. No arguments, ever. |
| `spot/deep.py` | THE RUN SHAPE, in named constants at the top |
| `spot/train.py` | one model's training loop and every probe |
| `spot/reform.py` | **the end-state test — does the picture re-form** (exact and registered) |
| `spot/smear.py` | **how blurred that re-formation is**, in the figure's own stroke widths |
| `spot/ensemble.py` | all six models on one scene — do the maps differ at all |
| | CONCEPT tab = scenes; PICTURES tab = every combination on every photograph |
| `spot/analysis.py` | the ONLY module allowed to call something significant |
| `spot/photos.py` | real photographs during training — a LOOK, never a score |
| `photos/` | the images that tab shows; drop any in, they appear next rung |
| `docs/ANALYSIS_PLAN.md` | what may be claimed, frozen before the run |
| `docs/GRADED_NEGATIVE_ARM.md` | DRAFT protocol — negatives targeted by distance. Not registered, not built. |
| `spot/figures.py` | the paper's plates, SVG, generated from the rows — deterministic |
| `spot/grade.py` | the shape ruler, and why "different" comes from the pixels |
| `spot/zones.py` | the zone readings, AUC, false-alarm ratio and its controls |
| `spot/scene.py` | scenes, colour twins, target maps |
| `spot/solids.py` | every figure, the training roster, and `ANGLE_ARM` |
| `spot/motion.py` | the five movement fields and their isolated studies |
| `spot/balance.py` | the fluid both-sides loss weighting |
| `spot/report.py` | the one place that decides what a result looks like |
| `spot/paths.py` | why run state is NOT in this OneDrive tree |
| `spot/device.py` | the ONLY thing that picks a device, and it proves it |
| `spot/allocate.py` | evidence-weighted budget after the common depth |
| `docs/FINDINGS_V8.md` | what the last full run measured |
| `_retired_code/`, `spot/_retired_*` | kept, not deleted. Read before reviving. |

## 5. If you are about to change the experiment

Say which measured number motivates it. Every v9 change traces to a specific
v8 result, and `BUILD_LOG.md` records which. A change that cannot name its
evidence is a preference, and this project has twice fitted noise by treating
a preference as a finding.
