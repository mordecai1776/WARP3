# WARP3/projects/behemoth_eye/eye/errors/tests/test_the_positive_alone_runs_one_side.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_the_positive_alone_runs_one_side.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/error_concept.py; numpy, torch.
#  Description:
#    Asking an error concept for its positive (the corrected picture, what
#    `correct` gives the true-image turn) runs the positive side only: the
#    negative's network is not run, and the picture is exactly the one the
#    whole answer gave. Before, the negative ran over every pixel and its
#    answer was thrown away — half the time of a full-size turn (BUILD_LOG 1173).
#  User intention (Andrew, 2026-10-26): "the positive should be the correct
#    image, perfect, and the other one, negative, should be a point of
#    origin". BUILD_LOG 708, 1173.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.error_concept import ErrorConcept  # noqa: E402


def _picture(high, wide):
    """Intention: a smooth picture with rings, so every pixel reads something different."""
    yy, xx = np.mgrid[0:high, 0:wide] / np.array([high, wide])[:, None, None]
    rings = 0.5 + 0.5 * np.sin(14.0 * np.hypot(yy - 0.5, xx - 0.5))
    return np.stack([rings, yy, xx])


def _awake(concept):
    """Intention: a concept whose colour pair answers something (a newborn answers nought, which would prove nothing)."""
    torch.manual_seed(0)
    for net in (concept.pair.normal, concept.pair.inverse):
        with torch.no_grad():
            net.model.classifier.weight.normal_(0.0, 0.3)
            net.model.classifier.bias.normal_(0.0, 0.3)
    return concept


class _Counted:
    """Intention: counts how many times a network's logits are asked for, and answers as it would."""

    def __init__(self, net):
        """Intention: wrap the network's own logits."""
        self.calls = 0
        self.own = net.logits

    def __call__(self, rows):
        """Intention: count, then answer."""
        self.calls += 1
        return self.own(rows)


def test_the_positive_does_not_run_the_negative():
    """Intention: asking for the corrected picture never runs the negative's network."""
    concept = _awake(ErrorConcept("lens bending"))
    counted = _Counted(concept.pair.inverse)
    concept.pair.inverse.logits = counted
    concept.positive(_picture(24, 32))
    assert counted.calls == 0


def test_the_positive_is_the_picture_the_whole_answer_gave():
    """Intention: the corrected picture is exactly what the whole answer's first picture was, and not just what was shown."""
    concept = _awake(ErrorConcept("lens bending"))
    big = _picture(24, 32)
    alone = concept.positive(big)
    whole = concept._pictures(big)[0]
    assert alone.shape == (3, 24, 32)
    assert np.array_equal(alone, whole)
    assert np.abs(alone - big).max() > 1e-3
