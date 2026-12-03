# WARP3/warp2/webs/tests/test_a_grade_off_the_ladder_is_not_a_grade.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_grade_off_the_ladder_is_not_a_grade.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/tags/grounding.py, warp2/webs/proof.py.
#  Description:
#    A fact kept at a grade the ladder does not have (40, written before
#    BUILD_LOG 2527) is graded by its own shape, never above Andrew's word,
#    and labelling its thing does not stop assemble_webs with KeyError 40
#    (live, 2026-12-03 08:23 UTC). BUILD_LOG 2556.
#  User intention (Andrew, 2026-09-25): "ground things in logic and previous
#    known results to where the kg has a ground truth. It weights everything
#    else off of levels of confidence of the source."
# ============================================================================
from __future__ import annotations


class _Store:
    """Intention: a stand-in store holding the facts true of one thing now, as store.current gives them."""

    def __init__(self, rows: list) -> None:
        """Intention: the rows to give back."""
        self.rows = rows

    def current(self, subject: str = "") -> list:
        """Intention: every row about the subject asked for."""
        return [row for row in self.rows if row["subject"] == subject]


def test_a_kept_forty_is_graded_by_its_shape():
    """Intention: 40 is not a grade; the fact falls back to its shape, the same as an ungraded fact."""
    from warp2.tags import grounding as g
    note = {"subject": "note:ab", "relation": "has", "attr": "says", "value": "x", "proof": 40}
    assert g.of(note) == g.rule(note) == g.NOT_KNOWN
    stated = {"subject": "need:a", "relation": "has", "attr": "user_intention", "value": "y", "proof": 40}
    assert g.of(stated) == g.STATED
    assert g.of({"subject": "a", "relation": "has", "attr": "z", "proof": -3}) == g.NOT_KNOWN
    for level in range(g.NOT_KNOWN, g.STATED + 1):
        assert g.of({"subject": "a", "relation": "has", "attr": "z", "proof": level}) == level


def test_labelling_a_thing_kept_at_forty_does_not_stop_the_webs():
    """Intention: proof.of answers for a thing whose only facts were kept at 40 - the live KeyError 40."""
    from warp2.webs import proof
    store = _Store([{"subject": "note:ab", "relation": "has", "attr": "says", "value": "x", "proof": 40},
                    {"subject": "note:ab", "relation": "has", "attr": "kind", "value": "note", "proof": 40}])
    level, origin, how = proof.of(store, "note:ab")
    assert level == proof.OBSERVED and origin == proof.DONE and how == proof.HOW[proof.OBSERVED]
