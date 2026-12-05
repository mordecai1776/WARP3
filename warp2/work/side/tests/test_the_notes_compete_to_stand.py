# WARP3/warp2/work/side/tests/test_the_notes_compete_to_stand.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_notes_compete_to_stand.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/store/{store,notes,note_contest}.py; warp2/work/side/kg_note_contest.py;
#              warp2/room/store_step_jobs.py (SharedStandIn).
#  Description:
#    Every note on a piece of data is kept and they compete: each judge's reading and tags are written on the
#    note, a judge never scores its own, the note its judges score highest is set to stand and a better one
#    takes its place; a judge that scores the standing note at or under the pass mark writes its own note, which
#    stands beside the others and is judged in the next round; the round is kept between turns and begins again.
#  User intention (Andrew, 2026-12-03 23:49): "It should keep all of them ... they should compete to stay ...
#    and if it thinks it is not better than what it can to it make another submission of the note".
# ============================================================================
from __future__ import annotations

from warp2.room.store_step_jobs import SharedStandIn
from warp2.store import note_contest, notes
from warp2.store.store import Store
from warp2.work.side.kg_note_contest import KgNoteContestStep


def _store(tmp_path):
    """Intention: one piece of data with two contenders - the warp's own note and one model's."""
    store = Store(tmp_path / "store", run="contest", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("finding:one", "has", attr="summary", value="the reader drops the last byte")
    own = notes.write(store, "finding:one", "the warp's own reading", says="a finding with a summary")
    model = notes.write(store, "finding:one", "small", says="the reader loses its last byte",
                        proves="the read is not exact")
    return store, own, model


class _Contest(KgNoteContestStep):
    """Intention: the step with stand-in judges - their verdicts and their own notes handed in by the test."""

    def __init__(self, shared, verdicts: list, writes: dict) -> None:
        super().__init__(shared)
        self.verdicts, self.writes, self.asked = list(verdicts), dict(writes), []

    def judges(self) -> list:
        return ["small", "large"]

    def pass_mark(self) -> float:
        return 0.5   # fault: ok the stand-in panel's pass mark - half of its scale, as the judges' own is

    def panel(self, piece: str, answer: str, only: str = "") -> dict:
        # Intention (BUILD_LOG 2619): the panel is heard one judge at a time; the stand-in's whole verdict for a
        # piece is taken when its first judge is asked, and each judge is given its own part of it.
        if only in ("", self.judges()[0]):
            self.asked.append(answer)
            self.now = self.verdicts.pop(0)
        return self.now

    def ask(self, judge: str, prompt: str) -> str:
        return self.writes.get(judge, "")


def test_every_judge_s_reading_is_kept_on_the_note_and_the_best_stands(tmp_path):
    """Intention: the readings and tags are in the KG on the note; a judge does not score its own; all are kept."""
    store, own, model = _store(tmp_path)
    try:
        batch = [(one["note"], one["by"], note_contest.line_of(one)) for one in note_contest.contenders(store, "finding:one")]
        at_model = [note for note, _by, _line in batch].index(model) + 1
        verdict = {"by": {"small": 0.9, "large": 0.8}, "wrong_by": {"large": [3 - at_model]},
                   "tags": {"large": ["exact", "reader"]}, "why": {"large": "it names the fault"}}
        assert note_contest.keep_verdict(store, batch, verdict) == 3, "small's reading of its own note is not kept"
        assert note_contest.readings(store, model) == {"large": 800.0}
        assert note_contest.readings(store, own) == {"small": 900.0, "large": 200.0}
        assert [row["value"] for row in store.current(subject=model, attr="judge_tags:large")] == ["exact, reader"]
        stood = note_contest.stand(store, "finding:one")
        assert stood["standing"] == model and note_contest.standing(store, "finding:one") == model
        assert len(note_contest.contenders(store, "finding:one")) == 2, "nothing is taken out"
        assert note_contest.thinks_it_can_do_better(store, own, 0.5) == ["large"]   # fault: ok half the scale
        assert "SAYS: the reader loses its last byte | PROVES: the read is not exact" == note_contest.line_of(
            notes.read(store, model))
    finally:
        store.close()


def test_a_judge_that_thinks_it_can_do_better_writes_its_own_and_the_rounds_go_on(tmp_path):
    """Intention: the unhappy judge's note is a new contender, judged next round, and takes the place if better."""
    store, own, model = _store(tmp_path)
    try:
        first = {"by": {"small": 0.6, "large": 0.4}, "wrong_by": {}, "tags": {}, "why": {}}
        second = {"by": {"small": 0.9, "large": 0.4}, "wrong_by": {"small": [1, 3]}, "tags": {}, "why": {}}
        step = _Contest(SharedStandIn(tmp_path, store, lambda said: None), [first, second],
                        {"large": "SAYS: the reader stops one byte early\nPROVES: the length is read short"})
        said = step.body()
        assert len(said.pop("judge_receipts")) == 2   # BUILD_LOG 2629: one receipt for each judge heard
        assert said == {"judged": 1, "readings": 3, "standing_set": 1, "new_notes": 1, "left_in_round": 0,
                        "round": 1, "judges": 2, "owed_paid": 0, "owed_left": 0, "judges_heard": 2,
                        "judges_waiting_on_the_piece": 0}
        mine = notes.name_for("finding:one", "large")
        assert notes.read(store, mine)[notes.SAYS] == "the reader stops one byte early"
        assert len(note_contest.contenders(store, "finding:one")) == 3 and step.behind()
        again = step.body()
        assert again["round"] == 2 and again["judged"] == 1 and len(step.asked[1].splitlines()) == 3
        assert note_contest.standing(store, "finding:one") in (own, model, mine)
        assert step.with_notes(store) == ["finding:one"]
    finally:
        store.close()
