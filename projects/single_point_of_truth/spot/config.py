# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/config.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/config.py
#  Used by   : every spot module — it is the complete experiment description.
#  Uses      : (stdlib) dataclasses, hashlib, json.
#  Description:
#    ONE frozen configuration. EVERY factor that shapes the experiment lives
#    here — the training factors AND the internal parts of the model (learning
#    rate, activation, normalization, optimizer momentum, init gain) — so a run
#    is fully described by (config, truth image) and its sha256 IS its identity.
#    Nothing about the model is implicit; every internal part is a named,
#    controllable factor that the sweep can hold or vary.
#  User intention (Andrew 2026-07-20):
#    "Account for all the factors of the internal parts of the model. Account
#    for learning rate ... test across all changeable factors with the node
#    thing the same." n_nodes is the ISOLATION variable; the rest are factors.
# ============================================================================
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class SpotConfig:
    """The complete experiment description. Frozen: a config never drifts
    mid-run; the sha256 is the experiment's identity and every internal factor
    is inside it, so any change to the model's internals is tracked."""
    # Bump whenever code changes the meaning of an otherwise identical config.
    # Version 4 changed the positive distribution from transformed whole
    # frames to "truth is present in context": a transformed, variably sized
    # truth patch is placed at arbitrary locations on fresh void. Older
    # checkpoints answer a different whole-frame-similarity question.
    # Version 5 replaces exhaustive serial enumeration with a preregistered
    # multi-fidelity surrogate search and fixes GroupNorm group divisibility
    # for every registered node width.
    # Version 6: MAXIMAL UPDATE PARAMETRIZATION. Uniform widths, the input
    # layer parametrized as an input rather than a hidden layer, 1/fan_in
    # readout multiplier, and per-layer learning rates so the hidden rate
    # scales with width. Under the old standard parametrization the optimal
    # learning rate moved with width, so the node axis measured width tangled
    # with learning-rate mismatch. Checkpoints from before this cannot be
    # compared to ones after it, so the version bump orphans them on purpose.
    experiment_version: int = 6
    label: str = "truth"
    # --- the isolation variable ------------------------------------------
    n_nodes: int = 1             # THE size knob; held constant while factors sweep
    # --- image ------------------------------------------------------------
    # 64 from a 96px SOURCE (was 32 from a 32px source). The truth now carries
    # real detail instead of interpolation, which is what a per-pixel structure
    # claim needs. Canvas multiplier drops 4 -> 3 so the frame is 192 rather
    # than 256, keeping the compute increase near 2x instead of 4x.
    image_size: int = 64         # the truth patch size
    canvas_size: int = 48        # the BIGGER random field the truth floats in
    channels: int = 3
    # --- determinism ------------------------------------------------------
    seed: int = 271828
    # --- INTERNAL MODEL FACTORS (all accounted for, all controllable) -----
    # THE LEARNING RATE, MEASURED. It was 0.01, which is wrong at every width.
    #
    # Averaged over all FIVE solids (the table is used by every cell, so tuning
    # on one figure would hand the other four somebody else's optimum), 3 seeds,
    # 150 steps, muP parametrization:
    #
    #      lr       n=1     n=2     n=3     n=4      mean   spread
    #    0.01     0.646   0.637   0.785   0.630     0.674   0.155
    #    0.03     0.671   0.656   0.745   0.793     0.716   0.137
    #    0.10     0.890   0.816   0.903   0.875     0.871   0.087   <- chosen
    #    0.30     0.905   0.653   0.873   0.950     0.845   0.297
    #
    # A PER-WIDTH TABLE IS NOT WARRANTED, and that is a measured conclusion
    # rather than a preference. The argmax per width is 0.3 / 0.1 / 0.1 / 0.3,
    # but the winning margins are 0.015, 0.160, 0.030 and 0.075 against a
    # standard error of +-0.07. Three of the four "optima" are inside the
    # noise; hardcoding them would be fitting noise, which is the exact mistake
    # this project has made twice already.
    #
    # What IS resolved: 0.1 and 0.3 beat 0.01 and 0.03 by 0.15 to 0.25, far
    # outside the error. Between those two, 0.1 has the higher mean AND much
    # the smaller spread across widths (0.087 against 0.297) — it is the value
    # that is nearly best everywhere rather than best somewhere and poor
    # elsewhere. A tenfold increase on what every previous run used.
    lr: float = 0.1
    momentum: float = 0.0        # SGD momentum (0 = stateless); internal factor
    activation: str = "gelu"     # "gelu" | "relu" | "tanh" — internal part
    norm: str = "group"          # "group" | "none" — internal part
    init_gain: float = 1.0       # xavier gain — internal part
    batch_size: int = 1
    # PER-PIXEL: the model outputs a similarity MAP; the image score is
    # the mean of the top-q fraction of pixel responses ("is the concept
    # present SOMEWHERE"), robust to background/context (Andrew 2026-07-24).
    aggregate_top_q: float = 0.25          # mixed-batch size — swept factor
    # --- negatives / void -------------------------------------------------
    neg_families: tuple = ("uniform",)
    aug_mode: str = "random"
    void_fraction: float = 1.0   # system-wide factor (NOT a triangulation var)
    nonvoid_augment: bool = True
    # --- schedule / tracking ---------------------------------------------
    steps: int = 100000
    checkpoint_every: int = 5000
    probe_every: int = 1000      # FLOOR on the probe interval, not a fixed rate
    # Probes per DECADE of training (log-spaced). Resolution follows where
    # things change rather than the step counter: 20 probes between 10^3 and
    # 10^4, another 20 between 10^6 and 10^7. Measurement was costing more
    # than training at ~5.7s per 1k steps for a 1-node model.
    probes_per_decade: int = 20
    mem_probe_k: int = 6
    mem_margin: float = 0.5
    # --- augmentation grid resolution ------------------------------------
    # CONTINUOUS ROTATION (Andrew 2026-07-25: "rotations of all degrees and not
    # just quarter turns"). This is now only the number of GRID slots kept for
    # the other factors — the angle itself is drawn uniformly from the full
    # turn per sample, so every degree is reachable, not 24 fixed steps.
    aug_rotations: int = 24
    aug_scales: int = 7
    aug_shifts: int = 5
    aug_photometric: int = 9
    # --- presence-in-context augmentation --------------------------------
    # Every positive still comes from the one full-color truth image. It is
    # pasted into a genuinely larger fixed canvas so it can move freely. At
    # minimum occupancy the native 32x32 truth remains intact inside a 128x128
    # fresh-void RGB image; larger levels upscale it through full-frame.
    # FULL ROTATION (Andrew 2026-07-24: "we just need 180 with a flip").
    # The grid sweeps [-180, +180) so every orientation is reachable, and the
    # flip already in the grid gives the mirrored family too. Endpoint is
    # excluded because -180 and +180 are the same rotation — including both
    # would spend a grid slot on a duplicate.
    # FLUID BALANCE (Andrew 2026-07-25) — weight both sides, tighten when
    # stuck, loosen as it trains. All continuous; see spot/balance.py.
    balance_tension_gain: float = 3.0    # extra pull on the minority at full tension
    balance_tension_ema: float = 0.02    # how gradually tension follows the map
    balance_spread_scale: float = 0.05   # map spread that counts as "moving"
    # AUGMENT SEMANTICS ARE PART OF THE EXPERIMENT'S IDENTITY (Andrew
    # 2026-07-25). The rotation fix changed what a positive IS — rotation now
    # expands so nothing is cut off, and the footprint is the rotated shape
    # rather than a bounding box — but no config FIELD changed, so the sha
    # stayed the same and every model silently RESUMED checkpoints trained
    # under the old, broken augment. Bump this whenever the augment or
    # compositing semantics change, so the sha changes with them and old
    # checkpoints are refused instead of quietly mixed in.
    # MIXED VOID (Andrew 2026-07-25). White noise let "does this have spatial
    # correlation" solve the task without any concept. The void now mixes
    # several generator families per canvas — see spot/noise.py.
    void_mix_min: int = 2            # families combined in one canvas
    void_mix_max: int = 4
    void_grey_fraction: float = 0.25 # chance the channels share one field
    void_colour_gain_min: float = 0.55  # per-channel gain, random per canvas
    void_colour_tint: float = 0.45      # per-channel offset: the colour cast
    # Relative odds of drawing a FLAT-SPECTRUM family (white/gaussian/impulse).
    # Not a cut — every family stays reachable, so the void remains the complete
    # negative. 0.30 is the measured point where local smoothness stops telling
    # the picture from its background: AUC 0.488 over 6 seeds, against 0.705 at
    # equal odds. See spot/noise.py for the full curve and tests/test_no_shortcut.py
    # for the guard that keeps it there.
    void_rough_weight: float = 0.30
    # Chance a background (positive OR negative — the same call, deliberately)
    # is PLAIN white noise instead of the family mixture. Keeps the original
    # flat-spectrum void in the distribution without letting it label anything.
    void_white_fraction: float = 0.12
    # Chance a NEGATIVE is a real photograph that is not the truth, augmented
    # and embedded exactly as a positive is. Closes "contains natural image
    # content" as an answer to the objective.
    neg_image_fraction: float = 0.30
    # Per-sample SATURATION jitter, applied to the truth and to pool negatives
    # alike. Colourfulness was the truth's signature (hue spread AUC 0.768 on
    # on-image windows, everything else near chance); randomising it on both
    # sides removes colour as an identity cue. See augment._saturate.
    # TARGET chroma, not a multiplier: every augmented patch is rescaled to a
    # colourfulness drawn from this range regardless of what it started with.
    aug_saturation_min: float = 0.10
    aug_saturation_max: float = 0.60
    # TARGET contrast, same argument as chroma: the truth was the FLATTER image
    # (local contrast AUC 0.359), which a +/-25% multiplier could never fix.
    aug_contrast_min: float = 0.15
    aug_contrast_max: float = 0.45
    # SCENE VERSION — bump this whenever the SCENE changes shape: zones, what
    # carries a material, the cutout resolution, the target. It is part of
    # cfg.sha256(), which names the run directory, so a changed scene can no
    # longer resume checkpoints trained on the old one.
    #
    # It exists because that happened. The material moved out of the training
    # batch and the config hash did not change, so 8 of 10 configs resumed with
    # weights learned from the wrong data and reported as if nothing were wrong.
    # Andrew had already said to clean out on every change; this makes it
    # impossible to forget rather than a thing to remember.
    # Version 2: the photographed cutout-and-material scene is gone. The target
    # is the OUTLINE OF A PLATONIC SOLID, the not-truth structure is its
    # edge-count twin, and the surface is a generated set pattern. Nothing about
    # a result can now depend on which pictures were fetched.
    # Version 5: segments rotate through the 2D canvas instead of being fixed
    # horizontal, and material frequency is a balanced coarse/medium/fine axis
    # with scale-specific evaluation.  Earlier weights answer a different
    # scene and are intentionally not resumed.
    # Version 6: training negatives use an exact balanced 20-sample cycle and
    # material negatives rotate through coarse/medium/fine. This prevents an
    # early cell from randomly missing a mask class.
    # Version 7: test figures use the same movement-field generator and the
    # same 25-75% figure-scale, full-placement, rotation, colour, and width
    # ranges as training. Earlier evaluation scenes used a smaller nested box.
    # Version 8: depth is counted in positive examples rather than optimizer
    # updates, so every batch size receives equal data at an equal-depth rung.
    # The ordered angular-similarity ruler is part of the matching evaluation
    # protocol. Earlier checkpoints answer a different exposure schedule.
    # Version 9: every positive enters its batch as COLOUR TWINS — the same
    # scene under two stroke colours against one target — so colour invariance
    # is a penalised term rather than something the average might reach. A v8
    # checkpoint has never received that gradient and answers a different
    # objective, so it must not resume into this. The evaluation also gained
    # the re-formation measurement (spot/reform.py) and zones.auc now averages
    # ties, which moves finds_image very slightly for every model.
    # Version 10: the colour twins apply to BOTH SIDES. Twinning only the
    # positives moved the canvas ratio from 1.00:1 to 2.00:1 and made the
    # number of colours a shape had appeared in a class cue — so a batch built
    # under 9 is a different training distribution from one built under 10,
    # even though both are "v9 with colour twins". No checkpoint exists at 9,
    # but the rule is the rule: what a batch MEANS changed, so the identity
    # moves with it rather than relying on nothing having launched yet.
    # Version 11: SCALE AND PLACEMENT (Andrew 2026-08-02). Figure size now spans
    # 1 px to the full canvas drawn LOG-UNIFORMLY, and the figure's centre can
    # land on any pixel so it may hang off an edge and be clipped. Both change
    # what a POSITIVE IS: a v10 model has never seen a figure smaller than 24 px
    # and has never seen one touch a border, so its weights answer a different
    # question and must not resume under this config.
    # Version 12: THE SPHERE IS A WIREFRAME (Andrew 2026-08-02, "does it add
    # lines for the spheres in all 3 demensions"). It was the silhouette circle
    # alone; it is now three great circles, one per coordinate plane, so it
    # turns visibly under SO(3) and is no longer the same picture as the 2D
    # circle. A v11 model trained on the silhouette has never seen this figure.
    # Version 13: the size floor rises 1 px -> 16 px (below it every trained
    # pair renders identically to its partner), and the TEST surface gains its
    # own size independent of the figure's.
    # Version 14: EVERY regular figure is trained (8 -> 23), and the PARTNER
    # figure is no longer a training negative — each figure stands against
    # random alone.
    # Version 15: THE SIZE RANGE IS PER-FIGURE AND IT IS DERIVED. One global
    # 16 px floor and a range running to the whole canvas is replaced by
    # BAND A — each figure's own floor to ten times it, where the floor is the
    # smallest size at which that figure is unmistakably itself (spot/
    # expressible.py). A v14 model saw a hypercube6 at 16 px, where it is
    # indistinguishable from four other figures, and saw every figure at full
    # canvas; neither is in this distribution. Andrew 2026-08-02: "We will just
    # have one at x and one at 10 x size. as a ratio of course."
    # Version 16: THE TRAINED FIGURE IS DRAWN AS ITSELF. `scene.render` no
    # longer scales a figure's total line length to its partner's. That path
    # draws ONE figure alone on void — the positive, the colour twin, the
    # memorization probe — so there was no second figure to be told apart from
    # and the match only shrank the figure: a dodecahedron was drawn at the
    # icosahedron's ink and so at a smaller extent than its neighbours on the
    # complexity ladder. It also contradicted the per-figure scale table, which
    # derives every floor with the figure at its own extent. A v15 model was
    # trained on the shrunken drawing. Andrew 2026-08-02: "It needs to be its
    # own thing the same as every other platonic solid."
    # Version 17: THE VOID IS THE ONLY NEGATIVE. The surface negative is gone
    # from training (neg_pattern_fraction 0.5 -> 0.0), so every negative is bare
    # random. A v16 model was shown surfaces labelled -1 and this one is not,
    # which is a different objective, not a different mix.
    # Version 18: THE TRAINED BAND IS THE MEASURED READABLE BAND. It was the
    # floor to ten times the floor, and that decade ran past the ceiling for 21
    # of 23 figures. It is now floor..min(ceiling, canvas), per figure, from the
    # dual. A v17 model was trained across sizes where its figure had already
    # stopped being readable.
    # Version 19: THE SMALLEST TRAINED SIZE IS RAISED FOR EVERY FIGURE. Two
    # changes, both to what a positive IS. The distinctness line moved 0.50 ->
    # 0.65, because 0.50 is the point where a rival explains exactly as much of
    # the picture as it fails to — so the smallest size every figure was trained
    # at was, by construction, its most ambiguous. And the floor gained back the
    # readability gate the global 16 px used to carry: a figure must put enough
    # ink on the canvas for `reform` to score it. The segment was training from
    # 4 px, which is four pixels, on scenes no probe could ever read.
    # Andrew 2026-08-02: "make the smallest thing each can train on bigger than
    # what it is."
    # Version 21: THE ANTI-ALIASING IS OUT AGAIN, and what survives it.
    #
    # v20 blended figures and surfaces by coverage. It was reverted for the
    # reason the design always gave and I overrode: IMAGES THE EXPERIMENT TESTS
    # ON ARE NOT ALTERED (Andrew 2026-08-02, "no alterations should be made to
    # images that are tested on"). It also failed on its own terms — the floors
    # it was supposed to lower moved -6% to +2%.
    #
    # KEPT from that round, because none of it alters a picture:
    #   - the figure's SIZE is continuous instead of rounded to whole pixels
    #   - 10 surface families (was 5): + waves, spokes, hexdots, zigzag, plaid
    #   - 11 void families (was 7): + spectral, bandpass, cells, ridged
    #   - a ~30% faster rasteriser (cached pixel grid), which gates batches
    #
    # A v19 model never saw the new surfaces or the new void, so it answers a
    # different negative distribution and must not resume into this.
    #
    # (v20, retired: the picture was anti-aliased.)
    #
    #   - figures are drawn as COVERAGE, not a hard mask: a pixel 40% covered
    #     comes out 40% toward the stroke colour, so the sub-pixel edge position
    #     reaches the model. Measured, that is worth about 3x on the size at
    #     which a figure is distinguishable at all (61 px -> 21 px).
    #   - the figure's SIZE is continuous. It was rounded to whole pixels, so
    #     the scale axis had ~380 reachable values and two draws a third of a
    #     pixel apart drew the identical picture.
    #   - the ZONE map stays crisp, so reform and every ruler mean what they
    #     meant: the picture is soft, the label is yes-or-no.
    #   - the SURFACE is anti-aliased too (every pattern family ended in a hard
    #     step) and gains waves/spokes/hexdots/zigzag/plaid.
    #   - the VOID gains spectral/bandpass/cells/ridged.
    #
    # A v19 model was trained on hard-edged figures on hard-edged surfaces. Its
    # weights answer a different picture, and mixing its rows with these would
    # be comparing two rasterisers and calling it a result.
    #
    # THIS BUMP IS THE RESET. Nothing else moved the sha — the renderer, the
    # size, the patterns and the void all changed while `sha256()` stayed at
    # f46bb1937aee, so the run directory's marker would have matched and
    # retired nothing.
    scene_version: int = 21
    augment_version: int = 21        # training schedule semantics changed
    aug_rotation_degrees: float = 180.0
    # 384px canvas: image_size 64 x 6. Figures are rasterised AT this size, so
    # nothing is ever resampled and "do not shrink them in the slightest"
    # (Andrew 2026-07-26) holds by construction rather than by a setting.
    aug_context_canvas_multiplier: int = 6

    # --- COLOUR INVARIANCE, TAUGHT RATHER THAN HOPED FOR -------------------
    # How many times one positive enters its batch, identical in every field
    # except stroke colour. See spot/scene.colour_twins.
    #
    # 1 restores the v8 behaviour exactly, which is why this is a factor and
    # not an `if`. 2 is the registered v9 value: it is the smallest number that
    # creates the comparison at all, and each extra copy costs a full forward
    # and backward pass on the widest tensor in the run.
    #
    # The measurement that set it — isolated field sensitivity at 10,000
    # positive examples, mean over all 96 v8 cells:
    #     colour 0.135  width 0.019  orientation 0.014  size 0.011  place 0.005
    colour_copies_per_positive: int = 2

    # --- THE SOLID FIGURES -------------------------------------------------
    # Stroke width in pixels, drawn per canvas and shared by BOTH figures in
    # that canvas. Shared, because a width difference between truth and
    # not-truth would be a cue with nothing to do with either figure.
    stroke_width_min: float = 2.0
    stroke_width_max: float = 4.0
    # Fraction of its own sub-frame a figure's longest axis spans.
    solid_fill: float = 0.80
    # Scale both figures to a COMMON TOTAL LINE LENGTH. Measured: without it
    # the line-density AUC separating truth strokes from partner strokes peaks
    # at 0.527 on 21px windows; with it, 0.500. Both are inside the 0.25-0.75
    # guard band, so this is a small tightening and not a rescue — recorded
    # that way rather than claimed as one.
    solid_equal_ink: bool = True
    # Each figure occupies this fraction of the pattern tile, so both fit with
    # room to be placed independently rather than concentrically.
    figure_fraction: float = 0.60
    # ===================================================================
    #  THE NEGATIVE IS THE VOID. THAT IS THE WHOLE LIST.
    #
    #  Andrew 2026-08-02: "the only thing that should be a negative during
    #  training is the fucking void."
    #
    #  This is the project's founding claim and it is not an implementation
    #  detail: the void is INEXHAUSTIBLE, so it is the COMPLETE negative, and
    #  one image against random is sufficient. Every other negative class that
    #  has stood here was something added to make a number behave.
    #
    #  WHAT WAS HERE AND WHY IT IS GONE.
    #
    #  neg_figure_fraction — the edge-count twin, "stops a line is truth".
    #  Removed earlier today: "They should not need partners they need to be
    #  able to stand on their own." At small sizes it was actively harmful,
    #  rendering identically to the truth and teaching one blob as +1 and -1.
    #
    #  neg_pattern_fraction — a bare surface, "stops a coherent region is
    #  truth". Added 2026-07-26 after a test pattern scored +0.927 while the
    #  truth figure scored -0.428.
    #
    #  THAT SECOND ONE WAS A FINDING BEING TRAINED AWAY. A model that lights up
    #  on a surface it has never seen is a model that learned "a coherent
    #  coloured region is interesting" instead of the figure — and the false
    #  alarm measurement exists to say exactly that. Putting surfaces into the
    #  training set did not make the model learn the figure; it made the number
    #  stop reporting that it had not. The surface still appears in the TEST
    #  scene, where it is the question rather than the answer.
    #
    #  Both stay as factors rather than being deleted, because setting either
    #  above zero restores the older behaviour exactly and that is the
    #  comparison anyone auditing this will want to run. Whatever is left over
    #  after these two is bare void, so 0.0 and 0.0 means every negative is
    #  void.
    # ===================================================================
    neg_figure_fraction: float = 0.0
    neg_pattern_fraction: float = 0.0

    # --- THE SET PATTERNS (the surface, replacing photographed materials) ---
    # Cycles across the tile. A DECLARED number, unlike the photographed
    # materials whose periodicity turned out to be 0.60-0.89 across every file
    # and had been chosen by nobody.
    # Surface texture is sampled equally from the protocol's coarse, medium,
    # and fine frequency bands (spot.patterns.SCALE_BANDS).  The band, exact
    # frequency, and physical pixel period are recorded during evaluation.
    aug_context_min_scale: float = 0.25
    # THE TRUTH ALWAYS FLOATS (Andrew 2026-07-24): the top occupancy level must
    # stay below 1.0. At 1.0 the patch covered the whole canvas, so there was no
    # void left, the footprint mask was all-ones and the per-pixel target was
    # +1 EVERYWHERE — a degenerate sample that teaches "say yes to everything"
    # and directly fights localization. 0.75 keeps a real background margin at
    # every level. It is a factor, not a magic number: raise/lower it here.
    aug_context_max_scale: float = 1.0
    aug_context_scales: int = 7

    # === SCALE SPANS THE WHOLE RANGE, AND IT IS DRAWN LOG-UNIFORMLY =========
    #
    # Andrew 2026-08-02: "The scale should go down to single pixels and go up to
    # the whole scene. It should also be able to reach all of the image."
    #
    # THE OLD RANGE WAS 0.25-0.75 AND ITS BOTTOM HALF DID NOT EXIST. Measured
    # before this change: motion.geometry_of clamped `side = max(24, ...)`, so
    # sizes of 0.003, 0.01 and 0.05 all rendered the SAME 22x22 figure. The
    # registered range was honoured; anything below 24 px never was.
    #
    # THE 0.75 CAP IS ALSO GONE, and its stated reason no longer holds. It was
    # set on 2026-07-24 because at 1.0 "the patch covered the whole canvas, the
    # footprint mask was all-ones and the per-pixel target was +1 EVERYWHERE".
    # That was true of a filled patch. The target is now the STROKE footprint of
    # a wireframe: measured at scale 1.0, +1 covers 4.4% of pixels. There is no
    # degenerate sample to prevent.
    # THE SMALLEST FIGURE, IN PIXELS — DERIVED, NOT CHOSEN.
    #
    # It was 1.0. Measured, that is below the point where a figure is a figure:
    # at 2 px EVERY trained pair renders identically to its partner (IoU 1.000),
    # so the model was taught one blob as +1 and the same blob as -1.
    #
    # 16 is the smallest size at which reform can READ every trained figure —
    # the size where each first clears MIN_PIXELS stroke pixels:
    #
    #     cube 9   triangle 10   sphere 10   circle 11   octahedron 12
    #     segment 14   hypercube4 15   hypercube5 16
    #
    # hypercube5 binds. Below 16 the densest figure on the roster is ink the
    # measurement cannot read, so a smaller floor would train on samples no
    # probe could ever score. Andrew 2026-08-02: "the smallest needs to be
    # bigger."
    #
    # AND IT IS NOW A FALLBACK, NOT THE FLOOR. One number for twenty-three
    # figures was always wrong in both directions: a triangle is unmistakably
    # itself at 23 px and a hypercube6 is not, so 16 px trained one figure well
    # inside its readable range and another well below it, and the ladder was
    # being read across rungs that did not mean the same thing.
    #
    # The floor is now DERIVED PER FIGURE by spot/expressible.py — the smallest
    # size at which no other figure on the roster can account for half its fine
    # structure. Andrew 2026-08-02: "The forms all have different measures of
    # minimal pixel expression It has to be seen as the thing", and "It is all
    # ok if we just have every form to the same measure with accommodations to
    # continually higher dimensions."
    #
    # This value survives as the fallback for a figure whose curve never clears
    # the line at any size — reported as `no_readable_size` rather than
    # silently absorbed — and as the floor when size_floor_per_figure is off.
    aug_size_min_px: float = 16.0

    # PER-FIGURE FLOORS, ON. A factor rather than an `if`, because turning it
    # off restores the v14 single-range behaviour exactly and that is the
    # comparison anyone auditing this will want to run.
    size_floor_per_figure: bool = True

    # BAND A — THE TRAINED RANGE — IS NOT A SETTING ANY MORE.
    #
    # It was `size_band_ratio = 10.0`: each figure's floor to ten times it.
    # Measured against the real canvas, that decade ran past the CEILING for 21
    # of the 23 figures — past the size where the dual had just proved the
    # figure stops being readable — so the config was asking for training at
    # sizes the measurement had ruled out. Andrew 2026-08-02: "Then change the
    # band. I should not have to tell you things like that."
    #
    # A ratio bolted onto a measurement is the hard limit this project's
    # adaptive rule exists to remove. The trained band is now the interval
    # spot/expressible.py MEASURES — floor to ceiling, capped at the canvas —
    # so there is nothing here to outgrow and nothing here to keep in step.
    #
    # The bands come out at different widths per figure. That is the finding.
    #
    # EVERY BAND ABOVE THE TRAINED ONE IS MEASURED AND NEVER TRAINED: 2x to 10x
    # the trained top, then decades outward. Past the frame the picture holds a
    # fragment, so a positive there would label one edge as the whole figure.
    # The 2x seam keeps a gap, so nothing is ever both trained and held out.

    # LOG-UNIFORM, AND THIS IS THE LOAD-BEARING CHOICE. The span is 1 px to
    # 384 px — two and a half decades. Drawn uniformly in pixels, HALF of all
    # samples would land above 192 px and under 10% below 38 px, so "the scale
    # goes down to single pixels" would be true of the config and false of the
    # data. Log-uniform puts equal weight on every octave: a doubling of size is
    # equally likely anywhere, which is what "vary the scale" has to mean when
    # the range covers three orders of magnitude.
    aug_size_log_uniform: bool = True

    # === THE FIGURE MAY LEAVE THE FRAME ====================================
    #
    # Placement used to be a fraction of (canvas - side), so the figure was
    # ALWAYS wholly inside and its ink could never touch an edge — a corner
    # pixel was unreachable by construction, and a large figure had almost no
    # positional freedom at all.
    #
    # Now the figure's CENTRE can land on any pixel of the canvas, so up to half
    # of it may hang off an edge and be clipped. Every pixel of the image is
    # reachable. Clipping is explicit in scene.render: numpy silently wraps
    # negative indices, and a wrapped paste would put the figure's left edge on
    # the canvas's right and teach that as truth.
    aug_placement_overhang: float = 0.5   # fraction of the figure that may exit

    # === WHAT THE MEASUREMENTS SEE =========================================
    #
    # THE PROBES DO NOT FOLLOW TRAINING DOWN TO ONE PIXEL, deliberately. Below
    # about 7 px a cube and an octahedron are the same handful of pixels, so an
    # ORDERING measured there is noise by construction — and reform drops any
    # scene with fewer than 32 stroke pixels, so those rows would vanish rather
    # than read low. Training spans everything; the rulers are read where the
    # figure has structure. Both facts belong in the paper.
    # === THE TEST SURFACE VARIES IN SIZE AS WELL AS SCALE =================
    #
    # The surface tile was built at exactly the figure's own box, so the
    # background was ALWAYS the same size as the figure it sat behind — the
    # only thing that varied was its period. A model could have used "the
    # textured patch is exactly as big as the thing on it" as a cue, and the
    # test could never ask what happens when the surface is much larger or
    # smaller than the figure. Andrew 2026-08-02: "the background should be
    # variable in scale and size to the test image."
    #
    # LOG-UNIFORM around the figure, for the same reason the figure's own size
    # is: a multiplier is a ratio, and equal weight per doubling is what
    # "variable in size" has to mean across a 6x span.
    test_bg_scale_min: float = 0.6   # surface smaller than the figure
    test_bg_scale_max: float = 3.5   # surface much larger than the figure

    # THE SURFACE FLOATS, TOO. The tile is now sized to HOLD the figures rather
    # than the figures being shrunk to fit it, so a large figure can ask for a
    # tile bigger than the canvas — and a tile that covers the whole canvas
    # leaves NO VOID ZONE at all. That is the same degenerate scene the old
    # occupancy cap existed to prevent (Andrew 2026-07-24, "the truth always
    # floats"), one level up: with no void there is nothing for the surface to
    # be read against, and zones.read reports a level that is not there.
    test_surface_max_scale: float = 0.85

    probe_size_min_scale: float = 0.25
    probe_size_max_scale: float = 0.75
    aug_context_feather_fraction: float = 0.08
    label_context_repeats: int = 7
    label_eval_batch_size: int = 32

    def sha256(self) -> str:
        return hashlib.sha256(
            json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()
