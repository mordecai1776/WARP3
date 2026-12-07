# WARP3/projects/behemoth_eye/eye/tests/test_each_label_is_read_from_its_own_concept_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_each_label_is_read_from_its_own_concept_pair.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/lesson_look.py (PairsSay); torch.
#  Description:
#    PairsSay reads each label straight from its own concept pair: the piece is taken through the WARP's door (with
#    the plain-picture flag passed on), read by the Eye's lesson, and each label's pair gives the mean of its
#    strength over the piece's looks, read only (aside=False). A label with no pair yet is left out, not given a
#    made-up share.
#  User intention (Andrew, 2026-12-06 16:24): "a steady line of improvement. That is our goal post."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.lesson_look import PairsSay  # noqa: E402


class _Pair:
    """Intention: a concept pair whose strength is a fixed row of numbers, recording how it was asked."""

    def __init__(self, values):
        """Intention: the strengths it gives, one per look."""
        self.values, self.asked = torch.tensor(values), []

    def strength(self, inputs, aside):
        """Intention: the fixed strengths, with the inputs and aside flag it was given kept."""
        self.asked.append((inputs, aside))
        return self.values


class _Eye:
    """Intention: an Eye with two label pairs, a lesson that hands back its inputs, and names kept as given."""

    def __init__(self):
        """Intention: pairs for "part: cat" and "part: dog" only."""
        self.concepts = type("C", (), {})()
        self.concepts.pairs = {"part: cat": _Pair([0.5, 0.1]), "part: dog": _Pair([-0.2, -0.4])}

    def lesson(self, taken):
        """Intention: the taken piece's looks as the inputs."""
        return {"inputs": taken}

    def named(self, label):
        """Intention: the label as its concept's name."""
        return label


class _Warp:
    """Intention: a WARP whose door records what it was given and returns two looks."""

    def __init__(self):
        """Intention: the Eye and the record of door calls."""
        self.eye, self.doors = _Eye(), []

    def piece(self, array, modality, not_dehydrated=False):
        """Intention: two looks of four numbers, the call kept."""
        self.doors.append((modality, not_dehydrated))
        return torch.zeros(2, 4)


def test_each_label_is_its_own_pairs_mean_strength():
    """Intention: cat's pair says 0.3 on average, dog's -0.3; nothing is taught (aside is False)."""
    warp = _Warp()
    said = PairsSay(warp).answer("array", "picture changes", ["part: cat", "part: dog"])
    assert abs(said["part: cat"] - 0.3) < 1e-6 and abs(said["part: dog"] + 0.3) < 1e-6
    assert all(aside is False for _i, aside in warp.eye.concepts.pairs["part: cat"].asked)


def test_a_label_with_no_pair_is_left_out():
    """Intention: no share is made up for a label whose concept does not exist yet."""
    said = PairsSay(_Warp()).answer("array", "picture changes", ["part: cat", "part: bird"])
    assert set(said) == {"part: cat"}


def test_the_plain_picture_flag_reaches_the_door():
    """Intention: a comparison arm's not_dehydrated=True is passed to the WARP's door, never dropped."""
    warp = _Warp()
    PairsSay(warp).answer("array", "picture", ["part: cat"], not_dehydrated=True)
    assert warp.doors == [("picture", True)]
