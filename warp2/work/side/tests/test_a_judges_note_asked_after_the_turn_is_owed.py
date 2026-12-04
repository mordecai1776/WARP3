# WARP3/warp2/work/side/tests/test_a_judges_note_asked_after_the_turn_is_owed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_judges_note_asked_after_the_turn_is_owed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/{store,notes,note_contest}.py; warp2/work/side/kg_note_contest.py;
#              warp2/work/side/kg_notes.py (out_of_turn); warp2/room/store_step_jobs.py (SharedStandIn).
#  Description:
#    BUILD_LOG 2618. When the turn's clock has run out by the time a piece's panel has spoken, the judges that
#    think they can do better are not asked then: their notes are OWED, kept with the round, and asked first
#    in the next turn. Nothing is dropped - the owed note is written next turn.
#  User intention (Andrew, 2026-12-03 23:49): the notes "compete to stay" and an unhappy judge makes "another
#    submission of the note"; the runner is not held past its turn for it (2026-12-04: one panel took 40 min).
# ============================================================================
from __future__ import annotations

from warp2.room.store_step_jobs import SharedStandIn
from warp2.store import note_contest, notes
from warp2.store.store import Store
from warp2.work.side import kg_notes
from warp2.work.side.kg_note_contest import KgNoteContestStep


class _Contest(KgNoteContestStep):
    """Intention: the step with stand-in judges; it counts every ask a judge is given."""

    def __init__(self, shared, verdicts: list, writes: dict) -> None:
        super().__init__(shared)
        self.verdicts, self.writes, self.asks = list(verdicts), dict(writes), []

    def judges(self) -> list:
        return ["small", "large"]

    def pass_mark(self) -> float:
        return 0.5   # fault: ok the stand-in panel's pass mark - half of its scale

    def panel(self, piece: str, answer: str, only: str = "") -> dict:
        # Intention (BUILD_LOG 2619): heard one judge at a time - the piece's whole verdict is taken at its first judge.
        if only in ("", self.judges()[0]):
            self.now = self.verdicts.pop(0)
        # Intention: the turn's clock runs out as the last judge speaks - "out of turn after the panel".
        self.turn_out = only == self.judges()[-1]
        return self.now

    def ask(self, judge: str, prompt: str) -> str:
        self.asks.append(judge)
        return self.writes.get(judge, "")


def _store(tmp_path):
    """Intention: one piece of data with the warp's own note and one model's."""
    store = Store(tmp_path / "store", run="owed", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("finding:one", "has", attr="summary", value="the reader drops the last byte")
    notes.write(store, "finding:one", "the warp's own reading", says="a finding with a summary")
    notes.write(store, "finding:one", "small", says="the reader loses its last byte")
    return store


def test_a_note_asked_for_after_the_turn_ran_out_is_owed_then_written_next_turn(tmp_path, monkeypatch):
    """Intention: out of turn after the panel - no ask, the note owed and kept; next turn it is asked first."""
    store = _store(tmp_path)
    try:
        verdict = {"by": {"small": 0.6, "large": 0.4}, "wrong_by": {}, "tags": {}, "why": {}}
        step = _Contest(SharedStandIn(tmp_path, store, lambda said: None), [verdict],
                        {"large": "SAYS: the reader stops one byte early\nPROVES: the length is read short"})
        step.turn_out = False
        monkeypatch.setattr(kg_notes, "out_of_turn", lambda: step.turn_out)
        said = step.body()
        assert step.asks == [], "a judge was asked for its note after the turn ran out"
        assert said["new_notes"] == 0 and said["owed_left"] == 1 and said["judged"] == 1
        assert len(note_contest.contenders(store, "finding:one")) == 2
        monkeypatch.setattr(kg_notes, "out_of_turn", lambda: False)
        step.verdicts.append(verdict)
        again = step.body()
        assert step.asks[0] == "large" and again["owed_paid"] == 1 and again["owed_left"] == 0
        mine = notes.name_for("finding:one", "large")
        assert notes.read(store, mine)[notes.SAYS] == "the reader stops one byte early"
    finally:
        store.close()


def test_owed_notes_past_the_first_wait_when_the_turn_is_out_and_none_is_lost(tmp_path, monkeypatch):
    """Intention: a turn that starts out of time asks one owed note (never stuck) and keeps the rest owed."""
    store = _store(tmp_path)
    try:
        step = _Contest(SharedStandIn(tmp_path, store, lambda said: None), [], {"large": "SAYS: one", "small": "SAYS: two"})
        monkeypatch.setattr(kg_notes, "out_of_turn", lambda: True)
        paid, left = step.pay_owed(store, ["small", "large"], [["finding:one", "large"], ["finding:one", "small"]])
        assert paid == 1 and left == [["finding:one", "small"]] and step.asks == ["large"]
    finally:
        store.close()
