# WARP3/warp2/work/side/tests/test_each_judge_heard_leaves_a_receipt.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_judge_heard_leaves_a_receipt.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/{store,notes}.py; warp2/work/side/kg_note_contest.py; warp2/work/side/kg_notes.py
#              (out_of_turn); warp2/room/store_step_jobs.py (SharedStandIn).
#  Description:
#    BUILD_LOG 2629. Each judge heard by judge_the_notes leaves a receipt in the turn's result: its panel's
#    seconds, the model's own asks within them (count, seconds, house request ids) and the seconds keeping its
#    readings - so a long turn is read ask by ask and joined to the house's residency lines by id. Fails on the
#    archived kg_note_contest.py (no "judge_receipts", OneJudge does not count asks).
#  User intention (Andrew, 2026-10-16): get everything in working order - measure first.
# ============================================================================
"""Each judge heard on a piece leaves a receipt: panel seconds, its own asks and their ids, keeping seconds."""
from __future__ import annotations

import pytest

from warp2.room.store_step_jobs import SharedStandIn
from warp2.store import notes
from warp2.store.store import Store
from warp2.work.side import kg_notes
from warp2.work.side.kg_note_contest import KgNoteContestStep, OneJudge


class _Fleet:
    """Intention: a stand-in fleet whose every ask is given the next request id, as a house ask is."""

    def __init__(self) -> None:
        self.sent = 0

    def names(self):
        return ["small", "large"]

    def chance(self, name, prompt):
        self.sent += 1
        return 0.5

    def ask(self, name, prompt):
        self.sent += 1
        return "1. 0.9"

    def request_id_of(self, name):
        return f"id-{self.sent}"


class _Contest(KgNoteContestStep):
    """Intention: the step with two judges whose panel asks the timed fleet twice for each judge."""

    def __init__(self, shared, fleet) -> None:
        super().__init__(shared)
        self.fleet = fleet

    def judges(self) -> list:
        return ["small", "large"]

    def pass_mark(self) -> float:
        return 0.1   # fault: ok the stand-in panel's pass mark - low, so no judge is asked for its own note

    def panel(self, piece: str, answer: str, only: str = "") -> dict:
        one = self._asked_by = OneJudge(self.fleet, only)
        one.chance(only, "is it right?")
        one.ask(only, "score it")
        return {"by": {only: 0.9}, "wrong_by": {}, "tags": {}, "why": {}}

    def ask(self, judge: str, prompt: str) -> str:
        return ""


def test_every_judge_heard_has_its_asks_ids_and_keeping_on_the_receipt(tmp_path, monkeypatch):
    """Intention: two judges heard - two receipts, each with two asks and their own two request ids."""
    store = Store(tmp_path / "store", run="receipt", view_path=tmp_path / "view.sqlite3")
    try:
        store.assert_fact("finding:one", "has", attr="summary", value="the reader drops the last byte")
        notes.write(store, "finding:one", "the warp's own reading", says="a finding with a summary")
        monkeypatch.setattr(kg_notes, "out_of_turn", lambda: False)
        said = _Contest(SharedStandIn(tmp_path, store, lambda said: None), _Fleet()).body()
        got = said["judge_receipts"]
        assert [one["judge"] for one in got] == ["small", "large"]
        assert got[0]["request_ids"] == ["id-1", "id-2"] and got[1]["request_ids"] == ["id-3", "id-4"]
        for one in got:
            assert one["data"] == "finding:one" and one["model_asks"] == 2 and one["readings"] == 1
            assert one["panel_seconds"] >= one["model_seconds"] >= 0.0 and one["keeping_seconds"] >= 0.0
    finally:
        store.close()


def test_a_fleet_without_chances_has_none_through_one_judge():
    """Intention: the timing never gives a fleet a chance reader it does not have - the judges' fallback stays."""
    class _Plain:
        def names(self):
            return ["small"]

        def ask(self, name, prompt):
            return "ok"

    one = OneJudge(_Plain(), "small")
    assert getattr(one, "chance", None) is None
    assert one.ask("small", "hi") == "ok" and one.receipt()["model_asks"] == 1 and one.receipt()["request_ids"] == []


@pytest.mark.parametrize("fails", [False, True])
def test_an_ask_without_a_new_house_id_never_charges_the_previous_request(fails):
    """Intention (BUILD_LOG 2666): unsent or failed chances keep their time/count, never an earlier ask's id."""
    problem = RuntimeError("the chance never reached the house")

    class _NoRequest(_Fleet):
        """Intention: chance leaves the fleet's old id untouched; the following text ask gets a new id."""

        def chance(self, name, prompt):
            """Intention: return locally or raise before a house request exists."""
            if fails:
                raise problem
            return 0.5

    one = OneJudge(_NoRequest(), "small")
    if fails:
        with pytest.raises(RuntimeError) as caught:
            one.chance("small", "local chance")
        assert caught.value is problem
    else:
        assert one.chance("small", "local chance") == 0.5
    assert one.ask("small", "real ask") == "1. 0.9"
    assert one.receipt()["model_asks"] == 2
    assert one.receipt()["model_seconds"] >= 0.0
    assert one.receipt()["request_ids"] == ["id-1"]
