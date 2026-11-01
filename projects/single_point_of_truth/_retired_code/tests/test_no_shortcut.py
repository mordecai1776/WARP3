# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_no_shortcut.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_no_shortcut.py
#  Used by   : pytest.
#  Uses      : numpy; spot/{config,truth,compose,noise}.
#  Description:
#    THE SHORTCUT TRIPWIRE — the one measurement that decides whether a run
#    means anything.
#
#    The per-pixel objective asks the model to mark WHERE the picture is inside
#    a bigger canvas. If a cheap local statistic already answers that, the model
#    will learn the statistic and the run measures nothing about concepts. This
#    is not hypothetical — it has now happened twice:
#
#      white-noise void   local neighbour correlation separated picture from
#                         background almost perfectly. Separation climbed to
#                         +1.7 while structure match sat frozen at -0.21.
#      mixed void, equal  AUC 0.705. Better, not fixed. In the live run the
#      family odds        13-node models had the HIGHEST separation (+1.28) and
#                         the WORST structure excess (-0.22) — capacity buying
#                         the shortcut, exactly what an AUC of 0.7 predicts.
#
#    So it is measured, in the test suite, as an AUC: sample 11x11 windows that
#    lie entirely on the picture and entirely off it, and ask how well one
#    number ranks them apart. 0.50 means the statistic is useless for finding
#    the picture, which is what we want. 1.00 means it finds it alone.
#
#    The bound is deliberately loose (0.30..0.62). This test is not certifying
#    a precise value — the estimate swings with the augment draw, since a
#    downscaled picture is itself smoother. It exists to catch the SHORTCUT
#    COMING BACK, and both failures above sit far outside the bound.
#  User intention (Andrew 2026-07-25):
#    Asked whether white noise was still in the background. It was, at equal
#    odds, and checking properly is what turned up the remaining shortcut.
#    "One measurement was not a measurement" — hence several seeds here.
# ============================================================================
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from spot import compose
from spot.config import SpotConfig
from spot.noise import FAMILIES, ROUGH_FAMILIES, void
from spot.truth import load_truth

ROOT = Path(__file__).resolve().parent.parent
WINDOW = 11


def _auc(a, b):
    """P(a random picture window outranks a random background window)."""
    x = np.concatenate([a, b])
    y = np.concatenate([np.ones(len(a)), np.zeros(len(b))])
    r = np.argsort(np.argsort(x)) + 1.0
    n1, n0 = len(a), len(b)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _smoothness(patch):
    """Horizontal neighbour correlation — the statistic that gave it away."""
    h = float(np.corrcoef(patch[:, :, :-1].ravel(), patch[:, :, 1:].ravel())[0, 1])
    return 0.0 if np.isnan(h) else h


def _separability(cfg, truth_array, seed, n_canvases=40, per_canvas=80):
    """How well local smoothness alone finds the picture in its canvas."""
    on, off = [], []
    rng = np.random.default_rng(seed)
    for i in range(seed * 1000, seed * 1000 + n_canvases):
        canvas, mask = compose.positive(truth_array, cfg, i, "pos")
        H, W = mask.shape
        for _ in range(per_canvas):
            y = int(rng.integers(0, H - WINDOW))
            x = int(rng.integers(0, W - WINDOW))
            cover = mask[y:y + WINDOW, x:x + WINDOW].mean()
            patch = canvas[:, y:y + WINDOW, x:x + WINDOW]
            if cover > 0.99:                       # wholly on the picture
                on.append(_smoothness(patch))
            elif cover < 0.01:                     # wholly off it
                off.append(_smoothness(patch))
    return _auc(np.array(on), np.array(off))


@pytest.fixture(scope="module")
def truth_array():
    cfg = SpotConfig()
    p = sorted((ROOT / "truth").glob("t*.png"))[0]
    return load_truth(p, cfg.image_size, cfg.channels)["array"]


def test_smoothness_cannot_find_the_picture(truth_array):
    """THE headline guard. Measured over several seeds, because one seed swung
    0.28-0.63 on this statistic and produced a confidently wrong answer."""
    cfg = SpotConfig()
    vals = [_separability(cfg, truth_array, s) for s in (1, 2, 3)]
    mean = float(np.mean(vals))
    assert 0.30 < mean < 0.62, (
        f"local smoothness separates picture from background at AUC {mean:.3f} "
        f"(seeds {['%.3f' % v for v in vals]}). The model can solve the per-pixel "
        "objective without looking at the picture — check cfg.void_rough_weight "
        "and spot/noise.py.")


