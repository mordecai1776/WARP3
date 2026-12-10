# WARP3/warp2/work/side/tests/test_a_zero_verdict_names_its_exact_answer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_zero_verdict_names_its_exact_answer.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : turn_judge.py; record/evidence.py; test_a_judge_is_asked_only_what_it_can_read.py.
#  Description:
#    A zero-verdict receipt joins the actual house request to the exact answer bytes, including an empty
#    answer. Missing house identity stays unknown. Recording evidence does not turn unread text into a verdict.
#  User intention (Andrew): preserve completed work and evidence; self-tests measure and store only.
# ============================================================================
"""The receipt distinguishes silence from unread text without changing verdict rules."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from warp2.record.evidence import Evidence
from warp2.work.side.tests.test_a_judge_is_asked_only_what_it_can_read import _Judge, _Shared, _write


@pytest.mark.parametrize("answer", ["", "  no numbered verdict: \u03bb\n\t  "])
def test_zero_verdict_receipt_resolves_the_exact_answer_and_request(tmp_path, answer):
    """Intention: both silence and unread text round-trip exactly beside this ask's identity."""
    state = tmp_path / "state"
    shared = _Shared(state)
    step = _Judge(shared, answer)
    step.body()
    calls = []

    def request_id_of(name):
        """Intention: identify the judge actually asked, not a different model's latest request."""
        calls.append(name)
        return "this-ask"

    shared.loop = SimpleNamespace(fleet=SimpleNamespace(request_id_of=request_id_of))
    _write(state, 1, 1)
    receipt = step.body()
    assert receipt["asked"] == 1 and receipt["judged"] == 0
    assert receipt["held_for_the_next_judge"] == 1 and receipt["judge_can_read"] == 1
    assert receipt["request_id"] == "this-ask" and calls == [receipt["judge"]]
    ref = receipt["answer_evidence"]
    assert Path(ref["root"]).is_absolute()
    assert Evidence(ref["root"]).get(ref["sha256"]) == answer.encode("utf-8")


def test_a_non_house_judge_keeps_missing_request_identity_unknown(tmp_path):
    """Intention: no request ID is fabricated for a stand-in or non-house model."""
    state = tmp_path / "state"
    step = _Judge(_Shared(state), "unread")
    step.body()
    _write(state, 1, 1)
    receipt = step.body()
    assert receipt["request_id"] == ""
    ref = receipt["answer_evidence"]
    assert Evidence(ref["root"]).get(ref["sha256"]) == b"unread"
