# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_difference_ordering.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_difference_ordering.py
#  Used by   : pytest.
#  Uses      : numpy; spot/{config,truth,phase,train,battery}.
#  Description:
#    THE PREMISE'S OWN MEASURE, guarded.
#
#    Andrew's claim is not "can the model name a label" — it is that the model
#    becomes A MEASURE OF DIFFERENCE from the one image it trained on: its
#    score for an unseen image should track how similar that image actually is
#    to the truth. `phase.difference_ordering` computes exactly that, and for
#    the whole project it sat in the file WRITTEN AND NEVER CALLED. Three runs
#    were read off proxies — per-pixel structure and a label eta2 — while the
#    headline claim went untested.
#
#    The failure mode that would make it worse than useless is a SILENT
#    MISPAIRING: scores keyed one way, similarities keyed another, and the
#    correlation then measures nothing while looking like a number. Both sides
#    are keyed (class, index-within-class) in sorted-filename order, and that
#    agreement is what these tests pin.
#  User intention (Andrew 2026-07-25): "how is the premise looking" — this is
#    the measurement that answers it, rather than a proxy standing in for it.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

from spot.config import SpotConfig
from spot.phase import difference_ordering
from spot.train import _truth_similarity
from spot.truth import load_truth

ROOT = Path(__file__).resolve().parent.parent


def test_perfect_and_inverted_orderings():
    """Sanity on the statistic itself: agreement is +1, reversal is -1."""
    sims = {("a", i): float(i) for i in range(8)}
    assert difference_ordering(dict(sims), sims) > 0.99
    flipped = {k: -v for k, v in sims.items()}
    assert difference_ordering(flipped, sims) < -0.99


def test_too_few_pairs_returns_zero_not_a_fluke():
    """Three points can correlate at 1.0 by accident. It must decline."""
    sims = {("a", i): float(i) for i in range(3)}
    assert difference_ordering(dict(sims), sims) == 0.0


def test_scores_and_similarities_share_their_keys():
    """The mispairing guard. The probe TENSORS and the probe SOURCES are built
    by one loop in _concept_classes_for, so their (class, index) keys must
    agree exactly — if they ever drift, the ordering silently pairs a score
    with a different image and reports a meaningless number."""
    from spot.battery import _concept_classes_for
    cfg = SpotConfig()
    probes = ROOT / "probes"
    if not probes.exists():
        import pytest
        pytest.skip("no probes on disk")
    tensors, _masks, sources = _concept_classes_for(cfg, probes)
    assert set(tensors) == set(sources), "class sets differ"
    for cls in tensors:
        assert len(tensors[cls]) == len(sources[cls]), f"{cls} length mismatch"

    ta = load_truth(sorted((ROOT / "truth").glob("t*.png"))[0],
                    cfg.image_size, cfg.channels)["array"]
    sims = _truth_similarity(sources, ta)
    expected = {(cls, i) for cls in sources for i in range(len(sources[cls]))}
    assert set(sims) == expected


def test_similarity_is_a_real_measure_not_a_constant():
    """A yardstick that gives every image the same number would make the
    ordering pure noise while still returning a plausible value."""
    from spot.battery import _concept_classes_for
    cfg = SpotConfig()
    probes = ROOT / "probes"
    if not probes.exists():
        import pytest
        pytest.skip("no probes on disk")
    _t, _m, sources = _concept_classes_for(cfg, probes)
    ta = load_truth(sorted((ROOT / "truth").glob("t*.png"))[0],
                    cfg.image_size, cfg.channels)["array"]
    vals = np.array(list(_truth_similarity(sources, ta).values()))
    assert vals.size > 8
    assert float(vals.std()) > 0.05, f"similarity is nearly constant: sd {vals.std():.4f}"
    assert -1.0 <= vals.min() and vals.max() <= 1.0


def test_the_truth_is_most_similar_to_itself():
    """End-to-end sense check on the yardstick: scoring the truth against the
    truth must beat every probe. If it does not, the similarity is not
    measuring what its name says."""
    cfg = SpotConfig()
    truths = sorted((ROOT / "truth").glob("t*.png"))
    ta = load_truth(truths[0], cfg.image_size, cfg.channels)["array"]
    from spot.battery import _concept_classes_for
    probes = ROOT / "probes"
    if not probes.exists():
        import pytest
        pytest.skip("no probes on disk")
    _t, _m, sources = _concept_classes_for(cfg, probes)
    sims = _truth_similarity(sources, ta)
    self_sim = _truth_similarity({"self": [ta]}, ta)[("self", 0)]
    assert self_sim > 0.999
    assert self_sim > max(sims.values())
