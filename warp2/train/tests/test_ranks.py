# WARP2/warp2/train/tests/test_ranks.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_ranks.py
#  Used by   : pytest.
#  Uses      : warp2/train/ranks.py.
#  Description:
#    The rank score is 1 for a perfect ranking, 0.5 for none, counts ties a
#    half, and "beats chance" needs more than two standard errors.
#  User intention (Andrew, 2026-10-03): the code weigher is used only once it
#    can do the job.
# ============================================================================
from __future__ import annotations

import random

from warp2.train.ranks import beats_chance, rank_score


def test_a_perfect_ranking_scores_one_and_beats_chance():
    scored = [[0.9, 1.0]] * 20 + [[0.1, 0.0]] * 20
    assert rank_score(scored)["auc"] == 1.0 and beats_chance(scored)


def test_all_the_same_reading_is_chance():
    scored = [[0.5, 1.0]] * 10 + [[0.5, 0.0]] * 50
    assert rank_score(scored)["auc"] == 0.5 and not beats_chance(scored)


def test_noise_does_not_beat_chance_and_one_side_alone_says_nothing():
    rng = random.Random(1)
    scored = [[rng.random(), 1.0 if rng.random() < 0.1 else 0.0] for _ in range(400)]
    assert not beats_chance(scored)
    assert not beats_chance([[0.9, 0.0]] * 30)
