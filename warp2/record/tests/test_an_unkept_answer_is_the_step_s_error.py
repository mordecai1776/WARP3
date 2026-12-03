# WARP3/warp2/record/tests/test_an_unkept_answer_is_the_step_s_error.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_an_unkept_answer_is_the_step_s_error.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/record/resume.py, warp2/record/pathway.py.
#  Description:
#    A step whose answer the receipt cannot keep exactly (a tuple) is recorded
#    as that step's error; it does not end the runner, and is not remembered
#    as done.
#  User intention (Andrew, 2026-08-27): a kill should cost the current step,
#    not the run. (BUILD_LOG 2143: 2026-11-20 11:47 UTC one side step's tuple
#    stopped the whole warp.)
# ============================================================================
from __future__ import annotations

from warp2.record.tests.test_pathway import _pathway
from warp2.record.tests.test_receipts_and_resume import _resume


def _tuple_answer():
    """Intention: an answer that cannot be kept exactly - it holds a tuple."""
    return {"worst": [("a", 1)]}


def test_resume_says_the_answer_was_unkept_and_remembers_nothing(tmp_path):
    resume, receipts = _resume(tmp_path)
    done = resume.step("look", "tags", _tuple_answer)
    assert done["outcome"] == "unkept"
    assert "tuple" in done["error"]
    assert receipts.completed(done["key"]) is None


def test_the_pathway_records_the_step_as_an_error_and_goes_on(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    first = p.act("look", _tuple_answer, target="tags", mutating=True, score=500, isolate=False)
    assert first["outcome"] == "error"
    assert "could not be kept exactly" in first["error"]
    # The next step still runs.
    second = p.act("write", lambda: "written", target="out.py", mutating=True, score=500, isolate=False)
    assert second["outcome"] == "ok"
