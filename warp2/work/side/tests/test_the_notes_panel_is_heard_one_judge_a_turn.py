# WARP3/warp2/work/side/tests/test_the_notes_panel_is_heard_one_judge_a_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_notes_panel_is_heard_one_judge_a_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/{store,notes,note_contest}.py; warp2/work/side/kg_note_contest.py;
#              warp2/work/side/kg_notes.py (out_of_turn); warp2/room/store_step_jobs.py (SharedStandIn).
#  Description:
#    BUILD_LOG 2619. A piece's panel is heard one judge at a time. A turn that is out of time asks one judge and
#    stops; who was heard is kept; the next turn asks only the judges not yet heard; the piece is settled (the
#    best set to stand) only when every judge has been heard, and no judge is asked twice.
#  User intention (Andrew, 2026-12-03 23:49): the notes "compete to stay where the all judged the notes";
#    2026-11-09 22:53: "All work on the warp should use a set amount of compute and be built to do so."
# ============================================================================
"""The notes' panel is heard one judge a turn when a turn holds no more, and every judge is still heard."""
from __future__ import annotations

from warp2.room.store_step_jobs import SharedStandIn
from warp2.store import note_contest, notes
from warp2.store.store import Store
from warp2.work.side import kg_notes
from warp2.work.side.kg_note_contest import KgNoteContestStep, OneJudge


class _Contest(KgNoteContestStep):
    """Intention: the step with three stand-in judges; every panel ask is written down with who was asked."""

    def __init__(self, shared) -> None:
        super().__init__(shared)
        self.heard = []

    def judges(self) -> list:
        return ["small", "middle", "large"]

    def pass_mark(self) -> float:
        return 0.1   # fault: ok the stand-in panel's pass mark - low, so no judge is asked for its own note

    def panel(self, piece: str, answer: str, only: str = "") -> dict:
        self.heard.append(only)
        return {"by": {"small": 0.9, "middle": 0.8, "large": 0.7}, "wrong_by": {}, "tags": {}, "why": {}}

    def ask(self, judge: str, prompt: str) -> str:
        return ""


def _store(tmp_path):
    """Intention: one piece of data with the warp's own note on it."""
    store = Store(tmp_path / "store", run="panel", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("finding:one", "has", attr="summary", value="the reader drops the last byte")
    notes.write(store, "finding:one", "the warp's own reading", says="a finding with a summary")
    return store


def test_a_turn_out_of_time_hears_one_judge_and_the_next_turns_hear_the_rest(tmp_path, monkeypatch):
    """Intention: three turns out of time - one judge each, none twice; the note stands only after the third."""
    store = _store(tmp_path)
    try:
        step = _Contest(SharedStandIn(tmp_path, store, lambda said: None))
        monkeypatch.setattr(kg_notes, "out_of_turn", lambda: True)
        first = step.body()
        assert step.heard == ["small"]
        assert first["judged"] == 0 and first["judges_heard"] == 1 and first["judges_waiting_on_the_piece"] == 2
        assert first["left_in_round"] == 1 and note_contest.standing(store, "finding:one") == ""
        second = step.body()
        assert step.heard == ["small", "middle"] and second["judged"] == 0
        third = step.body()
        assert step.heard == ["small", "middle", "large"]
        assert third["judged"] == 1 and third["standing_set"] == 1 and third["judges_waiting_on_the_piece"] == 0
        own = notes.name_for("finding:one", "the warp's own reading")
        assert note_contest.readings(store, own) == {"small": 900.0, "middle": 800.0, "large": 700.0}
        assert note_contest.standing(store, "finding:one") == own
    finally:
        store.close()


def test_a_turn_with_time_hears_the_whole_panel_at_once(tmp_path, monkeypatch):
    """Intention: with time left nothing is spread out - every judge is heard and the piece is settled."""
    store = _store(tmp_path)
    try:
        step = _Contest(SharedStandIn(tmp_path, store, lambda said: None))
        monkeypatch.setattr(kg_notes, "out_of_turn", lambda: False)
        said = step.body()
        assert step.heard == ["small", "middle", "large"] and said["judged"] == 1 and said["judges_heard"] == 3
    finally:
        store.close()


def test_one_judges_part_of_a_verdict_is_only_its_own():
    """Intention: `just` keeps one judge's score, wrongs, tags and why, and nothing of the others."""
    whole = {"by": {"a": 0.9, "b": 0.2}, "wrong_by": {"b": [1]}, "tags": {"a": ["exact"]}, "why": {"b": "no"}}
    assert note_contest.just(whole, "b") == {"by": {"b": 0.2}, "wrong_by": {"b": [1]}, "tags": {}, "why": {"b": "no"}}
    assert note_contest.just({}, "a") == {"by": {}, "wrong_by": {}, "tags": {}, "why": {}}


def test_the_fleet_seen_as_one_judge_names_only_that_judge():
    """Intention: OneJudge names the one model and hands everything else to the fleet."""
    class _Fleet:
        def names(self):
            return ["small", "large"]

        def ask(self, name, prompt):
            return f"{name}: {prompt}"

    one = OneJudge(_Fleet(), "large")
    assert one.names() == ["large"] and one.ask("large", "hi") == "large: hi"
    assert OneJudge(_Fleet(), "gone").names() == []
