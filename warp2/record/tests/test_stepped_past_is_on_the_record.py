# WARP3/warp2/record/tests/test_stepped_past_is_on_the_record.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_stepped_past_is_on_the_record.py
#  Used by   : pytest (and the tiny runner on the Linux VM).
#  Uses      : warp2/record/swallowed.py (noted, snapshot, since, joined),
#              warp2/record/supervisor.py (Supervisor.run),
#              warp2/record/tests/test_supervisor.py (_supervisor),
#              warp2/record/tests/test_pathway.py (_pathway).
#  Description:
#    An error a step's body catches and goes on from is counted on THAT
#    step's outcome, by place and error kind — inline and in a child — so a
#    step that ends "ok" while hiding an error is visible in the record.
#  User intention (Andrew, defect rule 7): no silent degradation. Open item
#    (a), 2026-10-17: noted() counted only in memory.
# ============================================================================
from __future__ import annotations

from warp2.record import swallowed
from warp2.record.tests.test_pathway import _pathway
from warp2.record.tests.test_supervisor import _supervisor


def _hides_an_error():
    """Intention: a body that catches its own failure and still ends ok — the kind a repair can fake."""
    try:
        float(None)
    except TypeError as exc:
        swallowed.noted("tests/stepped_past:_hides_an_error", exc)
    return "fine"


def _hides_nothing():
    """Intention: a clean body, to show nothing is written when nothing was stepped past."""
    return "fine"


def test_since_counts_only_what_came_after():
    """Intention: the tally is the part of the count after the snapshot, not the whole history."""
    swallowed.noted("tests/stepped_past:since", ValueError("before"))
    before = swallowed.snapshot()
    swallowed.noted("tests/stepped_past:since", ValueError("after"))
    assert swallowed.since(before) == {"tests/stepped_past:since: ValueError": 1}
    assert swallowed.joined({"a": 1}, {"a": 2, "b": 1}) == {"a": 3, "b": 1}


def test_an_inline_step_says_what_it_stepped_past(tmp_path, monkeypatch):
    """Intention: the fix — the old outcome had no "stepped_past" at all."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("hides", _hides_an_error, isolate=False)
    assert got["outcome"] == "ok"
    assert got["stepped_past"] == {"tests/stepped_past:_hides_an_error: TypeError": 1}
    clean = sup.run("clean", _hides_nothing, isolate=False)
    assert clean["stepped_past"] == {}


def test_an_isolated_step_brings_its_child_count_back(tmp_path, monkeypatch):
    """Intention: a child counts in its own process; the count must still reach the record."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("hides", _hides_an_error, isolate=True)
    assert got["outcome"] == "ok"
    assert got["stepped_past"] == {"tests/stepped_past:_hides_an_error: TypeError": 1}


def test_the_journal_entry_carries_it(tmp_path, monkeypatch):
    """Intention: the count is on the step's entry in the chain, not only in memory."""
    p = _pathway(tmp_path, monkeypatch)
    got = p.act("hides", _hides_an_error, isolate=False)
    assert got["outcome"] == "ok"
    assert got["entry"]["stepped_past"] == {"tests/stepped_past:_hides_an_error: TypeError": 1}
    clean = p.act("clean", _hides_nothing, isolate=False)
    assert "stepped_past" not in clean["entry"]
