# WARP2/warp2/train/tests/test_average_linkage.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_average_linkage.py
#  Used by   : pytest.
#  Uses      : warp2/train/average_linkage.py; (stdlib) math, random.
#  Description:
#    The fast average-linkage grouping makes exactly the groups the old
#    pure-Python loop made (kept here as the reference), in the same order,
#    including when pairs are equally close and when vectors differ in length.
#  User intention (Andrew, 2026-10-02): "we need to make sure that everything
#    does steady improvements" — a training phase was held for hours by the
#    old loop.
# ============================================================================
from __future__ import annotations

import math
import random

from warp2.train.average_linkage import average_linkage


def _old(vectors, keep):
    """Intention: the old loop exactly as it was (centroid_cluster_training.py before 2026-10-02), on positions."""
    clusters = [[i] for i in range(len(vectors))]
    if len(clusters) <= 1:
        return clusters

    def distance(c1, c2):
        dists = [math.sqrt(sum((a - b) ** 2 for a, b in zip(vectors[p], vectors[q]))) for p in c1 for q in c2]
        return sum(dists) / len(dists)

    while len(clusters) > keep:
        best, pair = float("inf"), (0, 1)
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                d = distance(clusters[i], clusters[j])
                if d < best:
                    best, pair = d, (i, j)
        i, j = pair
        clusters[i].extend(clusters[j])
        clusters.pop(j)
    return clusters


def test_same_groups_as_the_old_loop_on_random_points():
    rng = random.Random(7)
    for n in (2, 3, 5, 17, 40):
        vectors = [[rng.gauss(0, 1) for _ in range(6)] for _ in range(n)]
        for keep in (1, 3):
            assert average_linkage(vectors, keep) == _old(vectors, keep)


def test_same_groups_when_pairs_are_equally_close():
    vectors = [[0.0], [1.0], [2.0], [3.0], [10.0], [11.0], [12.0]]
    assert average_linkage(vectors, 3) == _old(vectors, 3)
    grid = [[float(x), float(y)] for x in range(4) for y in range(4)]
    assert average_linkage(grid, 3) == _old(grid, 3)


def test_vectors_of_different_lengths_are_measured_as_before():
    vectors = [[0.0, 5.0], [0.1], [3.0, 0.0, 9.0], [3.2], [7.0, 7.0]]
    assert average_linkage(vectors, 2) == _old(vectors, 2)


def test_a_thousand_points_take_seconds_not_hours():
    import time
    rng = random.Random(3)
    vectors = [[rng.gauss(0, 1) for _ in range(32)] for _ in range(1000)]
    began = time.monotonic()
    groups = average_linkage(vectors, 3)
    assert len(groups) == 3 and sorted(i for g in groups for i in g) == list(range(1000))
    assert time.monotonic() - began < 60
