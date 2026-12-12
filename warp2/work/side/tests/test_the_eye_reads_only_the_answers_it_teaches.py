# WARP3/warp2/work/side/tests/test_the_eye_reads_only_the_answers_it_teaches.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eye_reads_only_the_answers_it_teaches.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye_from_models.py (one_turn); warp2/train/outputs.py (Outputs);
#              warp2/train/outputs_rows.py (OutputsRows light / whole).
#  Description:
#    BUILD_LOG 2892. teach_eye_what_models_did read the words of EVERY graded answer (about 26,000, two evidence
#    files each) before its 150 s turn began, to teach one or two of them; the step took 1,000-2,900 s. Now the
#    answers come light (id, kind, passed) and only the ones taught are read whole. The test keeps 40 graded
#    answers, teaches one, and counts the evidence reads: the old code reads all 80, the new reads 2. The light
#    examples keep and leave out the same answers the whole ones do, and a light one read whole is the same lesson.
#  User intention (Andrew, 2026-12-03 20:49): "Everything that is done by a model should train the eye on that
#    task. EVERYTHING." - every answer is still there to be taught; only the reading waits for its turn.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.record.evidence import Evidence
from warp2.train.outputs import Outputs
from warp2.train.outputs_rows import OutputsRows
from warp2.work.side import eye_from_models as source


def _record(state, many: int) -> list:
    """Intention: `many` kept answers, each graded (passes and fails), and one graded by a check that is never taught."""
    outputs = Outputs.for_state(state)
    ids = []
    for n in range(many):
        oid = outputs.keep("nanny-1", f"ask number {n}", f"answer number {n}", kind="build" if n % 2 else "judge")
        outputs.graded(oid, passed=bool(n % 3), score=0.5, how="gate")
        ids.append(oid)
    check = outputs.keep("nanny-1", "a check", "its answer", kind="build")
    outputs.graded(check, passed=True, score=1.0, how="held-out check")
    return ids


def test_a_turn_reads_the_words_of_only_the_answers_it_teaches(tmp_path, monkeypatch):
    """Intention: one answer taught is two evidence reads (its ask and its answer), not every answer's."""
    _record(tmp_path, 40)
    reads = []
    real = Evidence.text
    monkeypatch.setattr(Evidence, "text", lambda self, digest: reads.append(digest) or real(self, digest))
    taught = []
    monkeypatch.setattr(source, "teach_one", lambda book, example: taught.append(example) or None)
    monkeypatch.setattr(source, "links_of", lambda example: [])
    # Intention: the turn has time for one answer only - the clock is past its end once one is taught.
    clock = iter([0.0] + [1000.0] * 10000)
    monkeypatch.setattr("time.monotonic", lambda: next(clock))
    book = SimpleNamespace(grow=lambda: [], warp=SimpleNamespace(save=lambda **kw: None))
    receipt = source.one_turn(tmp_path, 150.0, book=book)
    assert receipt["taught"] == 1
    assert len(reads) == 2
    assert "ask number" in taught[0]["instruction"]
    assert "answer number" in taught[0]["instruction"] + taught[0]["response"]


def test_light_examples_keep_the_same_answers_and_read_whole_are_the_same_lessons(tmp_path):
    """Intention: light changes when the words are read, never which answers are taught or what they teach."""
    _record(tmp_path, 12)
    rows = OutputsRows(tmp_path)
    whole = rows.examples()
    light = rows.examples(light=True)
    assert [one["output"] for one in light] == [one["output"] for one in whole]
    assert all("instruction" not in one for one in light)
    assert [rows.whole(one) for one in light] == whole
    given = {"output": "x", "instruction": "a", "response": "b"}
    assert rows.whole(given) is given