def test_equal_family_odds_would_fail_this_test(truth_array):
    """Proof the guard has teeth. The setting that produced the shortcut must
    be detected by it — otherwise the bound above is just decoration."""
    cfg = replace(SpotConfig(), void_rough_weight=1.0)
    vals = [_separability(cfg, truth_array, s) for s in (1, 2)]
    assert float(np.mean(vals)) > 0.62, (
        "equal family odds no longer trips the shortcut detector — either the "
        "void changed or the detector stopped working")


def test_every_family_stays_reachable():
    """Down-weighted, never removed. If a family fell out of the pool entirely,
    'outside the void's range' would become a shortcut of its own."""
    cfg = SpotConfig()
    seen = set()
    for i in range(800):
        seen.update(void(cfg, i, "neg", (3, 32, 32))[1])
    missing = set(FAMILIES) - seen
    assert not missing, f"families unreachable in 800 draws: {sorted(missing)}"


def test_rough_families_are_rarer_but_present():
    """The weighting must actually bite, and must not become a ban."""
    cfg = SpotConfig()
    counts = {f: 0 for f in FAMILIES}
    n = 800
    plain = 0
    for i in range(n):
        fams = void(cfg, i, "neg", (3, 32, 32))[1]
        if fams == ["white_plain"]:
            # a plain-white canvas is not a MIXTURE, so it contributes no
            # ingredient counts — it is its own kind and is counted separately
            plain += 1
            continue
        for f in fams:
            counts[f] += 1
    assert plain > 0, "plain white noise never drawn"
    rough = [counts[f] / n for f in ROUGH_FAMILIES]
    smooth = [counts[f] / n for f in FAMILIES if f not in ROUGH_FAMILIES]
    assert max(rough) < min(smooth), (
        f"flat-spectrum families are not rarer: rough {rough}, smooth {smooth}")
    assert min(rough) > 0.0, "a flat-spectrum family became unreachable"


# ---------------------------------------------------------------------------
# NEGATIVE COMPOSITION (Andrew 2026-07-25): every batch item gets its own
# background; negatives are sometimes plain white noise and sometimes a real
# photograph that is not the truth.
# ---------------------------------------------------------------------------

def test_every_batch_item_gets_its_own_background(truth_array):
    """Nothing may be shared across a batch. Correlation is measured with the
    per-canvas colour cast REMOVED — with it left in, two canvases that happen
    to draw a similar tint correlate at +0.80 through their channel means alone
    and the check reads as a failure when nothing is wrong."""
    from spot.prefetch import BatchFeeder
    cfg = SpotConfig()
    B = 4
    feeder = BatchFeeder(truth_array, cfg, B, 0, workers=0)
    try:
        for _ in range(3):
            canvases, _t = feeder.next_batch()
            assert len({c.tobytes() for c in canvases}) == 2 * B, "a canvas repeated"
            flat = []
            for c in canvases:
                a = c.reshape(c.shape[0], -1).astype(np.float64)
                flat.append((a - a.mean(axis=1, keepdims=True)).ravel())
            worst = max(abs(float(np.corrcoef(flat[i], flat[j])[0, 1]))
                        for i in range(len(flat)) for j in range(i + 1, len(flat)))
            assert worst < 0.45, f"batch members share structure (corr {worst:.3f})"
    finally:
        feeder.close()


def test_negatives_are_sometimes_real_images(truth_array):
    """The important one. If every negative is noise, 'does this contain
    natural image content' answers the objective — an easier question than
    'is this MY picture', which the model can ace while learning nothing."""
    cfg = SpotConfig()
    kinds = [compose.negative_kind(cfg, i) for i in range(2000)]
    share = kinds.count("image") / len(kinds)
    assert share > 0.05, f"image negatives are not appearing ({share:.1%})"
    assert share < 0.95, f"image negatives crowded out everything else ({share:.1%})"


def test_negatives_are_sometimes_plain_white_noise():
    """Andrew asked for the original flat void to stay in the distribution."""
    cfg = SpotConfig()
    kinds = [compose.negative_kind(cfg, i) for i in range(2000)]
    assert kinds.count("white_plain") / len(kinds) > 0.02
    assert kinds.count("mixed_void") / len(kinds) > 0.20


def test_white_backgrounds_appear_on_POSITIVES_at_the_same_rate():
    """The trap this guards: if plain white noise showed up only under
    negatives, 'the background is white noise' would be a perfect label — a new
    shortcut of exactly the kind that has already cost two runs. Both sides
    draw their background from one call, so the rates must match."""
    cfg = SpotConfig()
    pos = sum(1 for i in range(1500)
              if void(cfg, i, "pos-bg", (3, 32, 32))[1] == ["white_plain"])
    neg = sum(1 for i in range(1500)
              if void(cfg, i, "neg", (3, 32, 32))[1] == ["white_plain"])
    assert abs(pos - neg) / 1500 < 0.04, f"white rate differs: pos {pos} neg {neg}"


