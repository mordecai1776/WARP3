# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/train.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/train.py
#  Used by   : deep.py, tests.
#  Uses      : torch (guarded); spot/{config,determinism,solids,scene,zones,
#              balance,model}.
#  Description:
#    TRAIN ON ONE GENERATED FIGURE, MEASURE FINDING, SPECIFICITY AND GRADING.
#
#    A step is a batch of scenes. A POSITIVE is the truth figure's wireframe on
#    the random void, target +1 on the stroke pixels and -1 everywhere else. A
#    NEGATIVE is the PARTNER figure on the same kind of void, a bare declared-
#    frequency pattern, or bare void. Every negative pixel is -1.
#
#    THE NEGATIVE IS WHAT MAKES THIS AN EXPERIMENT. The partner is the
#    closest edge-count control. Cube against octahedron is the exact matched
#    pair: same edge count, colour and stroke distributions, with matched total
#    ink. So "there is a line here" cannot answer that cell; only arrangement
#    can.
#
#    THE MEASUREMENT IS THREE RESULT NUMBERS AND FOUR LEVELS. See spot/zones.py.
#      MEMORIZATION is the truth solid on bare void — scenes it has never seen,
#      but the same kind of scene it trained on.
#      THE TEST CONTAINS NO TRAINED FIGURE AT ALL (Andrew: "the training shape
#      should not be in the test"). It is a surface with a solid on it that the
#      model has met in NEITHER role — not the truth, not the twin. Nothing in
#      that frame should score +1, so there is no target to hit, only a false
#      alarm to avoid, and the number is how far the unseen wireframe outranks
#      the surface under it. High means an edge detector; zero means it has
#      learned this figure and not "a line".
#      THE RULER scores wholly unseen figures and asks whether the answers fall
#      with rendered visual distance from the truth.
#
#    EVERY TRAINED NUMBER IS REPORTED BESIDE AN UNTRAINED ONE. This is not
#    decoration. On 2026-07-26 a whole grid of first-rung results was read as
#    "the object matters, the architecture does not"; the untrained control,
#    run afterwards, showed two of three cases had not moved from a fresh
#    network at all and the third had moved 3 sd. The control is the difference
#    between a finding and a fresh net's pixel statistics, so it is computed
#    here on every evaluation rather than remembered as a thing to check.
#  User intention (Andrew 2026-07-26):
#    "This will give us known points of complexity and that combined with the
#    increase of the batch and node size by one and with repeats should give us
#    clear and concise data on what happens up to memorization and then what
#    and how it evolves as it trains further."
# ============================================================================
from __future__ import annotations

import hashlib
import json
import os
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

from spot.balance import FluidBalance
from spot.config import SpotConfig
from spot.determinism import harden
from spot import scene as scene_mod
from spot import solids as sol_mod
from spot import zones as zones_mod
from spot import grade as grade_mod
from spot import model as spot_model
from spot import patterns as pat_mod
from spot import reform as reform_mod
from spot import smear as smear_mod
from spot import device as device_mod

_VERBOSE = os.environ.get("SPOT_QUIET") != "1"
COUNTER_STRIDE = 100003

# Counters reserved for evaluation, held apart from training counters so a
# probe scene can never coincide with a scene the model was trained on.
_C_MEM = 700_000
_C_TEST = 800_000
_C_SEP = 850_000
_C_GRADE = 900_000
_C_FIELD = 950_000
_C_ANGLE = 975_000

# A 384px RGB canvas is large enough that one-at-a-time GPU inference spends
# more time launching kernels than doing work.  Sixteen keeps memory bounded
# even for the widest model while turning a measurement into a few real
# batches.  CPU uses the same path so the numerical protocol does not change
# with hardware.
EVAL_FORWARD_BATCH = 16


@lru_cache(maxsize=16)
def _negative_cycle(f_figure: float, f_pattern: float, slots: int = 20):
    """A low-discrepancy cycle with exact declared negative proportions."""
    fractions = {
        "figure": float(f_figure),
        "pattern": float(f_pattern),
        "void": max(0.0, 1.0 - float(f_figure) - float(f_pattern)),
    }
    assigned = {key: 0 for key in fractions}
    cycle = []
    for i in range(int(slots)):
        # Pick the class furthest below its desired cumulative count. This
        # spreads classes across the cycle rather than grouping eleven figure
        # negatives, then five patterns, then four voids.
        kind = max(
            fractions,
            key=lambda key: ((i + 1) * fractions[key] - assigned[key],
                             fractions[key], key))
        cycle.append(kind)
        assigned[kind] += 1
    return tuple(cycle)


def _negative_plan(cfg, sample_index: int):
    """Negative kind and, where relevant, material scale for one sample."""
    cycle = _negative_cycle(
        float(getattr(cfg, "neg_figure_fraction", 0.55)),
        float(getattr(cfg, "neg_pattern_fraction", 0.25)))
    pos = int(sample_index) % len(cycle)
    rounds = int(sample_index) // len(cycle)
    kind = cycle[pos]
    if kind != "pattern":
        return kind, None
    patterns_per_cycle = cycle.count("pattern")
    pattern_number = (rounds * patterns_per_cycle
                      + sum(1 for value in cycle[:pos] if value == "pattern"))
    scale = pat_mod.SCALE_NAMES[pattern_number % len(pat_mod.SCALE_NAMES)]
    return kind, scale


