# WARP3/projects/behemoth_eye/eye/tests/test_nothing_measured_is_never_a_number.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_nothing_measured_is_never_a_number.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/task_guard.py (harm, TaskEffectGuard._judged), eye/taxonomy.py (AbilityBalancer.record_visual_operations),
#              eye/errors/error_activation.py, eye/errors/error_concept.py, eye/painter.py, eye/warp_pictures.py,
#              pairs/useful_growth.py.
#  Description:
#    What was not measured is never written down as a number: a probe that could not be read refuses the edit
#    (it does not pass as harm 0.0); a visual reading with no score records no ability (not 0.5); a learn result
#    without a loss is a wrong shape and says so (not loss 0.0 or 1.0); a score above 1 is refused, not guessed
#    to be a percent; a probe batch of another shape is left out and counted, never put in place of the sum.
#  User intention (Andrew, 2026-11-06 15:34): a made-up number "would directly fly in the face of the adaptive
#    concept"; design/plans/AUDIT_2026-11-07.md group B.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def test_a_probe_that_could_not_be_read_refuses_the_edit():
    """Intention: harm of nothing is None; the guard then refuses with its reason instead of passing."""
    from projects.behemoth_eye.pairs.task_guard import TaskEffectGuard, harm
    assert harm([None, None], [None, None]) is None
    assert harm([1.0, None], [1.1, None]) == pytest.approx(0.1)
    guard = TaskEffectGuard.__new__(TaskEffectGuard)
    guard.refused = guard.passed = guard.untried = 0
    guard.held_back = {}
    guard.tested = SimpleNamespace(validate=lambda p, c: SimpleNamespace(accepted=True, validation_score=0.9))
    guard._net = lambda: SimpleNamespace(probe=[1, 2, 3], batches=10)
    guard._tried = lambda proposal: ([None, None], [None, None])
    decision = guard._judged(SimpleNamespace(action="add_node", group_id=0, payload={}), {})
    assert decision.reason == "task_effect_guard_could_not_measure" and decision.validation_score < 0
    assert guard.passed == 0


def test_a_reading_with_no_score_records_no_ability(tmp_path):
    """Intention: centering has a score, contours has none: one ability recorded, not two at 0.5."""
    from projects.behemoth_eye.eye.taxonomy import AbilityBalancer
    bal = AbilityBalancer(state_dir=tmp_path)
    bal.record_visual_operations("cat", {"centering": {"score": 0.8}, "contours": {}, "pose": {"pose_type": "sitting"}})
    assert "cat centering" in bal.abilities
    assert not any(k in bal.abilities for k in ("cat contours", "cat segmentation", "cat fine details", "cat sitting", "cat pose matching"))


def test_a_learn_result_without_a_loss_says_so():
    """Intention: the error pairs read `taught["loss"]`; a result without it is a KeyError, not loss 0.0."""
    import inspect
    from projects.behemoth_eye.eye.errors import error_activation, error_concept
    from projects.behemoth_eye.eye import painter
    assert 'get("loss", 0.0)' not in inspect.getsource(error_concept)
    assert 'get("loss", 0.0)' not in inspect.getsource(error_activation)
    layer = error_activation.ErrorActivation()
    layer.layer = SimpleNamespace(learn=lambda states, wanted: {}, pair=SimpleNamespace(classes=["k", error_activation.REST]))  # every row held back
    layer._rightness = lambda states, wanted: 1.0
    layer._is_right = lambda states, wanted: True
    layer.activates = lambda picture, fired=(): []
    layer.state = SimpleNamespace(of=lambda picture: __import__("torch").zeros(3))
    said = layer.teach(np.zeros((3, 4, 4)), np.zeros((3, 4, 4)), "k", helps=False)
    assert said["loss"] is None and said["learned"] is False and said["held"] is True
    assert 'get("loss", 1.0)' not in inspect.getsource(painter)


def test_a_score_above_one_is_refused_not_guessed():
    """Intention: a last_score of 85 is not taken to mean 0.85."""
    import inspect
    from projects.behemoth_eye.eye import warp_pictures
    assert "sc /= 100.0" not in inspect.getsource(warp_pictures)
    assert "is not a share" in inspect.getsource(warp_pictures)


def test_a_probe_batch_of_another_shape_is_counted_not_put_in_place():
    """Intention: two batches of one shape and one of another: the sum is of the two, the other is counted."""
    import torch
    from projects.behemoth_eye.pairs import useful_growth
    pieces = [torch.ones(2, 3), torch.ones(2, 3), torch.ones(4, 3)]
    total, left_out = useful_growth.summed(pieces)
    assert torch.equal(total, torch.full((2, 3), 2.0)) and left_out == 1