def test_image_negatives_carry_a_negative_target_everywhere(truth_array):
    """Another photograph is not the truth, so no pixel of it is a positive."""
    cfg = SpotConfig()
    seen_image = False
    for i in range(400):
        if compose.negative_kind(cfg, i) != "image":
            continue
        seen_image = True
        _canvas, mask = compose.negative(cfg, i, "neg")
        assert not mask.any(), f"an image negative marked positive pixels at {i}"
    assert seen_image, "no image negative drawn in 400 counters"


def test_image_negatives_are_the_same_shape_as_positives(truth_array):
    """They stack into one batch tensor; a shape mismatch is a hard crash."""
    cfg = SpotConfig()
    shapes = {compose.positive(truth_array, cfg, i, "pos")[0].shape for i in range(20)}
    shapes |= {compose.negative(cfg, i, "neg")[0].shape for i in range(60)}
    assert len(shapes) == 1, shapes


def test_pool_contains_no_copy_of_the_truth():
    """A pool image identical to the truth would be trained as -1 on the very
    thing the model is supposed to score +1. Checked on PIXELS, not on the
    manifest — the manifest stores row_idx as None for every entry, so an
    identity check against it silently 'matches' everything."""
    import hashlib
    from spot import pool as _pool
    cfg = SpotConfig()
    def h(a):
        return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
    truths = {h(load_truth(p, cfg.image_size, cfg.channels)["array"])
              for p in sorted((ROOT / "truth").glob("t*.png"))}
    for img in _pool.load_pool(cfg):
        assert h(img) not in truths, "the negative pool contains a truth image"


def _on_image_stats(cfg, truth_array, n=250):
    """Window statistics measured ON the picture, for the truth and for pool
    negatives — the comparison that says whether anything but IDENTITY
    separates this image from another photograph."""
    from spot import pool as _pool
    from spot.augment import apply_expand, pick_params, embed_in_void
    from spot.determinism import counter_rng
    imgs = _pool.load_pool(cfg)
    rng = np.random.default_rng(5)

    def stats(patch):
        h = _smoothness(patch)
        return [h, float(patch.std()),
                float(np.ptp(patch.mean(axis=(1, 2)))),
                float(np.abs(np.diff(patch, axis=2)).mean()),
                float(np.mean(patch.max(axis=0) - patch.min(axis=0)))]

    def sample(canvas, mask, want=18):
        H, W = mask.shape
        out = []
        for _ in range(want * 8):
            if len(out) >= want:
                break
            y = int(rng.integers(0, H - WINDOW)); x = int(rng.integers(0, W - WINDOW))
            if mask[y:y + WINDOW, x:x + WINDOW].mean() > 0.99:
                out.append(stats(canvas[:, y:y + WINDOW, x:x + WINDOW]))
        return out

    truth, other = [], []
    for i in range(n):
        pc, pm = compose.positive(truth_array, cfg, i, "pos")
        truth += sample(pc, pm)
        if compose.negative_kind(cfg, i) != "image":
            continue
        pick = counter_rng(cfg.seed, i, "neg-which")
        base = imgs[int(pick.integers(0, len(imgs)))]
        tr, al = apply_expand(base, pick_params(cfg, i, "neg-img-pick"))
        nc, meta = embed_in_void(tr, cfg, i, "neg-img", alpha=al, return_metadata=True)
        other += sample(nc, (meta["footprint"] > 0.5).astype(np.float32))
    return np.array(truth), np.array(other)


def test_no_photometric_statistic_identifies_the_truth(truth_array):
    """The truth must be findable only by WHAT IT IS, not by how bright,
    colourful or contrasty it happens to be.

    This started at hue-spread AUC 0.768: t000 is simply more colourful than
    the pool, so 'is this region colourful' found it, and a colour detector
    would have carried the whole result. Two failed attempts are worth
    remembering — multiplicative jitter (adds variance, leaves the mean, 0.768
    -> 0.705) and normalising against the SOURCE level after another step had
    already rescaled the array (made colour worse, 0.599 -> 0.721). Normalising
    each statistic to a shared target, measured on the array in front of it and
    only over the picture's own pixels, gets all five inside 0.41..0.60.
    """
    cfg = SpotConfig()
    truth, other = _on_image_stats(cfg, truth_array)
    assert len(truth) > 200 and len(other) > 200, (len(truth), len(other))
    names = ("neighbour correlation", "local contrast", "hue spread",
             "edge energy", "chroma")
    bad = []
    for j, nm in enumerate(names):
        a = _auc(truth[:, j], other[:, j])
        if not 0.35 < a < 0.65:
            bad.append(f"{nm} AUC {a:.3f}")
    assert not bad, ("a photometric statistic identifies the truth: "
                     + "; ".join(bad) + " — see augment._saturate_to / _contrast_to")
