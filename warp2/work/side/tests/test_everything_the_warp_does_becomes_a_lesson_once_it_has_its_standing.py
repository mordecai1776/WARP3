# WARP3/warp2/work/side/tests/test_everything_the_warp_does_becomes_a_lesson_once_it_has_its_standing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_everything_the_warp_does_becomes_a_lesson_once_it_has_its_standing.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/happenings.py (Happenings, example_of); warp2/work/side/eye_from_models.py (in_turn).
#  Description:
#    A journal entry is a lesson only when it has its outcome: one that went through is a pass, an error is a
#    fail with its error in what came of it, and an entry with no outcome or no verb is not taken. The journal
#    is read forward a block at a time from where the last reading stopped; the place is moved on only when the
#    caller says the block is done, so a block not finished is read again and nothing is skipped; a line still
#    being written is left for the next reading. The lessons are taken in turn with the models' answers.
#  User intention (Andrew, 2026-12-03 21:03): "Everything that happens in the warp should become training data
#    after it has the tags to let the model being trained know where it stands".
# ============================================================================
from __future__ import annotations

import json

from warp2.work.side import eye_from_models, happenings


def _journal(state, entries: list, unfinished: str = "") -> None:
    """Intention: a stand-in journal - one entry a line, and perhaps a last line still being written."""
    folder = state / "journals"
    folder.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(entry) + "\n" for entry in entries) + unfinished
    (folder / "continuous.jsonl").write_text(text, encoding="utf-8")


def _entry(seq: int, verb: str, outcome: str, **more) -> dict:
    """Intention: one act as the journal writes it."""
    return {"seq": seq, "verb": verb, "outcome": outcome, "target": "store:facts", "basis": "measured", **more}


def test_an_act_is_a_lesson_only_when_it_has_its_outcome():
    """Intention: the outcome is the tag that says where the act stands - no outcome, no lesson."""
    went = happenings.example_of(_entry(7, "index_tree", "ok", value={"seen": 3}))
    assert went["passed"] and went["kind"] == "did: index_tree" and went["output"] == "journal:7"
    assert went["source"] == "journal" and "index_tree on store:facts" in went["instruction"]
    assert json.loads(went["response"]) == {"seen": 3}
    failed = happenings.example_of(_entry(8, "train_eye", "error", error="MemoryError()", value=None))
    assert not failed["passed"] and json.loads(failed["response"])["error"] == "MemoryError()"
    assert happenings.example_of({"seq": 9, "verb": "index_tree"}) is None
    assert happenings.example_of({"seq": 9, "outcome": "ok"}) is None
    assert happenings.example_of("not an entry") is None


def test_the_journal_is_read_forward_a_block_at_a_time_and_nothing_is_skipped(tmp_path):
    """Intention: every act is offered once; a block is passed by only when the caller says it is done."""
    entries = [_entry(n, "do_work", "ok" if n % 2 else "error") for n in range(1, 6)]
    _journal(tmp_path, entries + [{"seq": 99, "verb": "no outcome yet"}], unfinished='{"seq": 100, "verb": "half')
    reading = happenings.Happenings(tmp_path)
    first = reading.block(2)
    assert [one["output"] for one in first] == ["journal:1", "journal:2"]
    assert [one["output"] for one in happenings.Happenings(tmp_path).block(2)] == ["journal:1", "journal:2"], \
        "not passed by, so read again"
    reading.passed_by()
    again = happenings.Happenings(tmp_path)
    rest = again.block(10)
    assert [one["output"] for one in rest] == ["journal:3", "journal:4", "journal:5"]
    again.passed_by()
    assert happenings.Happenings(tmp_path).block(10) == [], "the line still being written waits for the next reading"
    assert happenings.Happenings(tmp_path / "no warp here").block(3) == []


def test_what_the_warp_did_is_taken_in_turn_with_what_the_models_answered(tmp_path):
    """Intention: one stream of lessons - every kind of work in turn, the warp's own acts among them."""
    _journal(tmp_path, [_entry(1, "index_tree", "ok"), _entry(2, "index_tree", "ok")])
    acts = happenings.Happenings(tmp_path).block(2)
    answers = [{"source": "outputs", "output": "a1", "kind": "build", "passed": True}]
    taken = [one["output"] for one in eye_from_models.in_turn(answers + acts, taught={"journal:1"})]
    assert taken == ["a1", "journal:2"]
