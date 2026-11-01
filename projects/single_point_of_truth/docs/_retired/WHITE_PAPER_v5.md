<!-- RETIRED 2026-08-01. This is PROTOCOL VERSION 5 and it describes a study
this project no longer runs: CIFAR photographs, a single frozen champion, and a
64,800-point surrogate search over a registered factor space. It is kept whole
because the REASONING is still worth reading and because this project dehydrates
rather than deletes. For what is actually run, see ../WHITE_PAPER.md (v9).
Do not cite anything below as the current design. -->

# Can a Single-Image, Void-Trained Network Recover Unseen Class Structure?

## A preregistered multi-fidelity study of memorization, delayed generalization, and scalar label geometry

**Principal investigator:** Andrew DeWayne  
**Protocol version:** 5  
**Status:** Preresults protocol and living manuscript  
**Last protocol revision:** 23 July 2026  
**Implementation:** `APEX/WARP/projects/SINGLE_POINT_OF_TRUTH`

## Abstract

This study asks whether a neural network trained to recognize the presence of
one natural image across transformations, locations, and scales within
random-pixel context, contrasted only against generated random-pixel noise,
can later organize unseen natural images by semantic class through a single
scalar output. The central claim is deliberately stronger than
one-class discrimination: memorizing the training image and rejecting noise is
only a precondition, whereas success requires class structure on images whose
labels never enter optimization. If such learning occurs, the mechanistic
hypothesis predicts that it begins after a prolonged memorization plateau as a
grokking-like reorganization of outputs on unseen images.

The registered factor space contains 64,800 one-model, pure-noise
configurations across model width, batch size, learning rate, momentum,
activation, normalization, initialization gain, truth image, and replicate.
Protocol version 5 searches this space with a preregistered multi-fidelity
design. Forty-eight space-filling configurations and sixteen configurations
selected by a bootstrapped neural outcome surrogate train to 10,000 steps.
Sixteen are promoted to 100,000, four to 300,000, and exactly one prospectively
selected champion to 1,000,000 steps. Promotion uses measured outcome-vector
utility, late-learning trend, and factor-space diversity.

Repeated validation measurements train the search controller and are explicitly
non-inferential. After the champion identity is frozen, it is evaluated once
on an independent CIFAR-10 test-split confirmation set. The primary result
requires at least 95% leave-one-out label accuracy and a matched permutation
value of \(p \leq 0.01\). Because exactly one frozen champion is confirmed,
there is one primary confirmatory test rather than an FDR-controlled family.
Failure supports a negative conclusion about the registered search procedure
and budget, not every untested point in the 64,800-configuration space.

Fallbacks remain locked until the pure-void search and champion confirmation
are complete. This document specifies the protocol before valid version-5
results are available; it does not claim that the proposed generalization
occurs.

**Keywords:** one-class learning; instance discrimination; delayed
generalization; grokking; permutation testing; adaptive data analysis;
representation learning

## 1. Research question

Let \(f_\theta(x) \in [-1,1]\) be a convolutional network with one scalar
output. The network is optimized using:

- one natural image \(x_0\) and deterministic, label-preserving
  presence-in-context augmentations of \(x_0\), with target \(+1\); and
- independently generated uniform random-pixel images, with target \(-1\).

The primary question is:

> Can a single trained model's scalar outputs on unseen natural images define
> their semantic labels substantially better than chance?

“Void” is an operational term in this study. It means an image whose normalized
pixels are sampled as independent uniform random values. It does not mean an
absence of input, and the experiment makes no philosophical claim about
nothingness, meaning, or consciousness.

### 1.1 Memorization and label learning

The study distinguishes two events:

1. **Truth-versus-void memorization.** Augmented descendants of \(x_0\) receive
   positive outputs while fresh random-pixel inputs receive negative outputs.
2. **Label learning.** Unseen images sharing a semantic label receive
   sufficiently similar scalar outputs, and different labels receive
   sufficiently separated outputs, to support held-out label recovery.

Perfect truth-versus-void discrimination is a milestone, not the experimental
endpoint. Training continues after memorization because delayed generalization
may arise substantially later than training-set fit.

### 1.2 Secondary objective: detect weak, persistent progress

The primary premise remains binary and confirmatory: a single model either
meets the registered independent label-recovery rule or it does not. A
secondary exploratory objective asks a different question:

> Does any configuration show small but persistent movement toward label
> geometry before full grokking, and which registered factors strengthen,
> preserve, or suppress that movement?

This objective retains effects far below the 95% primary threshold. It is
intended to distinguish cumulative feature learning from an isolated lucky
validation check and to test whether emerging structure survives continued
training on fresh void samples. It cannot substitute for the main premise,
unlock fallbacks, or turn a failed confirmation into a success.

### 1.3 North-star scalar hypothesis

The conceptual mechanism is that sufficiently deep learning of one image can
compress its invariant content into a single reference concept—a “north
star.” The scalar output is then hypothesized to act as a learned coordinate
relative to that reference. Unseen images with similar relationships to the
north star should receive similar outputs, allowing semantic labels to emerge
as groups at related scalar distances.

