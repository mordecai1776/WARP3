# WARP3/warp2/research/tests/test_a_settled_question_is_not_asked_again.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_a_settled_question_is_not_asked_again.py
#  Used by   : pytest.
#  Uses      : warp2/research/need.py (Needs.raise_need, attempted),
#              warp2/store/store.py.
#  Description:
#    Raising a question that was already answered or set down does not open
#    it again — it keeps its state, so it is not looked up again. A new
#    question opens as always.
#  User intention (Andrew): research that keeps learning, not repeating.
#    2026-10-09, "ok lets get it done" — fix 5.6 of
#    claude/warp2_fix_plan_2026_10_09.md (R4: the web lane looked up the same
#    question 19 times, answered each time; the frontier raised it again on
#    every pass and raising set it open).
# ============================================================================
from __future__ import annotations

from warp2.research.need import ANSWERED, OPEN, SET_DOWN
from warp2.research.tests.test_looking_things_up import _world


def _state(store, need):
    """Intention: the need's state now."""
    return store.current(subject=need, attr="state")[0]["value"]


def test_an_answered_question_raised_again_stays_answered(tmp_path):
    """Intention: R4 — it was opened again on every pass and looked up again."""
    store, needs, _ = _world(tmp_path)
    need = needs.raise_need("pkg/thing.py", "how should the shrink guard behave")["need"]
    needs.attempted(need, found=True)
    needs.raise_need("pkg/thing.py", "how should the shrink guard behave")
    assert _state(store, need) == ANSWERED


def test_a_set_down_question_raised_again_stays_set_down(tmp_path):
    """Intention: the same for a question set down after its tries."""
    store, needs, _ = _world(tmp_path)
    need = needs.raise_need("pkg/thing.py", "which lock does the writer take first")["need"]
    store.assert_fact(need, "has", attr="state", value=SET_DOWN)
    needs.raise_need("pkg/thing.py", "which lock does the writer take first")
    assert _state(store, need) == SET_DOWN


def test_a_new_question_opens(tmp_path):
    """Intention: nothing changed for a question never asked."""
    store, needs, _ = _world(tmp_path)
    need = needs.raise_need("pkg/thing.py", "what does the gate refuse most")["need"]
    assert _state(store, need) == OPEN
