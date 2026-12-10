# WARP3/warp2/work/side/tests/test_the_ring_is_walked_from_both_sides.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_ring_is_walked_from_both_sides.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/checks.py (logic_faults, the ring); warp2/store/store.py (a real store);
#              warp2/work/side/kg_checks.py (StandsAsAsked, StoodOnByAsAsked).
#  Description:
#    BUILD_LOG 2844. The logic pass's look for a ring walks what a note stands on AND what stands on it, a step
#    each in turn, and the first side to end answers. Seen 2026-12-09: walking only down what a note stands on
#    reached the whole tag web and held the runner in check_the_inference_web over 90 minutes; what stands on a
#    new note is a handful of things. A ring is still found, from either side.
#  User intention (Andrew, 2026-12-01): the logic system that looks for errors in logic passes over the
#    inference web. (2026-12-09 15:01): "Quit leaveing tings not done get it done".
# ============================================================================
"""The ring is looked for from both sides of a note, so a note on top of a deep web is checked at once."""
from __future__ import annotations

from warp2.store import checks
from warp2.store.store import Store
from warp2.work.side.kg_checks import StandsAsAsked, StoodOnByAsAsked


class Counted(dict):
    """Intention: links that count how many things were asked of them."""

    asked = 0

    def get(self, thing, default=()):
        """Intention: the links of a thing, counted."""
        self.asked += 1
        return super().get(thing, default)


def test_a_note_on_a_deep_web_is_checked_from_the_short_side():
    """Intention: a note standing on a chain of 5,000 things with nothing standing on it is answered in a step,
    not by walking the chain (the old walk asked all 5,000)."""
    down = Counted({"note:new": {"tag:0"}})
    for at in range(5000):
        down[f"tag:{at}"] = {f"tag:{at + 1}"}
    assert checks.logic_faults({}, down, "note:new", stood_on={}) == []
    assert down.asked <= 2


def test_a_ring_is_still_found_from_both_sides():
    """Intention: a real ring is said whichever side is the shorter."""
    down = {"note:a": {"note:b"}, "note:b": {"note:a"}}
    up = {"note:a": {"note:b"}, "note:b": {"note:a"}}
    assert checks.logic_faults({}, down, "note:a", stood_on=up) == ["it stands on something that stands on it"]
    assert checks.logic_faults({}, down, "note:a") == ["it stands on something that stands on it"]


def test_what_stands_on_a_note_is_asked_of_the_store(tmp_path):
    """Intention: the other side is read from the store's own links, and a ring made there is found."""
    store = Store(tmp_path / "store", run="ring", view_path=tmp_path / "view.sqlite3")
    try:
        store.assert_fact("note:a", "derives", "paper:1")
        store.assert_fact("note:b", "derives", "note:a")
        up, down = StoodOnByAsAsked(store, ("derives",)), StandsAsAsked(store, ("derives",))
        assert up.get("note:a") == {"note:b"} and up.get("note:b") == ()
        assert checks.logic_faults({}, down, "note:a", stood_on=up) == []
        store.assert_fact("paper:1", "derives", "note:b")
        up, down = StoodOnByAsAsked(store, ("derives",)), StandsAsAsked(store, ("derives",))
        assert checks.logic_faults({}, down, "note:a", stood_on=up) == ["it stands on something that stands on it"]
    finally:
        store.close()
