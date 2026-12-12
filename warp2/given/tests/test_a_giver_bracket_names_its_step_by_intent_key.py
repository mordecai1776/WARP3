# WARP3/warp2/given/tests/test_a_giver_bracket_names_its_step_by_intent_key.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/given/tests/test_a_giver_bracket_names_its_step_by_intent_key.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/resume.py (Resume.step), warp2/record/receipts.py,
#              warp2/given/settle_bracket.py (Bracket).
#  Description:
#    A Giver bracket written inside a step's body carries that step's intent
#    key (the same key the step's journal line carries as "receipt") and says
#    its join is exact; one written outside any step says its join is only
#    inferred by pid+time. Two steps get their own keys. On the old code the
#    bracket line has no intent at all (BUILD_LOG 2878).
#  User intention (Andrew, defect rule 7: no silent degradation); Codex 869's
#    ask: join by an existing pre-execution intent key, never a guessed seq.
# ============================================================================
from __future__ import annotations

import json

from warp2.given.settle_bracket import NAME, Bracket
from warp2.record.receipts import Receipts
from warp2.record.resume import Resume


def _lines(state):
    """Intention: the bracket lines written so far."""
    path = state / "diagnostics" / NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _settle_inside(state, ticket_id):
    """Intention: a stand-in step body that settles one ticket, as do_work's Giver does."""
    # Intention: Settle one synthetic ticket inside the enclosing receipt context.
    def body():
        with Bracket(state, "settle", {"id": ticket_id, "key": "k", "part": "p", "model": "m"}) as bracket:
            bracket.done = "settled"
        return {"outcome": "ok"}
    return body


# Intention: Verify a bracket inside a step carries its intent key.
def test_a_bracket_inside_a_step_carries_its_intent_key(tmp_path):
    resume = Resume(Receipts(tmp_path / "receipts.jsonl"))
    first = resume.step("do_work", "do_work", _settle_inside(tmp_path, "t1"), payload={"occurrence": "1"})
    second = resume.step("do_work", "do_work", _settle_inside(tmp_path, "t2"), payload={"occurrence": "2"})
    rows = _lines(tmp_path)
    assert [row["ticket"] for row in rows] == ["t1", "t2"]
    assert rows[0]["intent"] == first["key"] and rows[1]["intent"] == second["key"]
    assert first["key"] != second["key"]
    assert all(row["join"] == "exact_by_intent" and row["step"] == "do_work" for row in rows)


# Intention: Verify a bracket outside any step says its join is inferred.
def test_a_bracket_outside_any_step_says_its_join_is_inferred(tmp_path):
    with Bracket(tmp_path, "settle", {"id": "t0"}) as bracket:
        bracket.done = "settled"
    row = _lines(tmp_path)[0]
    assert row["intent"] == "" and row["join"] == "inferred_pid_time"


# Intention: Verify the key is let go when the step ends even by error.
def test_the_key_is_let_go_when_the_step_ends_even_by_error(tmp_path):
    resume = Resume(Receipts(tmp_path / "receipts.jsonl"))

    # Intention: Simulate a step error to verify context cleanup.
    def broken():
        raise ValueError("cut off")
    try:
        resume.step("do_work", "do_work", broken, payload={"occurrence": "x"})
    except ValueError:
        pass
    with Bracket(tmp_path, "settle", {"id": "after"}) as bracket:
        bracket.done = "settled"
    assert _lines(tmp_path)[-1]["join"] == "inferred_pid_time"