The output is not assumed to be a mathematically calibrated metric. “Distance”
here means an empirical ordering induced by \(f_\theta(x)\). The primary test
asks whether that ordering is sufficiently stable and label-aligned to define
unseen classes.

This mechanism requires learning “the truth is present in the image,” including
when it is small or peripheral. Training only on transformed whole frames can
instead learn a broader holistic resemblance rule. Protocol version 5
therefore embeds the transformed truth at varying scales and positions within
fresh void context from the first optimizer step.

## 2. Relation to prior work and prior-derived expectations

The experiment sits at the intersection of one-class learning,
self-supervised representation learning, architectural image priors, and
delayed generalization. It is intentionally more data-starved than standard
methods in each area. The comparison is therefore useful mainly for deriving
plausible mechanisms, failure modes, and controls; no cited method establishes
the present premise.

### 2.1 One-class learning and the missing population

Deep one-class methods learn a support or boundary for a target distribution.
Deep SVDD is a representative formulation
([Ruff et al., 2018](https://proceedings.mlr.press/v80/ruff18a.html)).
DROCC makes the relevant assumption especially explicit: the target class is
treated as lying on a locally low-dimensional manifold that is sufficiently
sampled by the available normal examples
([Goyal et al., 2020](https://proceedings.mlr.press/v119/goyal20c.html)).

The present study supplies only one natural source image. Its augmentations
sample a transformation orbit around one instance, not the natural variation
of an entire semantic class. This creates a strong prior reason to expect
truth-instance invariance before class invariance. Recovering the truth
image's own class would already be stronger than ordinary memorization;
recovering a stable six-class ordering would be stronger again.

### 2.2 What the void can teach

Noise-contrastive estimation frames learning as discrimination between data
and an auxiliary noise distribution. Its behavior depends materially on that
distribution
([Gutmann and Hyvärinen, 2010](https://proceedings.mlr.press/v9/gutmann10a.html);
[Ceylan and Gutmann, 2018](https://proceedings.mlr.press/v80/ceylan18a.html)).
More recent analysis likewise treats the selection of effective noise as a
nontrivial design problem
([Chehab, Gramfort, and Hyvärinen, 2022](https://proceedings.mlr.press/v180/chehab22a.html)).
Contrastive representation studies also find that the number and coverage of
negative examples affect what concepts become identifiable
([Ash et al., 2022](https://proceedings.mlr.press/v151/ash22a.html)).

Independent uniform pixels are deliberately the purest operational void in
this protocol, but they are also far from the distribution of natural images.
The binary task may therefore admit an easy solution: detect broad natural
image statistics and assign most natural inputs a positive score. Research on
frequency shortcuts shows that image classifiers can rely on the easiest
distinctive frequency characteristics, and that capacity or augmentation
alone need not remove the shortcut
([Wang et al., 2023](https://arxiv.org/abs/2307.09829)).
Consequently, successful truth-versus-void discrimination does not by itself
predict semantic organization among natural images.

### 2.3 Augmentation as the main source of invariance

Instance discrimination shows that treating augmented views of natural
instances as related can produce transferable structure
([Wu et al., 2018](https://openaccess.thecvf.com/content_cvpr_2018/html/Wu_Unsupervised_Feature_Learning_CVPR_2018_paper.html)).
SimCLR further demonstrates that augmentation composition, batch size, and
training duration materially affect learned representations
([Chen et al., 2020](https://proceedings.mlr.press/v119/chen20j.html)).
Few-shot anomaly work has directly examined augmentation under one- and
few-image scarcity and finds method-dependent effects; combining more
augmentations does not necessarily improve performance
([Zhang et al., 2023](https://openaccess.thecvf.com/content/CVPR2023W/VISION/papers/Zhang_What_Makes_a_Good_Data_Augmentation_for_Few-Shot_Unsupervised_Image_CVPRW_2023_paper.pdf)).

These findings support applying augmentations from the first optimizer step,
as this protocol does. They do not guarantee semantic learning: an
augmentation teaches only the invariances embodied by that transformation.
An overly narrow grid encourages instance memorization, while an overly broad
grid can erase or distort class-preserving evidence. The augmentation family
is therefore part of the substantive hypothesis, not merely a training
convenience.

### 2.4 Architecture and the scalar bottleneck

Deep Image Prior demonstrates that convolutional architecture can encode
useful low-level image regularities without population-level pretraining
([Ulyanov, Vedaldi, and Lempitsky, 2018](https://openaccess.thecvf.com/content_cvpr_2018/papers/Ulyanov_Deep_Image_Prior_CVPR_2018_paper.pdf)).
That supports a possible pathway from one image to nontrivial visual
similarity, but it predicts low-level structure more directly than semantic
category structure.

The single output dimension is a severe but deliberate bottleneck. It is not
logically incapable of representing six labels: six class centroids can be
ordered along one line. However, conventional multi-class representation
geometry is normally higher-dimensional. Neural-collapse analyses, for
example, describe \(C\)-class means as a rank-\(C-1\) simplex under standard
supervised objectives
([Zhou et al., 2022](https://proceedings.mlr.press/v162/zhou22c.html)).
Self-supervised systems can also lose useful dimensions through dimensional
collapse
([Jing et al., 2022](https://openreview.net/forum?id=YevsQ05DEN7)).
The present scalar is an intentional extreme rather than a claim of optimal
representation dimension.

### 2.5 Why training continues after memorization

Grokking establishes that test generalization can emerge long after training
fit in controlled algorithmic settings
([Power et al., 2022](https://arxiv.org/abs/2201.02177)).
Later image-classification experiments associate delayed generalization with
late changes in representational geometry
([Zheng et al., 2024](https://openreview.net/forum?id=1ae108kHk2)).
This evidence makes prolonged post-memorization observation scientifically
reasonable. It does not imply that every memorizing model will eventually
generalize, and the published settings still contain substantially more task
information than one natural image contrasted with uniform noise.

### 2.6 Expected outcome hierarchy

Prior work suggests four outcomes, ordered from least to most evidential:

1. **Natural-image shortcut.** The model memorizes the augmented truth image
   and rejects uniform noise, then gives broadly similar positive outputs to
   most unseen natural images. Label accuracy remains near its permutation
   null because within-label variation is not smaller than between-label
   variation. This is the principal expected null pattern.
2. **Nonsemantic scalar organization.** Outputs vary systematically with
   brightness, color, contrast, texture, spatial frequency, or pixel-level
   similarity to the truth image. CIFAR-10 labels may correlate with some of
   those properties, producing above-chance label recovery without evidence
   of semantic mechanism.
3. **Truth-class generalization.** Unseen images from the truth image's own
   class receive distinguishable scores, even if the remaining five classes
   do not form stable separate groups. This would be a meaningful one-class
   result but would not satisfy the primary six-label claim.
4. **Stable multi-class scalar geometry.** Within-label outputs become
   consistently similar, class centroids remain separated and temporally
   stable, and the effect survives the independent confirmation set,
   multiplicity control, truth-image changes, and seed replication. This is
   the registered positive result and would be the most surprising outcome.

Accordingly, a transient validation spike is not interpreted as learning.
The evidential signature sought is a persistent reduction in within-label
spread relative to between-label spread, followed by untouched confirmation.

### 2.7 Why the factor grid matters for grokking

Recent work reports grokking-like phase transitions in practical convolutional
image classifiers and proposes local input-output complexity as a progress
measure
([Humayun, Balestriero, and Baraniuk, 2024](https://proceedings.mlr.press/v235/humayun24a.html)).
Other results show that explicit or implicit regularization, depth, and data
selection can induce, suppress, or amplify grokking
([Notsawo Pascal Junior, Dumas, and Rabusseau, 2025](https://proceedings.mlr.press/v267/junior25a.html)).
These results motivate treating grokking as a dynamical regime affected by
training conditions, rather than waiting for an unexplained favorable draw.

The registered factors provide mechanism probes:

- width tests whether a minimum capacity is required;
- learning rate and momentum test whether update scale and accumulated
  direction affect entry into or retention of a feature-learning regime;
- batch size tests gradient-noise and negative-coverage effects;
- activation and normalization test signal propagation and stability,
  especially in the smallest networks;
- initialization gain tests whether starting scale changes the delay between
  memorization and representation reorganization; and
- truth image and replicate test whether apparent progress is image-specific
  or initialization-specific.

These are hypotheses for interpreting the learned response surface, not
preregistered causal conclusions. Adaptive sampling does not produce a
balanced factorial estimate. Factor effects are therefore descriptive
surrogate relationships and require targeted follow-up contrasts before
receiving a causal interpretation.

## 3. Hypotheses and registered decision rule

### 3.1 Primary null hypothesis

\(H_0\): The one frozen champion selected by the registered one-model,
100%-void adaptive search does not recover labels on the independent
confirmation set beyond the preregistered threshold.

### 3.2 Primary alternative hypothesis

\(H_1\): The prospectively selected one-model, 100%-void champion produces a
frozen scalar output that meets both confirmation criteria:

1. leave-one-out nearest-centroid accuracy \(\geq 0.95\);
2. matched-label permutation \(p \leq 0.01\).

The confirmation set remains sealed throughout search. The champion identity
is written before its final 1,000,000-step continuation and before the single
confirmation evaluation.

### 3.3 Scope of a negative result

The registered adaptive procedure is considered unsupported when:

- all four search rungs are complete;
- the single champion has reached 1,000,000 steps;
- interrupted or errored promoted candidates have been resolved; and
- the champion misses either independent confirmation criterion.

An unfinished sweep is “incomplete,” not a failed premise.

### 3.4 Mechanistic hypothesis: post-memorization grokking

The registered accuracy rule tests whether label structure exists. The
mechanistic hypothesis predicts when and how it should appear:

1. the model first reaches truth-versus-void memorization;
2. training remains in a prolonged post-memorization regime with little or no
   label recovery;
3. a grokking-like transition begins, during which unseen-image outputs
   reorganize;
4. within-label output spread falls relative to between-label centroid spread;
   and
5. label accuracy rises and remains high across consecutive checks.

Under this hypothesis, the onset of learning is the sustained reorganization
in steps 3–5, not the earlier attainment of 100% discrimination. The
transition may be abrupt or may occupy several validation intervals. A single
accuracy spike is insufficient because permutation noise can create isolated
high checks.

The protocol does not assume that grokking must occur. If no sustained
transition appears by a candidate's assigned rung, that observation guides
promotion but is not treated as proof of permanent failure. Trend and
factor-space-diversity promotions protect some potential late learners. If the
final champion shows no transition by 1,000,000 steps, the registered adaptive
procedure records no confirmed grokking.

### 3.5 Secondary hypotheses

The exploratory analysis evaluates three subordinate hypotheses without
changing the primary decision:

1. **Weak-progress hypothesis.** Before a full transition, some configurations
   produce a small positive shift above their matched permutation null.
2. **Retention hypothesis.** Genuine partial learning persists across multiple
   validation intervals and fresh void batches, whereas chance structure is
   brief and has unstable class-centroid ordering.
3. **Factor-regime hypothesis.** The magnitude, persistence, or onset of weak
   progress differs systematically across registered model and optimizer
   factors.

No single secondary threshold is designated as a discovery boundary.
Direction, persistence, trajectory shape, replication, surrogate uncertainty,
and the candidate's selection route are reported together. Any causal claim
motivated by these patterns requires a newly registered balanced follow-up
experiment.

## 4. Data

The study uses CIFAR-10 images accessed through the Hugging Face datasets rows
service. Six animal categories are included: bird, cat, deer, dog, frog, and
horse.

| Role | Source split | Count | Used for optimization? | Reused? |
|---|---:|---:|---:|---:|
| Truth images | CIFAR-10 train | 6 total | Yes, one per model | Yes |
| Validation probes | CIFAR-10 train | 12 per class; 72 total | No | Every 2,000 steps |
| Confirmation probes | CIFAR-10 test | 12 per class; 72 total | No | Once per validation candidate |
| Non-void negative pool | CIFAR-10 train | 30 total | Fallbacks only | Yes |

Every downloaded image is recorded with its source row and SHA-256 digest in
`dataset/manifest.json`. Validation and confirmation images occupy separate
directories and separate CIFAR-10 source splits. The confirmation set is not
scored for models that fail the validation screen.

## 5. Model and optimization

### 5.1 SpotNet

SpotNet is a deterministic convolutional network. For registered node level
\(n\), its three convolutional widths are:

\[
\max(1,\lfloor n/4 \rfloor),\quad
\max(1,\lfloor n/2 \rfloor),\quad n.
\]

Each convolution uses a \(3 \times 3\) kernel, stride 2, and padding 1.
Optional GroupNorm and a registered activation follow each convolution.
Global average pooling feeds a one-unit linear head followed by `tanh`.
Consequently, the measured representation is exactly one scalar in
\([-1,1]\).

All convolutional and linear weights use seeded Xavier initialization.
GroupNorm scales initialize to one and biases to zero. SGD is used with the
registered learning rate and momentum. Checkpoints include model parameters,
optimizer state, cumulative step, configuration hash, truth-image hash, and
determinism metadata.

### 5.2 Training examples

Every optimizer step contains \(B\) positive and \(B\) negative examples.
Positive examples are augmented descendants of the single truth image.
Negative examples in the primary experiment are fresh uniform random-pixel
images. Mean-squared error targets are \(+1\) and \(-1\), respectively.
Augmentation begins at the first optimizer step.

A fresh void image is a new training example, not a model reset. Each factor
cell initializes SpotNet exactly once; all later batches update the same
parameters. Resumption restores both parameters and SGD momentum from the
checkpoint. The retention measurements in Section 7.4 therefore test whether
weak label geometry survives subsequent void-driven updates, directly
addressing the possibility that changing void samples erase emerging
structure.

The deterministic base augmentation grid contains rotations, scale changes,
translations, horizontal reflection, brightness adjustment, and contrast
adjustment. It has 24 rotations, 7 affine scales, 5 horizontal shifts, 5
vertical shifts, 2 reflection states, and 9 photometric settings, for 75,600
base-transform combinations.

Protocol version 4 introduced, and version 5 retains, a
presence-in-context example. The full-color 32-by-32 truth is pasted into a
genuinely larger 128-by-128 random RGB image. It occupies one of seven
registered linear scales from 0.25 to 1.0 of that canvas and is placed
uniformly over every valid location. Uncovered pixels are fresh independent
uniform void, and patch edges are lightly feathered. At minimum scale the
truth keeps its native 32-by-32 resolution while occupying one-sixteenth of
the canvas area; larger levels enlarge it through the full-frame case. It can
therefore float freely and need not be the main focus of the input.
Every positive example in every optimizer step independently draws a base
transform, registered scale, valid position, and fresh random RGB background.
Counter-derived seeds make those draws replayable after interruption without
turning them into a fixed augmentation schedule.

Unseen labeling images are evaluated under the same presence construction.
For each detector, the scalar assigned to a probe is the mean over seven
deterministic matched random contexts spanning the registered scale levels.
This reduces the chance that a probe's label coordinate is an accident of one
background, position, or scale.

The intended invariant is now explicitly “the truth concept is present in the
image,” rather than “the entire frame resembles the truth.” Memorization
probes cover every registered presence scale. Copy-paste and instance
localization research provides precedent that varying patch location and scale
can train localized instance representations
([Yang et al., 2021](https://openaccess.thecvf.com/content/CVPR2021/html/Yang_Instance_Localization_for_Self-Supervised_Detection_Pretraining_CVPR_2021_paper.html);
[Dwibedi, Misra, and Hebert, 2017](https://openaccess.thecvf.com/content_iccv_2017/html/Dwibedi_Cut_Paste_and_ICCV_2017_paper.html)).
Those studies use population data and stronger supervision, so they motivate
the augmentation but do not establish the present one-image premise.

## 6. Multidimensional adaptive primary design

The complete registered factor space remains:

| Factor | Registered levels |
|---|---|
| Nodes | 1, 2, 3, 4, 6, 9, 13, 19, 28, 42, 63, 94, 141, 211, 256 |
| Batch size \(B\) | 1, 2, 4, 8, 16 |
| Learning rate | 0.01, 0.03 |
| SGD momentum | 0.0, 0.9 |
| Activation | GELU, ReLU, tanh |
| Normalization | GroupNorm, none |
| Xavier gain | 0.5, 1.0, 2.0 |
| Truth image | 6 |
| Replicate | 2 |
| Primary void fraction | 1.0 |

There are 64,800 possible configurations. Protocol version 5 treats each as a
mixed configuration vector: log-scaled width and batch size, learning rate,
momentum, one-hot activation, normalization, log-scaled initialization gain,
one-hot truth identity, and replicate. A separate outcome vector retains
mastery, weakest-scale mastery, current and sustained accuracy excess, current
and sustained label-separation excess, geometry, centroid-order stability, and
both late-learning trends.

The allocation is frozen as follows:

| Rung | Target steps | Configurations |
|---|---:|---:|
| 0 | 10,000 | 64 |
| 1 | 100,000 | 16 |
| 2 | 300,000 | 4 |
| 3 | 1,000,000 | 1 |

Rung 0 contains 48 deterministic, marginally balanced space-filling
configurations (three or four observations per node level, with balanced
categorical marginals) and 16 additional configurations selected by a five-member bootstrapped neural
surrogate ensemble. The ensemble maps configuration vectors to the full
outcome vector. Acquisition combines predicted utility (60%), ensemble
uncertainty (25%), and distance from previously evaluated configurations
(15%).

At subsequent rungs, 60% of promotion slots are assigned by measured
outcome-vector utility, 20% by positive late label-separation trend, and
remaining slots by factor-space diversity. When integer rounding leaves fewer
than these proportions, measured utility receives the first slot and
diversity fills the remainder. This mixed route limits—but cannot eliminate—
the risk of pruning a late-grokking configuration whose early accuracy is
weak. Promoted models resume optimizer-complete checkpoints.

The scalar utility is preregistered only for allocation. All outcome
dimensions remain available for analysis. Its weights are 0.10 each for
mastery and weakest-scale mastery; 0.15 each for current and sustained
accuracy excess; 0.20 each for current and sustained separation excess; and
0.05 each for geometry and centroid-order stability.

The exact design, sampled candidates, surrogate acquisitions, frozen
promotions, outcome vectors, and champion identity are written under
`runs/search/` before each downstream allocation is trained. This is closely
related to staged resource allocation in Hyperband, model-guided allocation in
BOHB, and checkpoint resumption in freeze-thaw Bayesian optimization
([Li et al., 2018](https://www.jmlr.org/papers/v18/16-558.html);
[Falkner, Klein, and Hutter, 2018](https://proceedings.mlr.press/v80/falkner18a.html);
[Swersky, Snoek, and Adams, 2014](https://arxiv.org/abs/1406.3896)).

## 7. Measurements and statistical analysis

### 7.1 Memorization measurements

Training metrics include mean output on the truth and held augmentation probes,
mean output on fresh void probes, truth-versus-void separation, augmentation
acceptance, void rejection, and balanced discrimination mastery. The first
registered separation event is recorded as `t_memorize`.

### 7.2 Repeated validation screen

Every 10,000 optimizer steps assigned to a search candidate, the current
checkpoint scores the 72 validation images. Scalar outputs are classified with leave-one-out
nearest-centroid classification:

- the held-out image is excluded from its own class centroid;
- all other class centroids use the remaining scalar outputs; and
- the predicted label is the nearest scalar centroid.

The observed accuracy is compared with 199 matched permutations of the same
outputs and shuffled labels. Monte Carlo permutation values use
\((1+b)/(1+m)\), where \(b\) is the number of permuted accuracies at least as
large as the observed accuracy and \(m\) is the number of permutations. This
prevents zero permutation values
([Phipson and Smyth, 2010](https://pubmed.ncbi.nlm.nih.gov/21044043/)).

The validation trajectory is a search and screening device, not a
confirmatory statistical claim. Its repeated values are explicitly marked
non-inferential and may be consumed by the surrogate and promotion rule.

### 7.3 Independent confirmation

The champion is selected and recorded after the 300,000-step rung. That one
checkpoint alone resumes to 1,000,000 steps. The program then freezes it and
opens the separate CIFAR-10 test-split confirmation set exactly once.

The same scalar leave-one-out statistic is tested with 9,999 label
permutations. The matched untrained network is also evaluated on the
confirmation set as an architectural control. The champion must reach
accuracy \(\geq 0.95\) and \(p \leq 0.01\). No multiplicity adjustment is
applied because the protocol opens the confirmation set for exactly one
prospectively frozen champion.

This separation addresses adaptive test reuse: frequent observation and
stopping occur on validation data, while the paper's claim is reserved for an
independent holdout
([Dwork et al., 2015](https://pubmed.ncbi.nlm.nih.gov/26250683/)).

### 7.4 Continuous secondary progress

An exploratory measurement system records subthreshold movement without
changing version 5's primary confirmation rule. Each repeated
validation check now records:

- observed accuracy minus the mean accuracy of its matched label
  permutations;
- its permutation percentile, including the direction of weak effects;
- scalar-output label separation \(\eta^2\), the fraction of output variance
  explained by labels, together with its matched permutation mean, 95th
  percentile, excess, and permutation value;
- a bounded geometry score derived from between-label centroid spread and
  within-label spread;
- Spearman stability of class-centroid ordering from the preceding check;
- output mean, standard deviation, range, and positive/negative saturation;
  and
- the original accuracy, permutation value, and tag-output distributions.

The accumulating trajectory reports the median excess accuracy in a rolling
five-check window, the best and most recent sustained excess, the longest
positive run, the fraction of post-memorization checks above the matched null,
the trend per 100,000 steps, the gap between a single peak and sustained
progress, and retention after the best sustained window. A median window is
used so one isolated high check cannot create a sustained-progress score.
The same persistence, trend, spike-gap, and retention summaries are calculated
separately for excess label-separation \(\eta^2\). This shows whether a factor
improves the ability to separate labels even when nearest-centroid accuracy
has not yet changed.

The program writes every configuration vector, outcome vector, utility, rung,
budget, and selection route to `runs/search/observations.jsonl`. Because the
design is adaptive rather than balanced, marginal factor comparisons are
descriptive. Targeted follow-up contrasts are required to identify why a
champion worked.

Checks recorded before this amendment can be summarized against theoretical
six-class chance from their saved trajectory, but their exact matched-null
mean and centroid-order stability were not stored. Prospective checks record
both. This missingness must be disclosed rather than silently imputed.

### 7.5 Planned shortcut controls

The following research-motivated controls remain planned for a uniformly
instrumented protocol or a clearly labeled post hoc analysis:

- correlations between model output and mean luminance, channel means,
  contrast, total variation, edge energy, and low-to-high spatial-frequency
  energy;
- pixel-space distance and cosine similarity between each probe and the truth
  image;
- truth-class-versus-rest effect size and area under the receiver-operating
  curve; and
- simple image-statistic, truth-similarity, and random-projection scalar
  baselines in addition to the implemented matched untrained network.

These controls distinguish label-correlated low-level shortcuts from
persistent class-structured scalar geometry. Any cutoff selected after viewing
trajectories must be reported as post hoc and independently preregistered
before use as a future decision rule.

## 8. Conditional fallback ladder

Fallbacks are locked during the adaptive pure-void experiment. They become
eligible only after the search and the single champion confirmation are
complete without success.

1. **Relax one model, preserve pure void.** Combine saved pure-void models and
   estimate the minimum model count needed for label separation.
2. **Relax pure void, preserve one model.** Repeat a separately registered
   adaptive search with void fractions 0.5 and 0.0, where remaining negatives are
   natural images from the non-void pool.
3. **Relax both constraints.** Combine models within each loosened-void arm.

The order is inferentially important, but a failed adaptive search does not
prove that every untested pure-void configuration fails. Fallback results are
reported separately and cannot retroactively turn the primary hypothesis into
a success.

## 9. Reproducibility and result provenance

The implementation records:

- a SHA-256 identity for every complete configuration;
- SHA-256 digests for truth and downloaded source images;
- deterministic augmentation and void streams;
- optimizer-complete checkpoints;
- per-step training metrics;
- validation trajectories labeled as non-inferential;
- configuration and outcome vectors;
- bootstrapped neural-surrogate acquisitions;
- immutable rung-promotion records;
- one-time champion confirmation results;
- exact fallback-eligibility state; and
- explicit failure and interruption logs.

No numerical result should be transcribed into this manuscript by hand when it
can be generated from `runs/search/`. Protocol version 5 is incompatible with
earlier checkpoints because it fixes GroupNorm divisibility across registered
widths and changes the inferential design from exhaustive enumeration to a
frozen adaptive allocation.

## 10. Results

No valid protocol-version-5 primary result is available at the time of this
revision. A version-4 one-node trajectory reached strict presence mastery and
continued to 125,000 steps, but it was observed before the adaptive allocation
was registered and is development evidence only. Protocol version 3 used
whole-frame transformations. Neither is version-5 confirmatory evidence.

The results section will be populated after registered cells complete. It will
report:

- sampled and promoted configuration vectors;
- surrogate predictions, uncertainty, and acquisition routes;
- memorization incidence and onset by rung;
- complete label-separation trajectories for promoted candidates;
- the frozen champion factors and independent confirmation result; and
- conditional fallback results only if the adaptive primary procedure fails.

## 11. Limitations

1. **Search incompleteness.** Adaptive allocation makes the experiment
   feasible but does not exhaust the 64,800 configurations. A failed champion
   rejects this search procedure and budget, not the existence of every
   possible successful configuration.
2. **Two replicates.** Two deterministic replicates map the registered seed
   factor but are insufficient for broad population-level claims. Any positive
   result should be followed by a higher-replication confirmation study.
3. **One dataset and six classes.** CIFAR-10 animal classes are a narrow,
   low-resolution benchmark. Generalization to other datasets, domains, and
   class granularities is unknown.
4. **Augmentation assumptions.** The positive distribution is defined by a
   hand-designed transformation grid. Some transformations may not preserve
   all object information equally.
5. **Natural-patch shortcut.** Pure random-pixel negatives contain no other
   natural-image patches. The primary objective can therefore reward generic
   natural-patch detection as well as truth-specific presence detection. The
   untouched multi-label evaluation tests whether useful north-star geometry
   nevertheless emerges, but a positive result would require follow-up hard
   negative controls before it could be interpreted as truth-specific.
6. **Scalar bottleneck.** A one-dimensional output is central to the premise
   but can represent only an ordered class geometry. Failure would not imply
   that higher-dimensional representations cannot learn useful structure.
7. **Multi-fidelity ranking risk.** Performance at 10,000 or 100,000 steps may
   be weakly related—or negatively related—to late grokking. Trend,
   uncertainty, and diversity promotions reduce but cannot remove the risk of
   pruning the eventual best long-horizon configuration.
8. **Fallback combinations.** Minimal-model curves in the conditional fallback
   are secondary analyses and require their own careful validation if used for
   a separate scientific claim.
9. **No semantic-mechanism claim.** Successful label recovery would establish
   predictive scalar structure, not understanding, causal semantics, or a
   general theory of representation learning.

## 12. Research-motivated improvements and follow-up experiments

Improvements are separated by whether they preserve the identity of the
primary premise.

### 12.1 Improvements that preserve the primary test

1. Preserve the implemented continuous progress and temporal-retention
   diagnostics in Section 7.4 in every future protocol.
2. Report the complete validation curve, not only the best checkpoint, and
   emphasize sustained changes in within- versus between-label spread.
3. Report results by truth class and seed so that an isolated favorable image
   is not treated as a general effect.
4. Compare any positive result with simple low-level baselines before making a
   semantic interpretation.
5. Repeat a confirmed configuration with additional truth images, seeds, and
   a larger untouched confirmation set as a separate replication study.

These changes improve measurement and interpretation without supplying the
training objective with additional natural images or labels.

### 12.2 Follow-ups that change the premise and must remain separate

1. Replace some uniform void samples with spectrum-matched noise,
   phase-scrambled images, or other hard synthetic negatives. This tests
   whether the primary result depends on an easy natural-versus-noise
   shortcut, but it changes the operational void.
2. Add natural-image negatives. This is already the registered loosened-void
   fallback.
3. Combine scalar models. This is already the registered multiple-model
   fallback.
4. Increase the representation dimension beyond one. This tests whether the
   scalar bottleneck, rather than the single-image premise, caused failure.
5. Add more positive source images or pretrained features. Either change would
   test a different data-sufficiency question.
6. Introduce new regularization factors, including weight decay, only in a
   newly registered grid. Grokking research makes regularization scientifically
   relevant, but adding it after observing the current trajectories would
   change the registered search family.

The ordering matters: the one-model, pure-void adaptive experiment must reach
its registered conclusion before these alternatives are allowed to explain
away or replace it.

## 13. Conclusion

The protocol tests an intentionally severe proposition: whether one image,
augmentations, and generated noise can be sufficient for a single scalar model
to recover unseen class structure. The design treats memorization as a
starting point, learns a multidimensional response surface to allocate
training, freezes one champion before opening independent confirmation, and
prevents fallback analyses from replacing the primary question. The outcome
remains empirical and open.

## References

1. Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate:
   A practical and powerful approach to multiple testing. *Journal of the Royal
   Statistical Society: Series B, 57*, 289–300.
2. Chen, T., Kornblith, S., Norouzi, M., & Hinton, G. (2020). A simple
   framework for contrastive learning of visual representations. *Proceedings
   of ICML*, 1597–1607.
3. Dwork, C., Feldman, V., Hardt, M., Pitassi, T., Reingold, O., & Roth, A.
   (2015). The reusable holdout: Preserving validity in adaptive data analysis.
   *Science, 349*, 636–638.
4. Phipson, B., & Smyth, G. K. (2010). Permutation p-values should never be
   zero: Calculating exact p-values when permutations are randomly drawn.
   *Statistical Applications in Genetics and Molecular Biology, 9*, Article 39.
5. Power, A., Burda, Y., Edwards, H., Babuschkin, I., & Misra, V. (2022).
   Grokking: Generalization beyond overfitting on small algorithmic datasets.
   *arXiv:2201.02177*.
6. Ruff, L., Vandermeulen, R., Goernitz, N., et al. (2018). Deep one-class
   classification. *Proceedings of ICML*, 4393–4402.
7. Ulyanov, D., Vedaldi, A., & Lempitsky, V. (2018). Deep Image Prior.
   *Proceedings of CVPR*.
8. Ash, J. T., Goel, S., Krishnamurthy, A., & Misra, D. (2022). Investigating
   the role of negatives in contrastive representation learning. *Proceedings
   of AISTATS*, 7187–7209.
9. Ceylan, C., & Gutmann, M. U. (2018). Conditional noise-contrastive
   estimation of unnormalised models. *Proceedings of ICML*, 726–734.
10. Chehab, O., Gramfort, A., & Hyvärinen, A. (2022). The optimal noise in
   noise-contrastive learning is not what you think. *Proceedings of UAI*,
   307–316.
11. Goyal, S., Raghunathan, A., Jain, M., Simhadri, H. V., & Jain, P. (2020).
   DROCC: Deep robust one-class classification. *Proceedings of ICML*,
   3711–3721.
12. Gutmann, M., & Hyvärinen, A. (2010). Noise-contrastive estimation: A new
   estimation principle for unnormalized statistical models. *Proceedings of
   AISTATS*, 297–304.
13. Humayun, A. I., Balestriero, R., & Baraniuk, R. (2024). Deep networks
   always grok and here is why. *Proceedings of ICML*, 20722–20745.
14. Notsawo Pascal Junior, T., Dumas, G., & Rabusseau, G. (2025). Grokking
   beyond the Euclidean norm of model parameters. *Proceedings of ICML*,
   28552–28618.
15. Jing, L., Vincent, P., LeCun, Y., & Tian, Y. (2022). Understanding
   dimensional collapse in contrastive self-supervised learning. *Proceedings
   of ICLR*.
16. Wang, S., Veldhuis, R., Brune, C., & Strisciuglio, N. (2023). What do
   neural networks learn in image classification? A frequency shortcut
   perspective. *Proceedings of ICCV*.
17. Zhang, L., Zhang, S., Xie, G., Liu, J., Yan, H., Wang, J., Zheng, F., &
   Jin, Y. (2023). What makes a good data augmentation for few-shot
   unsupervised image anomaly detection? *CVPR Workshops*, 4345–4354.
18. Zheng, X., Daruwalla, K., Benjamin, A. S., & Klindt, D. (2024). Delays in
   generalization match delayed changes in representational geometry.
   *UniReps*.
19. Zhou, J., Li, X., Ding, T., You, C., Qu, Q., & Zhu, Z. (2022). On the
   optimization landscape of neural collapse under MSE loss: Global optimality
   with unconstrained features. *Proceedings of ICML*, 27179–27202.
20. Dwibedi, D., Misra, I., & Hebert, M. (2017). Cut, paste and learn:
   Surprisingly easy synthesis for instance detection. *Proceedings of ICCV*.
21. Yang, C., Wu, Z., Zhou, B., & Lin, S. (2021). Instance localization for
   self-supervised detection pretraining. *Proceedings of CVPR*, 3987–3996.
22. Li, L., Jamieson, K., DeSalvo, G., Rostamizadeh, A., & Talwalkar, A.
   (2018). Hyperband: A novel bandit-based approach to hyperparameter
   optimization. *Journal of Machine Learning Research, 18*, 1–52.
23. Falkner, S., Klein, A., & Hutter, F. (2018). BOHB: Robust and efficient
   hyperparameter optimization at scale. *Proceedings of ICML*, 1437–1446.
24. Swersky, K., Snoek, J., & Adams, R. P. (2014). Freeze-thaw Bayesian
   optimization. *arXiv:1406.3896*.
25. Wu, Z., Xiong, Y., Yu, S. X., & Lin, D. (2018). Unsupervised feature
   learning via non-parametric instance discrimination. *Proceedings of CVPR*,
   3733–3742.