def _build_batch(cfg, truth: str, partner: str, sample_start: int, B: int):
    """B positives on void plus B balanced negatives.

    Positives never contain a material pattern. Negatives deliberately cover
    the partner figure, bare material at every declared scale, and bare void.
    The patterned TEST scene remains wholly unseen because it combines a new
    figure with material; neither that figure nor that combination is trained.
    """
    base = int(sample_start) * COUNTER_STRIDE
    xs, zs = [], []
    copies = int(getattr(cfg, "colour_copies_per_positive", 2))
    for j in range(B):
        # COLOUR TWINS. Each positive enters the batch `copies` times: same
        # void, same figure, same size, placement, orientation and width, same
        # target — different stroke colour. See scene.colour_twins for the
        # measurement that motivated it (colour moved the score 7-27x more than
        # any shape field, and was the last non-shape cue left).
        #
        # ONE POSITIVE EXAMPLE IS STILL ONE POSITIVE EXAMPLE. `sample` advances
        # by B, not by B * copies, because the twins are the same example shown
        # under two colours — counting them twice would inflate depth against
        # every v8 number without the model having seen a new scene.
        for c, z in scene_mod.colour_twins(cfg, truth, base + j, "pos",
                                           partner=partner, copies=copies):
            xs.append(c)
            zs.append(z)
    # THREE KINDS OF NEGATIVE, because there are three ways to not be the
    # figure and the model has to be told about all of them:
    #   the TWIN      a wireframe that is not this one — stops "a line is truth"
    #   a SURFACE     a bare pattern tile — stops "a coherent region is truth"
    #   bare VOID     noise — stops "anything at all is truth"
    #
    # The surface was missing until 2026-07-26, and its absence showed: the
    # model scored a test pattern at +0.927 while putting the truth figure at
    # -0.428. It had never been given a reason not to.
    #
    # THE POSITIVE IS UNCHANGED — the figure on bare void, no surface under it.
    #
    # EVERY NEGATIVE SLOT EMITS `copies` CANVASES TOO, and that is not symmetry
    # for its own sake. Twinning only the positives did two things beyond
    # teaching colour invariance, and both were accidents:
    #
    #   1. IT DOUBLED POSITIVE EVIDENCE PER NEGATIVE. v8 ran 1.00 positive
    #      canvases per negative at every batch size; twinning one side made it
    #      2.00. The fluid balance reweights by the real positive PIXEL
    #      fraction so the loss is not left lopsided, but the training
    #      DISTRIBUTION still shifted, and a change meant to isolate colour was
    #      carrying a change in class balance along with it.
    #
    #   2. IT MADE THE NUMBER OF COLOURS A CLASS CUE. A positive figure
    #      appeared under two stroke colours per step and a negative figure
    #      under one. "How many colours has this shape been shown in" is then
    #      informative about which class it is — in the one intervention whose
    #      entire purpose is to stop colour being informative.
    #
    # WHERE THERE IS A FIGURE, THE COPIES ARE COLOUR TWINS — the partner
    # wireframe under two colours against one all-negative target, so its
    # identity cannot be carried by colour either. WHERE THERE IS NO FIGURE —
    # a bare surface, bare void — there is no stroke colour to hold a cue, so
    # the slot is spent on ANOTHER DRAW instead, which buys real coverage of
    # the negative distribution at exactly the same price.
    for j in range(B):
        # Exact balanced cycle: every 20 negative SLOTS contain 11 figures,
        # 5 patterns and 4 voids, and successive pattern slots rotate evenly
        # through coarse/medium/fine. Emitting `copies` canvases per slot
        # multiplies all three equally, so the declared proportions hold.
        kind, scale = _negative_plan(cfg, int(sample_start) + j)
        # ONE COUNTER BLOCK PER SLOT, WHATEVER THE SLOT CONTAINS. Every kind
        # uses `base + j * copies`, so slot j owns exactly the counters
        # [j*copies, j*copies + copies) and no two slots can ever land on the
        # same one. Giving the figure branch `base + j` while the others used
        # `base + j*copies + k` meant that at B >= 3 a figure slot and a
        # pattern slot could draw the SAME counter on the same stream, and
        # therefore the same void underneath two different negatives — less
        # diversity than the batch claims to have. It cannot bite at the
        # registered batch size of 1, which is exactly the kind of latent trap
        # that surfaces later as an unreproducible oddity.
        slot = base + j * copies
        if kind == "figure":
            # ONLY REACHABLE IF neg_figure_fraction IS TURNED BACK ON. The
            # figure negative is retired but kept as a factor, and "kept as a
            # factor" has to mean it still WORKS — with the pairing gone,
            # `partner` arrives empty, so the figure is chosen from the counter
            # exactly as the test scene chooses its second figure.
            other = partner or sol_mod.other_figure(truth, slot)
            made = scene_mod.colour_twins(cfg, other, slot, "neg",
                                          partner=truth, zone=scene_mod.PARTNER,
                                          copies=copies)
        else:
            made = []
            for k in range(copies):
                # Distinct draws where there is no figure colour to hold a cue.
                # B * copies stays far below COUNTER_STRIDE, so no two training
                # steps can collide either.
                counter = slot + k
                if kind == "pattern":
                    made.append(scene_mod.pattern_only(
                        cfg, counter, "neg", pattern_scale=scale))
                else:
                    made.append(scene_mod.void_only(cfg, counter, "neg"))
        for c, z in made:
            xs.append(c)
            zs.append(z)
    return np.stack(xs), np.stack(zs)


def _forward_canvases(net, canvases, device, batch_size=EVAL_FORWARD_BATCH):
    """Run generated canvases in real inference batches."""
    import torch
    out = []
    canvases = list(canvases)
    for start in range(0, len(canvases), int(batch_size)):
        batch = np.stack(canvases[start:start + int(batch_size)])
        with torch.inference_mode():
            p = net.pixel_map(torch.from_numpy(batch).to(device))
        out.extend(p.detach().cpu().numpy())
    return out


def _score_scenes(net, cfg, device, specs):
    """Run the model over a list of scene specs; return [(pmap, zones), ...]."""
    rendered = [scene_mod.build(cfg, **kw) for kw in specs]
    pmaps = _forward_canvases(net, [c for c, _z in rendered], device)
    return [(p, z) for p, (_c, z) in zip(pmaps, rendered)]


def _probe_size_range(cfg):
    """The size band the MEASUREMENTS are read in. See cfg.probe_size_min_scale.

    TRAINING SPANS 1 px TO THE WHOLE CANVAS; the probes do not follow it down.
    Below about 7 px a cube and an octahedron are the same handful of pixels, so
    an ORDERING measured there is noise by construction — and reform drops any
    scene under 32 stroke pixels, so those rows would VANISH rather than read
    low, quietly shrinking `reform_scenes` instead of reporting a difficulty.
    The band is declared in the config and stated in the paper.
    """
    return (float(getattr(cfg, "probe_size_min_scale", 0.25)),
            float(getattr(cfg, "probe_size_max_scale", 0.75)))


def _mem_specs(cfg, truth, partner, n):
    return [dict(truth=truth, counter=_C_MEM + i, stream="eval-mem",
                 partner=partner, no_pattern=True,
                 size_range=_probe_size_range(cfg),
                 # WHOLLY INSIDE THE FRAME. reform reads a map against the
                 # figure's own extent and the registration search re-renders
                 # it at other scales; both assume the whole figure is there,
                 # so a probe clipped by the canvas edge would be measuring the
                 # re-formation of something never fully shown.
                 overhang=0.0) for i in range(n)]


def unseen_solids(truth, partner=None):
    """The figures THIS model has never met — everything but its own.

    ONLY THE TRUTH IS EXCLUDED. It used to exclude the partner too, because the
    partner was shown as a training NEGATIVE and a figure trained against is
    not unseen. There are no partners and no figure negatives now — every
    negative is void — so the only figure this model has met is its own.

    `partner` is accepted and ignored so stored specs and older call sites do
    not have to be rewritten to say nothing.

    DRAWN FROM THE WHOLE LADDER PLUS THE PROBES. The probes (uniform prisms and
    antiprisms) were never in any batch in any role, which is the strongest
    form of unseen available.
    """
    del partner
    return [s for s in sol_mod.ALL_FIGURES if s != truth]


def _test_scenes(cfg, truth, partner, n):
    """The test probes: a surface with an UNSEEN figure on it, and no trained
    figure anywhere (Andrew: "the training shape should not be in the test").

    Built here rather than through scene.build because this scene has no LABEL
    at all — nothing in the frame should score +1.
    """
    unseen = unseen_solids(truth, partner)
    out = []
    for i in range(n):
        scale = pat_mod.SCALE_NAMES[i % len(pat_mod.SCALE_NAMES)]
        out.append((unseen[i % len(unseen)], _C_TEST + i, scale))
    return out


def _sep_specs(cfg, n_each):
    """Each TRAINED figure, alone on the void. The separation measurement
    asks whether the model gives DIFFERENT figures different values, so every
    figure has to appear as the figure, not as somebody's partner.

    The counter offset comes from the solid's INDEX, not from hash(name).
    Python salts str hashing per process, so a hashed counter would draw
    different probe scenes after a restart and the held-out set would silently
    stop being held out — the same defect that broke replay once already.
    """
    out = []
    for si, s in enumerate(sol_mod.TRAIN_FIGURES):
        for i in range(n_each):
            out.append(dict(truth=s, counter=_C_SEP + si * 1000 + i,
                            stream="eval-sep-" + s, no_pattern=True))
    return out


