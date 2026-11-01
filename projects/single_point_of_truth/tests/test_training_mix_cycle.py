"""Every negative and material scale is guaranteed during training."""
from collections import Counter

from spot.config import SpotConfig
from spot import patterns
from spot import train


def test_the_void_is_the_only_negative():
    """Andrew 2026-08-02: "the only thing that should be a negative during
    training is the fucking void."

    This file used to assert an eleven-five-four mix of figure, surface and
    void negatives, and a second test checked that the surface negatives
    cycled evenly through every material scale. Both were guarding classes
    that should not have existed. The void is inexhaustible, so it is the
    COMPLETE negative — the project's founding claim — and every other
    negative class was something added to make a number behave.

    The surface negative in particular was a FINDING being trained away: a
    test pattern scored +0.927 while the truth figure scored -0.428, and
    instead of reporting that the model had learned "a coherent coloured
    region is interesting", surfaces went into the training set until the
    number stopped saying so.
    """
    cfg = SpotConfig()
    kinds = [train._negative_plan(cfg, i)[0] for i in range(60)]
    assert set(kinds) == {"void"}, Counter(kinds)
    # and no negative carries a material scale, because none is a surface now
    assert all(train._negative_plan(cfg, i)[1] is None for i in range(60))


def test_the_retired_classes_are_still_factors_not_deletions():
    """Setting either fraction restores the old mix exactly, so the comparison
    against every earlier run is auditable rather than a claim about a version
    nobody can rebuild. The surface scales still cycle evenly when it is on."""
    import dataclasses
    old = dataclasses.replace(SpotConfig(), neg_figure_fraction=0.55,
                              neg_pattern_fraction=0.25)
    kinds = [train._negative_plan(old, i)[0] for i in range(20)]
    assert Counter(kinds) == {"figure": 11, "pattern": 5, "void": 4}
    assert set(kinds[:6]) == {"figure", "pattern", "void"}
    scales = [s for i in range(60)
              for k, s in [train._negative_plan(old, i)] if k == "pattern"]
    counts = Counter(scales)
    assert set(counts) == set(patterns.SCALE_NAMES)
    assert max(counts.values()) - min(counts.values()) <= 1
