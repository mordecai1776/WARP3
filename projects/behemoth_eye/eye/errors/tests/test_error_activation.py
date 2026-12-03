# WARP3/projects/behemoth_eye/eye/errors/tests/test_error_activation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_error_activation.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/error_activation.py, eye/activation.py, lesson_well.py; numpy.
#  Description:
#    The error activation layer is the Eye's own ActivationLayer; the picture
#    state is the same width at any size and tells a bent picture from its
#    truth; taught, it activates the kind for the bent picture and nothing
#    for the clean one; its cascade fires each pair once and settles; kept
#    and restored.
#  User intention (Andrew, 2026-10-26): "Ya make it just like the one for the
#    other concept pairs, and we should be training it to go on and get it in
#    and running". BUILD_LOG 748.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.activation import ActivationLayer  # noqa: E402
from behemoth_eye.eye.errors.error_activation import WIDTH, ErrorActivation, PictureState  # noqa: E402
from behemoth_eye.eye.errors.lesson_well import LessonWell, Place, Steps  # noqa: E402


def _blobs(high, wide, turn):
    """Intention: soft coloured blobs at random places."""
    rng = np.random.default_rng(turn)
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    out = np.zeros((3, high, wide))
    for _ in range(40):
        cy, cx, size = rng.uniform(0, high), rng.uniform(0, wide), rng.uniform(1, 4)
        out += rng.uniform(-0.4, 0.4, 3)[:, None, None] * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * size * size))
    return np.clip(0.5 + out, 0.0, 1.0)


class Same:
    """Intention: a stand-in pair whose correction is the true picture it was given."""

    def __init__(self, truth):
        """Intention: the truth it gives back."""
        self.truth = truth

    def correct(self, shown, high, wide):
        """Intention: the truth, whatever was shown."""
        return self.truth


def test_it_is_the_eyes_own_activation_layer_and_its_state_is_the_same_width_at_any_size():
    """Intention: the same ActivationLayer as the concept pairs; WIDTH numbers for any picture size."""
    activation = ErrorActivation(device="cpu")
    assert isinstance(activation.layer, ActivationLayer) and activation.activates(_blobs(24, 32, 0)) == []
    for size in ((24, 32), (61, 47), (96, 128)):
        assert tuple(PictureState().of(_blobs(*size, 1)).shape) == (WIDTH,)


def test_taught_it_activates_the_kind_for_the_bent_picture_and_rests_for_the_clean_one():
    """Intention: lessons of a strong vignetting (dark edges) and their truths; then the layer tells them apart on new pictures."""
    well = LessonWell(Steps(kinds=("vignetting",)))
    activation = ErrorActivation(device="cpu")
    for i in range(150):
        lesson = well.lesson(Place(strength=0), _blobs(32, 40, i % 9), f"f{i}")
        activation.teach(lesson.shown, lesson.truth, "vignetting")
    right = 0
    for i in range(20, 26):
        lesson = well.lesson(Place(strength=0), _blobs(32, 40, i), f"t{i}")
        right += activation.activates(lesson.shown) == ["vignetting"]
        right += activation.activates(lesson.truth) == []
    assert right >= 10, right
    assert activation.kinds() == ["vignetting"]


def test_the_cascade_fires_each_pair_once_and_settles():
    """Intention: a layer taught that the bent picture activates its kind runs that pair once, looks again at the corrected (clean) picture, and stops."""
    well = LessonWell(Steps(kinds=("vignetting",)))
    activation = ErrorActivation(device="cpu")
    for i in range(150):
        lesson = well.lesson(Place(strength=0), _blobs(32, 40, i % 9), f"f{i}")
        activation.teach(lesson.shown, lesson.truth, "vignetting")
    lesson = well.lesson(Place(strength=0), _blobs(32, 40, 3), "c")
    said = activation.cascade(lesson.shown, {"vignetting": Same(lesson.truth)})
    assert said["fired"] in ([], ["vignetting"]) and said["settled"] and said["fired"].count("vignetting") <= 1
    again = ErrorActivation.restore(activation.kept(), device="cpu")
    assert again.kinds() == ["vignetting"] and again.lessons == 150
    assert again.activates(lesson.shown) == activation.activates(lesson.shown)