def _field_study(net, cfg, truth, partner, device) -> dict:
    """HOW MUCH DOES EACH MOVEMENT FIELD MOVE THE MODEL'S ANSWER, ALONE.

    For each field: build a base scene, then rebuild it several times with THAT
    FIELD REDRAWN AND EVERY OTHER COORDINATE CARRIED ACROSS BY VALUE — same
    void, same figure, same size, same placement, same colour, same width, one
    thing different. The spread of the model's score on its own figure across
    those variants belongs to that field and nothing else.

    WHY THIS IS WORTH THE FORWARD PASSES. Every other number here answers a
    question about WHETHER: does it find its figure, does it leak onto an
    unseen one, does it order by distance. None of them can answer WHICH — when
    a cell is not invariant, "the augmentation" names five different things at
    once. This separates them, and the separation is only possible because a
    scene is now a movement RECORD rather than a side effect of an rng.

    REPORTED AS A RATIO TO THE MODEL'S OWN RANGE, for the same reason the false
    alarm is: a model whose map is nearly flat has a small spread on every
    field while knowing nothing, and would read as beautifully invariant.

        ~0    the field does not move the answer: invariant to it
        ~1    the field moves the answer as much as the figure itself does

    A field with no freedom returns None rather than 0.0. The segment now has
    a real 2D canvas angle even though its intrinsic geometry remains 1D.
    """
    from spot import motion as mot

    scores = {f: [] for f in mot.FIELDS}
    rendered_all = []
    groups = []
    for b in range(mot.STUDY_BASES):
        counter = _C_FIELD + b * 1000
        stream = "eval-field"
        rng = np.random.default_rng(cfg.seed + b)
        base_c, base_z, base_m = scene_mod.render(cfg, truth, counter, stream,
                                                  partner=partner)

        def region_fn(size, placement, _s=stream, _c=counter):
            probe = mot.Motion(size=size, placement=placement,
                               orientation=np.eye(1),
                               colour=np.zeros(int(cfg.channels)), width=1.0)
            return scene_mod.region_for(cfg, truth, _c, _s, probe)

        for field in mot.FIELDS:
            variants = mot.vary(cfg, base_m, field, mot.STUDY_VARIANTS, rng,
                                truth, region_fn)
            if not variants:
                continue          # no freedom in this field for this figure
            indices = []
            for m in [base_m] + variants:
                c, z, _ = scene_mod.render(cfg, truth, counter, stream,
                                           motion=m, partner=partner)
                indices.append(len(rendered_all))
                rendered_all.append((c, z))
            groups.append((field, indices))

    pmaps = _forward_canvases(
        net, [c for c, _z in rendered_all], device)
    for field, indices in groups:
        vals = []
        for index in indices:
            pm = pmaps[index]
            _c, z = rendered_all[index]
            lab = (z == scene_mod.LABEL)
            if not lab.any():
                continue
            # the figure against the void it stands on, so a shift in the
            # whole map cannot read as sensitivity to the field
            vals.append(float(pm[lab].mean() - pm[~lab].mean()))
        if len(vals) > 2:
            scores[field].append(float(np.std(vals)))

    out = {}
    for f in mot.FIELDS:
        out["field_" + f] = (round(float(np.mean(scores[f])), 4)
                             if scores[f] else None)
    return out


