# WARP3/projects/behemoth_eye/eye/growth/tests/test_score_reads_only_the_held_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/tests/
#              test_score_reads_only_the_held_concept.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/growth/measure.py (score).
#  Description:
#    The held-back score reads only the held concept's own pair on each held
#    piece, and gives the same number it gave when it read every woken pair.
#    On the old code score() read every woken pair (names=None), and a
#    train_eye turn on 2026-11-13 ran 80+ minutes inside token-collision
#    trials doing that (state/diagnostics/late_train_eye_1794536929.txt).
#    BUILD_LOG 2513 also checks that held pieces never enter the aside queue.
#  User intention (the Eye's knowledge): "Every learning change goes through
#    probe -> measure -> commit or roll back." - the measure must stay the
#    same; only its cost changes. BUILD_LOG 1587.
# ============================================================================
"""score() reads one pair per held piece, and its number does not change."""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("measure_under_test", Path(__file__).resolve().parents[1] / "measure.py")
measure = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(measure)


class _Concepts:
    """Intention: the Eye's pairs, by name only."""

    def __init__(self, names):
        """Intention: a pair for every name."""
        self.pairs = {n: object() for n in names}


class _Eye:
    """Intention: a stand-in Eye whose readings say which pairs were read, with fixed strengths and woken set."""

    STRENGTH = {"cat": 0.9, "dog": 0.2, "car": 0.8, "sky": -0.5}
    AWAKE = {"cat", "dog", "car", "sky"}

    def __init__(self):
        """Intention: four concepts, three held pieces, and a log of every pair read."""
        self.concepts = _Concepts(self.STRENGTH)
        self.settings = {"fire_point": 0.5}
        self.read = []
        self.held = {"cat": [("p1", True), ("p2", False)], "dog": [("p3", True)]}

    def held_pieces(self):
        """Intention: every held (concept, piece, is it)."""
        for name, pieces in self.held.items():
            for taken, is_it in pieces:
                yield name, taken, is_it

    def readings(self, taken, names=None, part="", aside=True):
        """Intention: like Eye.readings - names=None reads every woken pair; a list reads only those."""
        wanted = sorted(self.AWAKE) if names is None else [n for n in names if n in self.concepts.pairs]
        self.read.extend(wanted)
        return {n: self.STRENGTH[n] for n in wanted}, set(self.AWAKE)


def test_held_score_does_not_queue_held_pieces_for_training():
    """Intention: measuring the held examples must never offer them to self-training."""
    class MeasuringEye(_Eye):
        """Intention: record the examples that an ordinary read would set aside."""

        def __init__(self):
            """Intention: an empty self-training queue beside the held examples."""
            super().__init__()
            self.set_aside = []

        def readings(self, taken, names=None, part="", aside=True):
            """Intention: model the production aside flag's training queue effect."""
            if aside:
                self.set_aside.append(taken)
            return super().readings(taken, names=names, part=part, aside=aside)

    eye = MeasuringEye()
    assert measure.score(eye) == (1 / 3, 3)
    assert eye.set_aside == []


def test_score_reads_only_the_held_concepts_pair():
    """Intention: three held pieces read three pairs, not every woken pair three times."""
    eye = _Eye()
    measure.score(eye)
    assert eye.read == ["cat", "cat", "dog"]


def test_score_is_the_same_number_as_reading_every_pair():
    """Intention: the measure itself does not change."""
    eye = _Eye()
    right, total = 0, 0
    for name, taken, is_it in eye.held_pieces():
        strengths, active = eye.readings(taken)
        fired = name in active and strengths.get(name, -1.0) > eye.settings["fire_point"]
        right += int(fired == bool(is_it))
        total += 1
    assert measure.score(_Eye()) == (right / total, total)
