# WARP3/warp2/make/tests/test_a_retry_note_comes_from_the_judge_that_sees.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_retry_note_comes_from_the_judge_that_sees.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/make/stage.py (_failed).
#  Description:
#    A failed stage's retry note takes its reason from the judge with the most
#    sight, not from the first judge in the panel (BUILD_LOG 2259).
#  User intention (Andrew, 2026-09-24): "If that fails it restarts to a limit
#    like before" - the retry carries why it failed; Muse 2429: the why should
#    be the best-seeing judge's.
# ============================================================================
"""The retry note's reason comes from the judge that sees most."""
from types import SimpleNamespace

from warp2.make import stage


class _Ledger:
    """Intention: a ledger with nothing in it (so the try limit is its first value)."""

    def mean(self, *_a):
        """Intention: no measures yet."""
        return 0.0, 0

    def add(self, *_a):
        """Intention: nothing kept."""


def _node(sight):
    """Intention: a node with one maker's verdict: a blind judge first, a seeing judge second."""
    verdict = {"score": 0.2, "why": {"blind": "the blind judge's guess", "seer": "the seeing judge's reason"},
               "sight": sight}
    return {"verdicts": {"maker": verdict}, "answers": {}, "attempt": 0, "step": 3, "level": "goal",
            "tried": [], "rung": 0, "data": {}}


def test_the_note_is_the_seeing_judges(tmp_path):
    node = _node({"blind": 0.0, "seer": 0.6})
    stage._failed(SimpleNamespace(state=tmp_path, ledger=_Ledger()), None, node, {})
    assert node["whys"] == ["maker scored 0.20: the seeing judge's reason"]


def test_with_no_sight_the_panel_order_stands(tmp_path):
    node = _node({})
    stage._failed(SimpleNamespace(state=tmp_path, ledger=_Ledger()), None, node, {})
    assert node["whys"] == ["maker scored 0.20: the blind judge's guess"]