def _mask_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Dice distance between two rendered stroke masks."""
    a, b = np.asarray(a, dtype=bool), np.asarray(b, dtype=bool)
    denom = int(a.sum()) + int(b.sum())
    if denom == 0:
        return 0.0
    return float(1.0 - (2.0 * np.logical_and(a, b).sum() / denom))


def _angle_study(net, cfg, truth, partner, device) -> dict:
    """An ordered angle ruler, not merely an orientation sensitivity bar.

    Each base scene is replayed with only its orientation moved along a known
    SO(d) coordinate plane.  Both requested angular displacement and the
    distance between the actually rendered stroke masks are retained.  The
    latter is the primary ruler because projection and solid symmetries can
    make two distant rotations look alike in the pixels.
    """
    from spot import motion as mot

    observations = []
    rendered_all = []
    metadata_all = []
    for base_i in range(mot.ANGLE_BASES):
        counter = _C_ANGLE + base_i * 1000
        stream = "eval-angle"
        _base_c, base_z, base_m = scene_mod.render(
            cfg, truth, counter, stream, partner=partner)
        base_mask = (base_z == scene_mod.LABEL)
        for fraction in mot.ANGLE_FRACTIONS:
            radians = float(fraction) * np.pi
            orientation = mot.offset_orientation(
                base_m.orientation, radians, plane_index=base_i)
            movement = base_m.replace(orientation=orientation)
            c, z, _ = scene_mod.render(
                cfg, truth, counter, stream, motion=movement, partner=partner)
            rendered_all.append((c, z))
            metadata_all.append(
                (int(base_i), float(fraction), radians,
                 _mask_distance(base_mask, z == scene_mod.LABEL)))

    pmaps = _forward_canvases(
        net, [c for c, _z in rendered_all], device)
    for pm, (_c, z), (
            base_i, fraction, radians, visual_distance) in zip(
                pmaps, rendered_all, metadata_all):
        lab = (z == scene_mod.LABEL)
        if not lab.any() or not (~lab).any():
            continue
        score = float(pm[lab].mean() - pm[~lab].mean())
        observations.append({
            "base": base_i,
            "fraction": round(fraction, 4),
            "radians": round(radians, 6),
            "visual_distance": round(visual_distance, 6),
            "score": round(score, 6),
        })

    visual = grade_mod.ordered_grade(
        [o["visual_distance"] for o in observations],
        [o["score"] for o in observations], seed=31)
    angular = grade_mod.ordered_grade(
        [o["radians"] for o in observations],
        [o["score"] for o in observations], seed=37)
    scores = np.asarray([o["score"] for o in observations], dtype=float)
    return {
        "angle_grade": visual["grade"],
        "angle_grade_p": visual["grade_p"],
        "angle_grade_points": visual["grade_points"],
        "angle_geodesic_grade": angular["grade"],
        "angle_geodesic_grade_p": angular["grade_p"],
        "angle_invariance_spread": (
            round(float(scores.std()), 4) if len(scores) else None),
        "angle_curve": observations,
    }


def _measure(net, cfg, truth, partner, device, n_scenes=9, progress=None,
             include_fields=True):
    """The two metrics and four levels, for one network."""
    out = {}
    if progress:
        progress("memorization scenes")
    mem_specs = _mem_specs(cfg, truth, partner, n_scenes)
    mem_scored = list(_score_scenes(net, cfg, device, mem_specs))
    mem = [zones_mod.read(p, z) for p, z in mem_scored]
    for k, v in zones_mod.average(mem).items():
        out["mem_" + k] = v

    # DOES THE PICTURE RE-FORM IN THE MASK.
    #
    # Read off the SAME memorization scenes, at no extra forward cost — the
    # maps are already in hand. It asks the one question the scalar cannot:
    # inside the figure's own extent, do the strokes outscore the holes?
    #
    # It is here because session 20260727T115113 settled the scalar version.
    # The shape ruler returned grade_p median 0.49 with 3.8% under 0.05 across
    # 1,152 measurements — the null distribution exactly — while the field
    # study showed the score was tracking COLOUR (0.135) an order of magnitude
    # more than size (0.011), placement (0.005), orientation (0.014) or width
    # (0.019). A scalar built from a map that ignores shape cannot order by
    # shape. This reads the map instead. See spot/reform.py.
    if progress:
        progress("does the picture re-form in the mask")
    # THE STROKE WIDTH SETS THE SCALE OF "MISREGISTERED". The scene draws it
    # from a range, so the search radius follows the range's midpoint rather
    # than a constant that would mean something different at each end of it.
    stroke_px = 0.5 * (float(getattr(cfg, "stroke_width_min", 2.0))
                       + float(getattr(cfg, "stroke_width_max", 4.0)))
    out.update(reform_mod.average(mem_scored))
    # AND THE SAME QUESTION ALLOWING FOR A SMALL MISREGISTRATION. A wireframe
    # re-formed two pixels left, or at 95% of size, puts its strokes on the
    # mask's holes: measured, an exact 2 px displacement scores 0.450 and a
    # 0.95 scale scores 0.141, against 1.000 for both once registered. Without
    # this, a picture that DID re-form reads as one that did not — on the
    # measurement this whole project is aimed at, where a null would be
    # believed.
    #
    # BOTH ARE REPORTED AND NEITHER REPLACES THE OTHER. The exact number keeps
    # the sign: an inverted map reads -1.000 exactly and only +0.052
    # registered, because a search that is allowed to move the target can
    # partly align an inversion. Exact says what the map is; registered says
    # what it would be if it were put in the right place.
    mem_alternatives = [
        scene_mod.scale_variants(cfg, truth, spec["counter"], spec["stream"],
                                 reform_mod.SCALE_VARIANTS,
                                 partner=partner)
        for spec in mem_specs]
    out.update(reform_mod.average_registered(
        mem_scored, stroke_px=stroke_px, alternatives=mem_alternatives))
    out.update(reform_mod.calibration([z for _p, z in mem_scored],
                                      stroke_px=stroke_px))

    # AND HOW BLURRED THAT RE-FORMATION IS — the readable scale for the number
    # above. `reform` sat at +0.77 for 185 rows and was reported as the picture
    # re-forming, by me and by report.verdict, when it was the wireframe smeared
    # by about one stroke width. The two endpoints carried on every row bracket
    # the measurement without partitioning it, so nothing caught it except
    # Andrew looking at the mask. See spot/smear.py.
    #
    # A SCALE, NOT A TEST. It is a monotone re-expression of `reform` and adds
    # no information; it is EXPLORATORY in docs/ANALYSIS_PLAN.md and is not in
    # analysis.SECONDARY_FAMILY. It needs no untrained control and touches no
    # baseline cache, so `measurement_protocol` does not move.
    _zl = [z for _p, z in mem_scored]
    _lad = smear_mod.ladder(_zl)
    out.update(smear_mod.measure(out.get("reform"), out.get("reform_fidelity"),
                                 _zl, stroke_px=stroke_px, lad=_lad))
    # AND THE REGISTERED READING, ON THE SAME LADDER. `reform_registered` is the
    # same question allowing a small misregistration, so a picture that re-formed
    # two pixels left reads high there and low above. Without a smear beside it,
    # the registered number had exactly the unlabelled middle that the exact one
    # just stopped having.
    out.update(smear_mod.measure(out.get("reform_registered"),
                                 out.get("reform_registered_fidelity"),
                                 _zl, stroke_px=stroke_px, lad=_lad,
                                 prefix="smear_registered"))

    # THE TEST: unseen figure on a surface, nothing that should score +1.
    test = []
    test_zones = []
    test_by_scale = {scale: [] for scale in pat_mod.SCALE_NAMES}
    surface_info = {scale: [] for scale in pat_mod.SCALE_NAMES}
    if progress:
        progress("unseen test scenes across coarse, medium, and fine")
    test_rendered = []
    for fig, counter, scale in _test_scenes(cfg, truth, partner, n_scenes):
        c, z, info = scene_mod.test_scene(
            cfg, fig, counter, "eval-test", pattern_scale=scale,
            return_info=True)
        test_rendered.append((c, z, info, scale))
    test_pmaps = _forward_canvases(
        net, [c for c, _z, _info, _scale in test_rendered], device)
    for p, (_c, z, info, scale) in zip(test_pmaps, test_rendered):
        report = zones_mod.read(p, z)
        test.append(report)
        test_zones.append(z)
        test_by_scale[scale].append(report)
        surface_info[scale].append(info)
    for k, v in zones_mod.average(test).items():
        out["test_" + k] = v
    out.update(zones_mod.false_alarm_calibration(
        [z for _p, z in mem_scored], test_zones))
    test_scale_average = {}
    for scale in pat_mod.SCALE_NAMES:
        avg = zones_mod.average(test_by_scale[scale])
        test_scale_average[scale] = avg
        for k, v in avg.items():
            out[f"test_{k}_{scale}"] = v
        infos = surface_info[scale]
        if infos:
            out[f"test_surface_freq_{scale}"] = round(
                float(np.mean([i["freq"] for i in infos])), 4)
            out[f"test_surface_period_px_{scale}"] = round(
                float(np.mean([i["period_px"] for i in infos])), 4)

    if progress:
        progress("solid-separation controls")
    specs = _sep_specs(cfg, 3)
    pm, ids = [], []
    for (p, z), spec in zip(_score_scenes(net, cfg, device, specs), specs):
        pm.append(p[z == scene_mod.LABEL])
        ids.append(spec["truth"])
    out.update(zones_mod.solid_separation(pm, ids))

    # THE THIRD MEASUREMENT: IS IT A RULER OR A BOUNCER.
    #
    # Score every shape the model has met in NEITHER role — the unseen platonic
    # solids plus twelve prisms and antiprisms that were never in any batch —
    # and ask whether the score falls off with how different the shape LOOKS.
    # See spot/grade.py: the distance comes from the rendered pictures, not from
    # a definition, because the obvious definition (edge count) disagrees with
    # the pixels and would have measured the model against a wrong ruler.
    #
    # This is the only measurement here that can confirm or refute the premise.
    # finds and false-alarm are both yes-or-no; a model that rejects a nearly
    # identical shape and a wildly different one with equal force passes both
    # and is not a measure of difference at all.
    # THE RULER IS SWEPT ACROSS SURFACE PERIOD, AND IT IS NOT POOLED.
    #
    # v8 reported one pooled grade over three material bands and read it as
    # null: mean -0.009, t -1.0, 2 of 96 cells under p=0.05. Split by band the
    # same cells read +0.113 at medium (t +5.9, 14 cells) and -0.103 at fine
    # (t -6.2), both growing monotonically with depth and consistent in sign
    # across all six figures. The pooled number was the average of a real
    # positive and a real negative, and it destroyed both.
    #
    # So the axis is swept in RENDERED PIXELS (patterns.SURFACE_PERIODS_PX) —
    # the v8 bands were cycles per tile, so their pixel period drifted with
    # figure scale, and pixel period against a 2-4 px stroke is what the sign
    # flip depends on. The pooled grade is still computed and still reported,
    # but as a diagnostic: if it disagrees with the swept curve, it is the
    # pooled number that is wrong.
    periods = pat_mod.SURFACE_PERIODS_PX
    obs = []
    obs_by_period = {p: [] for p in periods}
    if progress:
        progress(f"visual-distance ruler swept over {len(periods)} "
                 f"surface periods")
    grade_rendered = []
    for si, shape in enumerate(grade_mod.test_shapes(truth, partner)):
        for k, period in enumerate(periods):
            c, z = scene_mod.test_scene(
                cfg, shape, _C_GRADE + si * 100 + k, "eval-grade",
                period_px=period)
            grade_rendered.append((c, z, shape, period))
    grade_pmaps = _forward_canvases(
        net, [c for c, _z, _shape, _p in grade_rendered], device)
    for pm, (_c, z, shape, period) in zip(grade_pmaps, grade_rendered):
        m = (z == scene_mod.PARTNER)
        if m.any():
            # the figure's own strokes, against the surface it stands on,
            # so overall brightness cannot masquerade as an ordering
            item = (shape, float(pm[m].mean()
                                 - pm[z == scene_mod.PATTERN].mean()))
            obs.append(item)
            obs_by_period[period].append(item)
    out.update(grade_mod.grade(truth, obs))
    swept = []
    for period in periods:
        one = grade_mod.grade(truth, obs_by_period[period])
        tag = f"p{str(period).replace('.', '_')}"
        for key, value in one.items():
            out[f"grade_{tag}{key.removeprefix('grade')}"] = value
        swept.append(one.get("grade"))
        # READABILITY AT THIS PERIOD, so degeneracy cannot pass as inversion.
        #
        # A grade near zero has two completely different causes: the model
        # orders nothing, or the model SEES nothing because the surface has
        # become the same spatial scale as the strokes. At 6 px against a 2-4 px
        # stroke that is a live possibility, and the two are opposite readings
        # of the same number. This is the mean absolute response gap between a
        # figure's strokes and the surface under them: at floor, the figure was
        # not visible and no ordering claim can be made at that rung.
        gaps = [abs(v) for _shape, v in obs_by_period[period]]
        out[f"grade_{tag}_contrast"] = (
            round(float(np.mean(gaps)), 4) if gaps else None)
    out["grade_swept_periods_px"] = list(periods)
    out["grade_swept"] = swept
    # WHERE IT INVERTS, as a number with units rather than a bracket.
    out.update(grade_mod.crossover(periods, swept))

    # FALSE ALARM AS A RATIO TO THE MODEL'S OWN RANGE.
    #
    # The raw gap (unseen figure minus its surface) is confounded with how
    # loudly the model responds to anything at all: across the original 80-cell
    # live run it correlated -0.513 with the model's own demonstrated range,
    # and a model whose map is nearly flat scores a raw alarm near zero while
    # knowing nothing. Four cells were being reported as "knows its figure" on
    # exactly that basis.
    #
    # Dividing by (own figure - void) from the memorization scene asks the
    # question that was meant: how strongly does it react to a wireframe it has
    # never seen, RELATIVE to how strongly it reacts to its own?
    #     ~1.0  it cannot tell them apart at all: an edge detector
    #     ~0.0  an unseen figure reads like the surface: it knows its own
    #     < 0   it actively suppresses unseen figures
    # Measured this way the live run reads +0.49 / +0.51 / -0.12 / -0.14 for
    # n1..n4 — clean and monotone in capacity, where the raw number was not.
    mem_average = {k.removeprefix("mem_"): v for k, v in out.items()
                   if k.startswith("mem_")}
    test_average = {k.removeprefix("test_"): v for k, v in out.items()
                    if k.startswith("test_")
                    and not any(k.endswith("_" + s)
                                for s in pat_mod.SCALE_NAMES)}
    rng = out.get("mem_label_score", 0.0) - out.get("mem_void_score", 0.0)
    # a model with no range has no ratio; reporting one would be division noise
    out["test_false_alarm_ratio"] = zones_mod.false_alarm_ratio(
        mem_average, test_average)
    for scale in pat_mod.SCALE_NAMES:
        out[f"test_false_alarm_ratio_{scale}"] = zones_mod.false_alarm_ratio(
            mem_average, test_scale_average[scale])

    # EVERY VARIATION OF MOVEMENT AS ITS OWN FIELD. Divided by the model's own
    # range for the same reason the false alarm is — a flat map is not invariant,
    # it is silent, and without this it would score as the most invariant model
    # in the grid.
    if include_fields:
        if progress:
            progress("isolated movement-field measurements")
        raw = _field_study(net, cfg, truth, partner, device)
        for k, v in raw.items():
            out[k] = (round(float(v) / rng, 4)
                      if v is not None and rng > 0.05 else None)
    if progress:
        progress("ordered angular-similarity ruler")
    angle = _angle_study(net, cfg, truth, partner, device)
    for k, v in angle.items():
        if k == "angle_invariance_spread":
            out[k] = (round(float(v) / rng, 4)
                      if v is not None and rng > 0.05 else None)
        else:
            out[k] = v
    return out


_BASELINE: dict = {}


def _baseline_key(cfg, truth: str) -> str:
    """Identity of an untrained network and its scenes.

    Batch size changes only how training examples share an optimizer update.
    Before training it cannot change weights, scenes, or measurements, so
    recomputing the same nine-network control for b=1,2,3,4 was pure waste.

    THE TRAINING SEED IS EXCLUDED FOR A STRONGER REASON THAN COST, and it has
    to be excluded now that the seed is the replicate axis (deep.GRID_SEEDS).

    Cost first: leaving it in would compute a separate nine-network control for
    every seed of every cell — 132 controls where 33 describe the same thing.
    The control is already an average over nine random inits, and nine inits
    drawn from `seed` and nine drawn from `seed + 1009` are nine draws from the
    identical distribution.

    But the real reason is the ERROR BAR. Every headline is reported as
    (trained - untrained). If each seed subtracted its OWN noisy estimate of
    the baseline, the seed-to-seed spread this run exists to measure would
    contain the noise of the baseline estimate as well as the variation in
    training — inflating exactly the interval that has to be tight enough to
    resolve the angle arm. One shared control per (architecture, figure) makes
    the spread mean what it says: how far two trained runs of one cell diverge.
    """
    import dataclasses
    payload = dataclasses.asdict(cfg)
    payload.pop("batch_size", None)
    payload.pop("seed", None)
    # THE PROTOCOL NUMBER INVALIDATES CACHED CONTROLS WHEN THE MEASUREMENT SET
    # CHANGES. A cache written before `reform` existed has no reform key, and
    # `base.get("reform")` would return None, so _evaluate would skip the excess
    # SILENTLY and every row would carry a raw reform with no control beside it.
    # That is precisely "nothing stale may pose as live". 2 adds reform.
    raw = json.dumps(
        {"cfg_without_batch": payload, "truth": truth,
         "angle_protocol": 1, "measurement_protocol": 3},
        sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()


def _checkpoint_matches(st, cfg, truth, partner) -> bool:
    """A rolling checkpoint belongs to this exact cell, including its figure.

    The config hash deliberately excludes the grid's replica/figure axis.
    Therefore a roster change can map the same r-index to a different truth
    while leaving cfg.sha256() unchanged. Checking only the hash would resume
    another figure's weights into this one.
    """
    return (st.get("config_sha256") == cfg.sha256()
            and st.get("truth") == truth
            and st.get("partner") == partner)


def _untrained_baseline(cfg, truth, partner, device, seeds=9, progress=None,
                        cache_dir=None):
    """THE CONTROL, cached per (config, truth solid).

    A fresh network of the same architecture, measured exactly the way the
    trained one is, averaged over several inits. It cannot change during a run,
    and recomputing it every rung would cost more than the training between
    rungs.

    NINE SEEDS, NOT THREE, and the reason is a mistake this made in the live
    run. The headline number is (trained - untrained) / sd(untrained), so the
    SPREAD is a denominator — and a standard deviation from three samples is
    itself wildly noisy. Measured at 330 minutes into the 2026-07-26 run:

        n   raw finds   untrained   sd(untrained)   reported sigma
        1     0.866       0.618        0.1089           +2.3
        2     0.904       0.389        0.0545           +9.4
        3     0.972       0.578        0.1577           +2.5
        4     0.961       0.339        0.1063           +5.8

    Raw finds rises smoothly with capacity — 0.866, 0.904, 0.972, 0.961. The
    reported sigma zigzags violently, and the n2 "spike" of +9.4 is entirely
    its small denominator. Worse, the allocator weights on sigma, so n2 hoarded
    budget it had not earned: depth 581-721 against 309-386 everywhere else.

    Nine seeds costs about 15 s per cell, once, cached. It is the cheapest
    honest fix; the alternative is a headline number that reports the noise in
    a three-sample variance estimate.
    """
    import torch
    import dataclasses
    key = _baseline_key(cfg, truth)
    if key in _BASELINE:
        return _BASELINE[key]
    cache_path = None
    if cache_dir is not None:
        cache_path = Path(cache_dir) / f"{key}.json"
        if cache_path.is_file():
            try:
                saved = json.loads(cache_path.read_text(encoding="utf-8"))
                val = saved["untrained"]
                val_sd = saved["untrained_sd"]
                _BASELINE[key] = (val, val_sd)
                return _BASELINE[key]
            except (OSError, ValueError, KeyError, TypeError):
                pass
    acc: dict = {}
    for s in range(seeds):
        def seed_progress(stage, _s=s):
            if progress:
                progress(f"untrained control {_s + 1}/{seeds}: {stage}")

        net = spot_model.build(dataclasses.replace(cfg, seed=cfg.seed + 977 * s))
        net = net.to(device)
        for k, v in _measure(net, cfg, truth, partner, device,
                             n_scenes=6, progress=seed_progress,
                             include_fields=False).items():
            if isinstance(v, (int, float)):
                acc.setdefault(k, []).append(float(v))
        del net
        if device == "cuda":
            torch.cuda.empty_cache()
    val = {k: round(float(np.mean(v)), 4) for k, v in acc.items()}
    val_sd = {k: round(float(np.std(v)), 4) for k, v in acc.items()}
    _BASELINE[key] = (val, val_sd)
    if cache_path is not None:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            temp = cache_path.with_suffix(".tmp")
            temp.write_text(json.dumps(
                {"key": key, "truth": truth, "seeds": int(seeds),
                 "untrained": val, "untrained_sd": val_sd}),
                encoding="utf-8")
            os.replace(temp, cache_path)
        except OSError:
            pass
    return _BASELINE[key]


# The numbers whose untrained value is worth carrying in every row. The full
# baseline is written once to baseline.json; these are the ones a person reads.
# WHAT CARRIES AN UNTRAINED CONTROL. The test no longer contains the trained
# figure, so test_finds_image and test_label_minus_partner do not exist — there
# is no LABEL in a test scene. The test's number is now how far an UNSEEN
# wireframe outranks the bare surface it sits on: high means an edge detector,
# zero means it has learned the specific figure.
# `reform` joins the headlines because it is the END-STATE TEST (CLAUDE.md §2)
# and, like every other one, an untrained net does not sit at zero on it — it
# responds to whatever local contrast the strokes carry, so the trained number
# alone is not evidence. That mistake has been made on this project before.
_HEADLINE = ("mem_finds_image", "test_false_alarm_ratio", "grade",
             "angle_grade", "test_partner_minus_pattern", "solid_separation",
             "reform", "reform_fidelity", "reform_registered",
             "reform_registered_fidelity")


def _evaluate(net, cfg, truth, partner, device, n_scenes=9, progress=None,
              baseline_dir=None):
    def trained_progress(stage):
        if progress:
            progress(f"trained network: {stage}")

    out = _measure(
        net, cfg, truth, partner, device, n_scenes,
        progress=trained_progress)
    base, base_sd = _untrained_baseline(
        cfg, truth, partner, device, progress=progress,
        cache_dir=baseline_dir)
    for k in _HEADLINE:
        b = base.get(k)
        v = out.get(k)
        if b is None or v is None:
            continue
        out[k + "_untrained"] = b
        out[k + "_excess"] = round(float(v) - b, 4)
        sd = base_sd.get(k, 0.0)
        # HOW MANY UNTRAINED SPREADS AWAY. This is the number that says whether
        # anything happened. "+0.041 above untrained" meant nothing until it was
        # put beside a spread of 0.058.
        out[k + "_sigma"] = (round(float(v - b) / sd, 2) if sd > 1e-6 else None)
    return out


def train(cfg: SpotConfig, out_dir, *, steps=None, max_seconds=None,
          figure_index: int = 0, figure: str | None = None,
          seed_index: int = 0):
    """Train one configuration to `steps`, resuming from its checkpoint.

    `figure_index` selects the TRUTH SOLID from the complexity ladder — 1D
    through 5D, E1 through E80. It used to be called `replica`, which was
    actively misleading: it is the FIGURE axis, and the run's real replicate
    axis is the seed carried in `cfg.seed` (see deep.GRID_SEEDS). Two cells
    that differ in `figure_index` are two different known complexities; two
    that differ only in `cfg.seed` are two rolls of the same die, which is the
    pair the error bars are computed from.
    """
    import torch

    harden(cfg.seed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    # THE DEVICE IS PROVEN BY A REAL KERNEL, not by is_available(). See
    # spot/device.py — a CPU-only torch build reports CUDA absent, but a
    # BROKEN cuda build reports it present and then cannot compute, which is
    # the failure APEX has already paid for once.
    device = device_mod.resolve()

    # THE FIGURE BY NAME WHEN THE CALLER HAS ONE. The angle arm trains nine
    # figures that are not on the main ladder (solids.ANGLE_ARM), so indexing a
    # global roster cannot reach them — and indexing a global roster is what
    # produced the field called "replica" that actually held a figure index.
    # `figure_index` remains for the main ladder and stays the reported column.
    truth = (str(figure) if figure else
             sol_mod.TRAIN_FIGURES[figure_index % len(sol_mod.TRAIN_FIGURES)])
    # NO PARTNER. Kept as a name because the cell's plumbing threads it into
    # scene specs and checkpoint records, but it is no longer a pairing — the
    # test scene picks the second figure from its own counter, and nothing in
    # training uses this at all now that every negative is void.
    partner = ""
    net = spot_model.build(cfg).to(device)
    # muP LIVES HALF IN THE OPTIMIZER. Passing one flat learning rate to
    # every parameter is standard parametrization no matter how the model
    # is initialised — see spot/model.param_groups.
    opt = torch.optim.SGD(spot_model.param_groups(net, cfg),
                          momentum=cfg.momentum)
    ck = out / "checkpoint.pt"
    step0 = 0
    updates0 = 0
    if ck.is_file():
        try:
            st = torch.load(ck, map_location=device, weights_only=False)
            if _checkpoint_matches(st, cfg, truth, partner):
                net.load_state_dict(st["state"])
                opt.load_state_dict(st["optimizer"])
                step0 = int(st["step"])
                updates0 = int(st.get("optimizer_updates", step0))
        except Exception:
            step0 = 0

    meta = {"n_nodes": cfg.n_nodes, "batch_size": cfg.batch_size,
            "figure_index": figure_index, "seed": cfg.seed,
            "truth": truth, "partner": partner,
            "edges": sol_mod.counts(truth)["edges"],
            "vertices": sol_mod.counts(truth)["vertices"],
            # NO PARTNER EDGE COUNT — THERE IS NO PARTNER. It was
            # `counts(partner)["edges"]`, which raised `unknown solid ''` the
            # moment the pairing was removed and would have killed the run on
            # its first cell. The column stays as None rather than being
            # dropped, so a reader of an old row and a new one sees the same
            # schema and can tell which regime produced it.
            "partner_edges": None,
            "depth_unit": "positive_examples",
            "config_sha256": cfg.sha256()}

    progress_step = {"value": step0}

    def measurement_progress(phase):
        """Small atomic heartbeat; never rewrite the 14 MB visual payload."""
        try:
            temp = out / "progress.tmp.json"
            final = out / "progress.json"
            temp.write_text(json.dumps(
                {"phase": str(phase), "step": int(progress_step["value"]),
                 "truth": truth, "n_nodes": cfg.n_nodes,
                 "batch_size": cfg.batch_size, "time": time.time()}),
                encoding="utf-8")
            os.replace(temp, final)
        except OSError:
            pass

    # DO NOT LEAVE THE GUI BLANK DURING THE FIRST BASELINE.  The evaluation is
    # intentionally thorough and can take minutes; an immediate untrained mask
    # proves which cell and scene are active before that work begins.
    _write_viz(
        net, cfg, truth, partner, device, out,
        {"step": step0, "phase": "starting — untrained mask", **meta})

    total = max(0, int(steps) - step0)
    if total == 0:
        # ALREADY AT THIS RUNG — STILL MEASURE IT. The early return used to bail
        # out here with just a step number, so a config that reached the rung in
        # an earlier session wrote a row with no metrics at all, which reads in
        # the report as a row of zeros. On the first resume that was 8 of 10
        # rows. A checkpoint that is already deep is exactly the one that
        # matters.
        row = {"step": step0, "note": "already at target", **meta}
        row.update(_evaluate(
            net, cfg, truth, partner, device, progress=measurement_progress,
            baseline_dir=out.parent / "_baselines"))
        _write_viz(net, cfg, truth, partner, device, out, row)
        del net, opt
        if device == "cuda":
            torch.cuda.empty_cache()
        return row

    bal = FluidBalance(cfg)
    B = int(cfg.batch_size)
    t0 = time.time()
    stopped = None
    loss = None
    spread = None
    sample = step0
    updates = updates0
    target_sample = step0 + total
    while sample < target_sample:
        if (max_seconds is not None and (updates - updates0) % 20 == 0
                and updates > updates0 and (time.time() - t0) > max_seconds):
            stopped = {"reason": "time_budget", "at_step": sample}
            break
        current_b = min(B, target_sample - sample)
        xn, zn = _build_batch(cfg, truth, partner, sample, current_b)
        x = torch.from_numpy(xn).to(device)
        tmap = torch.from_numpy(
            np.stack([scene_mod.target_map(z) for z in zn])).to(device)

        opt.zero_grad(set_to_none=True)
        pmap = net.pixel_map(x)
        pos_frac = float((tmap > 0).float().mean().item())
        w_pos, w_neg = bal.weights(pos_frac)
        w = torch.where(tmap > 0, torch.full_like(tmap, w_pos),
                        torch.full_like(tmap, w_neg))
        loss = (w * (pmap - tmap).pow(2)).mean()
        spread = pmap.std()
        push = bal.anti_collapse_coefficient()
        if push > 0.0:
            loss = loss + push * torch.clamp(bal.scale - spread, min=0.0)
        loss.backward()
        opt.step()
        bal.observe(float(spread.detach().item()))
        sample += current_b
        updates += 1

    at = int(sample)
    row = {"step": at,
           "optimizer_updates": int(updates),
           "loss": round(float(loss.detach().item()), 4) if loss is not None else None,
           "map_spread": round(float(spread.detach().item()), 5) if spread is not None else None,
           "balance_tension": round(bal.tension, 4), **meta}
    progress_step["value"] = at
    # Training for this rung is complete. Publish its masks BEFORE the
    # multi-network baseline and full measurement so the live view follows the
    # run rather than appearing frozen until every statistic is ready.
    _write_viz(
        net, cfg, truth, partner, device, out,
        {**row, "phase": "measuring rung"})
    # Evaluation deliberately takes minutes on the first cell. Each stage
    # updates progress.json so the GUI can remain truthful and responsive
    # without reparsing/repainting its large image payload.
    row.update(_evaluate(
        net, cfg, truth, partner, device, progress=measurement_progress,
        baseline_dir=out.parent / "_baselines"))
    if stopped:
        row["stopped"] = stopped

    torch.save({"state": net.state_dict(), "optimizer": opt.state_dict(),
                "step": at, "optimizer_updates": int(updates),
                "config_sha256": cfg.sha256(),
                "truth": truth, "partner": partner}, ck)

    # EVERY RUNG IS KEPT, NOT JUST THE LATEST (Andrew 2026-07-26: "save each
    # model"). checkpoint.pt is the resume point and gets overwritten; these are
    # the run's actual record. The question this project asks is what happens
    # BETWEEN memorization and whatever comes after, and that question can only
    # be asked afterwards if the intermediate models still exist. A single
    # rolling checkpoint throws away the whole trajectory and keeps the end.
    #
    # The cost is small: these networks are 1-4 nodes. Weights only — no
    # optimizer state — because a snapshot is for reading, not resuming, and
    # the optimizer roughly doubles the file.
    try:
        mdir = out / "models"
        mdir.mkdir(exist_ok=True)
        torch.save({"state": net.state_dict(), "step": at,
                    "optimizer_updates": int(updates),
                    "truth": truth, "partner": partner,
                    "n_nodes": cfg.n_nodes, "batch_size": cfg.batch_size,
                    # THE REPLICATE AXIS BELONGS IN THE SNAPSHOT. It was the
                    # one identifying field missing from it: `batch_size` is
                    # retired and pinned at 1, while `seed_index` is what
                    # actually distinguishes two cells of the same figure at
                    # the same width (CLAUDE.md §3). Without it, anything
                    # reading snapshots back — spot/ensemble.py first — cannot
                    # tell four replicates apart and silently merges them.
                    "seed_index": int(seed_index), "seed": int(cfg.seed),
                    "config_sha256": cfg.sha256()},
                   mdir / f"step_{at:09d}.pt")
    except OSError:
        pass
    with (out / "metrics.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    base, base_sd = _untrained_baseline(
        cfg, truth, partner, device, cache_dir=out.parent / "_baselines")
    try:
        (out / "baseline.json").write_text(
            json.dumps({"untrained": base, "untrained_sd": base_sd,
                        "truth": truth, "partner": partner}),
            encoding="utf-8")
    except OSError:
        pass
    _write_viz(net, cfg, truth, partner, device, out, row)
    measurement_progress("measured")

    del net, opt
    if device == "cuda":
        torch.cuda.empty_cache()
    return row


def _write_viz(net, cfg, truth, partner, device, out, row):
    """What the GUI draws: both scenes, their zones, and the score maps.

    TRAINING is a genuine training scene — the truth wireframe on the random
    void, no pattern, built exactly the way a batch member is. TEST is the
    pattern with the partner figure on it and the truth figure on top. Andrew
    asked to see both together with the masks made for them, so both are
    written every time and neither can quietly go missing.

    `viz.json` is the live view and is deliberately overwritten.  The compact
    score/target arrays are ALSO retained at every rung under masks/ beside the
    matching models/step_*.pt snapshot.  This preserves the visual trajectory
    without duplicating the multi-megabyte RGB JSON eighteen times per cell.
    """
    import torch
    step = int(row.get("step") or 0)
    # The last update that actually entered the optimizer. At step zero this
    # is the first planned batch member. Using the same counter and stream as
    # _build_batch means the GUI shows what training received, not a fixed
    # reference picture that misleadingly stays in one place.
    training_sample_step = max(0, step - 1)
    training_counter = training_sample_step * COUNTER_STRIDE
    training_motion = {}
    test_motion = {}

    def _movement_payload(movement, sample_step, counter, figure):
        from spot import motion as mot
        top, left, side = mot.geometry_of(cfg, figure, movement)
        scale = round(float(movement.size), 4)
        return {
            "sample_step": int(sample_step),
            "counter": int(counter),
            "placement_fraction": [
                round(float(movement.placement[0]), 4),
                round(float(movement.placement[1]), 4),
            ],
            "top_px": int(top),
            "left_px": int(left),
            "side_px": int(side),
            "size_fraction": scale,
            "scale_fraction": scale,
            "width_px": round(float(movement.width), 3),
            "colour": [round(float(x), 4) for x in movement.colour],
            "orientation_dimension":
                int(sol_mod.orientation_dimension(figure)),
            "orientation_matrix":
                np.asarray(movement.orientation).round(4).tolist(),
        }

    panels = []
    mask_archive = {}
    for tag in ("training", "test"):
        if tag == "test":
            specs = _test_scenes(cfg, truth, partner, 9)
            test_index = step % len(specs)
            test_figure, test_counter, test_scale = specs[test_index]
            c, z, movement = scene_mod.test_scene(
                cfg, test_figure, test_counter, "eval-test",
                pattern_scale=test_scale, return_motion=True)
            test_motion = _movement_payload(
                movement, test_index, test_counter, test_figure)
            test_motion.update(
                figure=test_figure, material_scale=test_scale,
                sample_index=test_index, sample_count=len(specs))
        else:
            c, z, movement = scene_mod.render(
                cfg, truth, training_counter, "pos", partner=partner)
            training_motion = _movement_payload(
                movement, training_sample_step, training_counter, truth)
        with torch.no_grad():
            p = net.pixel_map(torch.from_numpy(c[None]).to(device))[0]
            p = p.detach().cpu().numpy()
        mask_archive[tag + "_score"] = p.astype(np.float16)
        mask_archive[tag + "_zones"] = z.astype(np.uint8)
        img = (((c.transpose(1, 2, 0) + 1) * 127.5).clip(0, 255)
               ).astype("uint8").tolist()
        panels.append({"tag": tag, "img": img, "map": p.round(4).tolist(),
                       "zones": z.astype(int).tolist(),
                       **zones_mod.read(p, z)})

    # HISTORICAL MASKS, ONE FILE PER MEASUREMENT RUNG.  Atomic replacement
    # means a killed process can leave at worst an ignorable .tmp.npz, never a
    # corrupt artifact carrying the final name.
    try:
        mask_dir = out / "masks"
        mask_dir.mkdir(exist_ok=True)
        final = mask_dir / f"step_{step:09d}.npz"
        temp = mask_dir / f"step_{step:09d}.tmp.npz"
        np.savez_compressed(
            temp,
            step=np.asarray([step], dtype=np.int64),
            scene_version=np.asarray([int(cfg.scene_version)], dtype=np.int64),
            **mask_archive)
        os.replace(temp, final)
    except OSError:
        # As with the live GUI JSON, an optional view must never stop training.
        pass

    # ---- EVERY TRAINING MASK CLASS --------------------------------------
    # The batch does not blend these into one ambiguous canvas. It samples a
    # positive and one of three negative classes. Show every class explicitly,
    # with coarse/medium/fine surfaces separated so "pattern negative" cannot
    # hide a scale the network never saw.
    training_mixes = []
    try:
        def _mix_payload(name, description, c, z, scale=None):
            stride = max(1, c.shape[1] // 96)
            return {
                "name": name,
                "description": description,
                "scale": scale,
                "img": (((c[:, ::stride, ::stride].transpose(1, 2, 0) + 1)
                         * 127.5).clip(0, 255)).astype("uint8").tolist(),
                "zones": z[::stride, ::stride].astype("uint8").tolist(),
                "positive_pixels": int((z == scene_mod.LABEL).sum()),
            }

        # Gallery examples change with the measured rung as well. They remain
        # separate class examples, while the large MASKS training panel above
        # is the exact last positive batch member.
        mc = 980_000 + training_sample_step * COUNTER_STRIDE
        c, z = scene_mod.build(
            cfg, truth, mc, "viz-mix-positive", partner=partner,
            no_pattern=True)
        training_mixes.append(_mix_payload(
            "positive figure", "truth stroke is +1; void is -1", c, z))

        c, z = scene_mod.build(
            cfg, partner, mc + 1, "viz-mix-partner", partner=truth,
            no_pattern=True, truth_is_label=False)
        training_mixes.append(_mix_payload(
            "negative figure", "partner stroke and void are both -1", c, z))

        for i, scale in enumerate(pat_mod.SCALE_NAMES):
            c, z, info = scene_mod.pattern_only(
                cfg, mc + 2 + i, "viz-mix-pattern",
                pattern_scale=scale, return_info=True)
            training_mixes.append(_mix_payload(
                f"negative material — {scale}",
                f"{info['freq']} cycles/tile · {info['period_px']} px period",
                c, z, scale=scale))

        c, z = scene_mod.void_only(cfg, mc + 9, "viz-mix-void")
        training_mixes.append(_mix_payload(
            "negative void", "every random-field pixel is -1", c, z))
    except Exception:
        # A gallery is observability, never a reason to stop the experiment.
        training_mixes = []
    # ---- THE FIELD STRIP -------------------------------------------------
    #
    # A bar chart of per-field sensitivity says WHICH field moves the model.
    # It does not say what that field IS. So each field also carries three
    # thumbnails — the base scene and two scenes differing in that field ALONE
    # — because "placement = 0.06 and colour = 0.64" means very little until you
    # have seen that the colour row is the same wireframe in the same spot in a
    # different colour, and the placement row is the same wireframe in the same
    # colour somewhere else. Andrew asked for the visuals to fit the change;
    # this is the part of the change that was invisible.
    #
    # Thumbnails are strided, not resampled. Every other picture in this
    # project avoids resampling so a blur cue cannot enter, and a preview that
    # smooths what the model sees would be a preview of something else.
    fields = []
    try:
        from spot import motion as mot
        fc, fs = 970_000, "viz-field"
        base_c, base_z, base_m = scene_mod.render(cfg, truth, fc, fs,
                                                  partner=partner)
        frng = np.random.default_rng(int(cfg.seed) + 17)
        bit_costs = mot.bits(cfg, truth)

        def _thumb(c, px=72):
            s = max(1, c.shape[1] // px)
            a = c[:, ::s, ::s]
            return (((a.transpose(1, 2, 0) + 1) * 127.5).clip(0, 255)
                    ).astype("uint8").tolist()

        def _region(size, placement):
            probe = mot.Motion(size=size, placement=placement,
                               orientation=np.eye(1),
                               colour=np.zeros(int(cfg.channels)), width=1.0)
            return scene_mod.region_for(cfg, truth, fc, fs, probe)

        for f in mot.FIELDS:
            vs = mot.vary(cfg, base_m, f, 2, frng, truth, _region)
            thumbs = [_thumb(base_c)]
            zone_thumbs = [base_z[::max(1, base_z.shape[0] // 72),
                                  ::max(1, base_z.shape[1] // 72)
                                  ].astype("uint8").tolist()]
            for m in vs:
                c2, z2, _m2 = scene_mod.render(cfg, truth, fc, fs, motion=m,
                                               partner=partner)
                thumbs.append(_thumb(c2))
                zs = max(1, z2.shape[0] // 72)
                zone_thumbs.append(z2[::zs, ::zs].astype("uint8").tolist())
            fields.append({"name": f, "bits": bit_costs.get(f),
                           "sensitivity": row.get("field_" + f),
                           "free": bool(vs), "thumbs": thumbs,
                           "zone_thumbs": zone_thumbs})
    except Exception:
        # the field strip is a view, never a reason for a run to stop
        fields = []

    # ---- THE PHOTOGRAPHS -------------------------------------------------
    # Real images, run through this cell's map at every measured rung, beside
    # an untrained net of the same architecture. NO SCORE IS PRODUCED and none
    # can be: a photograph has no target mask, so there is nothing to be right
    # about. It is a look, not a measurement — see spot/photos.py and the
    # EXPLORATORY section of docs/ANALYSIS_PLAN.md.
    #
    # Wrapped like the field strip below it: a view is never a reason for a run
    # to stop, and a missing photos/ folder simply means an empty tab.
    try:
        import dataclasses as _dc
        from spot import photos as photo_mod
        if photo_mod.available():
            control = spot_model.build(
                _dc.replace(cfg, seed=cfg.seed + 977)).to(device)
            photo_view = photo_mod.look_with_control(net, control, device)
            del control
            if device == "cuda":
                torch.cuda.empty_cache()
        else:
            photo_view = {"photos": []}
    except Exception:
        photo_view = {"photos": []}

    try:
        (out / "viz.json").write_text(json.dumps(
            {"panels": panels, "training_mixes": training_mixes,
             "photo_view": photo_view,
             "training_motion": training_motion, "test_motion": test_motion,
             "fields": fields, "step": row.get("step"),
             "phase": row.get("phase") or "measured",
             "n_nodes": cfg.n_nodes, "batch_size": cfg.batch_size,
             "figure_index": row.get("figure_index"), "seed": cfg.seed,
             "truth": truth, "partner": partner,
             "edges": row.get("edges"), "vertices": row.get("vertices"),
             "canvas_size": cfg.image_size * cfg.aug_context_canvas_multiplier,
             "dimension": sol_mod.dimension(truth),
             "complexity_position":
                 int(sol_mod.TRAIN_FIGURES.index(truth)) + 1,
             "complexity_count": len(sol_mod.TRAIN_FIGURES),
             "next_truth": sol_mod.TRAIN_FIGURES[
                 (sol_mod.TRAIN_FIGURES.index(truth) + 1)
                 % len(sol_mod.TRAIN_FIGURES)],
             # NO PARTNER EDGE COUNT — THERE IS NO PARTNER. It was
            # `counts(partner)["edges"]`, which raised `unknown solid ''` the
            # moment the pairing was removed and would have killed the run on
            # its first cell. The column stays as None rather than being
            # dropped, so a reader of an old row and a new one sees the same
            # schema and can tell which regime produced it.
            "partner_edges": None,
             **{k: row.get(k) for k in row
                if k.startswith((
                    "mem_", "test_", "solid_", "field_", "grade", "angle_"))}}),
            encoding="utf-8")
    except OSError:
        pass
