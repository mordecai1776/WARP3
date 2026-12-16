# WARP3/warp2/gate/tests/test_a_gate_look_is_bounded_by_what_it_measures.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/gate/tests/test_a_gate_look_is_bounded_by_what_it_measures.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/gate/calls_exist.py (_ask), warp2/models/patience.py (Patience, reach_of).
#  Description:
#    The gate's look at whether a call exists waits the REACH the patience book works out from the looks that
#    answered - not `whole`, which only doubles on a miss and which nothing else waits on (it stood at 21,600 s for
#    "gate look" and 6.1e18 s for a model on 2026-12-15). And a look that answers SAYS HOW LONG IT TOOK, so the
#    next look's bound is its own measure; a look ended at the bound widens it, one that went quiet earlier widens
#    the silence instead.
#  User intention (Andrew, 2026-09-24): "there should not be a time out, just a check to make sure it is still
#    running - and if there really has to be one make it adaptive, so if everything fails then it tries again with
#    more and more time until something does not fail."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.gate import calls_exist
from warp2.models.patience import MAX_CALL_SECONDS, Patience, reach_of


def _book(tmp_path, row: dict) -> Path:
    """Intention: a patience book holding one row for the gate's look."""
    path = tmp_path / "patience.json"
    path.write_text(json.dumps({"gate look": row}), encoding="utf-8")   # the book is flat: one row a name
    return path


def _ran(how: str, seconds: float, said: str = "") -> dict:
    """Intention: what run_watched gives back for one look."""
    return {"how": how, "code": 0, "said": said, "seconds": seconds}


def test_the_look_waits_the_reach_and_says_how_long_it_took(tmp_path, monkeypatch):
    """Intention: the wait handed to the child is the reach, never the runaway `whole`; the answer's own time is
    kept, so the next look's reach is twice the longest that worked."""
    from warp2.record.children import FINISHED
    path = _book(tmp_path, {"answered": 9, "missed": 3, "silence": 90.0, "whole": 21600.0})
    monkeypatch.setattr(calls_exist, "_patience", lambda: Patience(path))
    asked = {}

    def watched(command, seconds, cwd, quiet_seconds):
        """Intention: the bounds the look was given, kept instead of running anything."""
        asked.update(seconds=seconds, quiet=quiet_seconds)
        return _ran(FINISHED, 42.0, said=f"{calls_exist.MARK}" + json.dumps({"missing": ["a.b"], "unknown": []}))

    monkeypatch.setattr("warp2.record.children.run_watched", watched)
    said = calls_exist._ask(["py", "look.py"], "gate look")
    assert said == {"missing": ["a.b"], "unknown": []}
    assert asked["seconds"] == MAX_CALL_SECONDS and asked["quiet"] == 90.0, "the reach, not the whole"
    row = json.loads(path.read_text(encoding="utf-8"))["gate look"]
    assert row["answered"] == 10 and row["worked"] == 42.0 and row["in_a_row"] == 0
    assert reach_of(row) == MAX_CALL_SECONDS, "the reach never falls under where every look starts"
    assert row["whole"] == 21600.0, "the whole is left as it was - nothing waits on it"


def test_a_look_ended_at_its_bound_widens_the_bound_and_one_that_went_quiet_widens_the_silence(tmp_path, monkeypatch):
    """Intention: the two ways a look is ended are told apart by how long it ran, and each widens the room it was
    short of."""
    from warp2.record.children import TIMED_OUT
    for ran_for, grew in ((MAX_CALL_SECONDS, "reach"), (MAX_CALL_SECONDS / 2.0, "silence")):
        path = _book(tmp_path, {"answered": 9, "missed": 0, "silence": 90.0, "whole": 600.0})
        monkeypatch.setattr(calls_exist, "_patience", lambda path=path: Patience(path))
        monkeypatch.setattr("warp2.record.children.run_watched",
                            lambda command, seconds, cwd, quiet_seconds, took=ran_for: _ran(TIMED_OUT, took))
        assert calls_exist._ask(["py", "look.py"], "gate look") is None
        row = json.loads(path.read_text(encoding="utf-8"))["gate look"]
        if grew == "reach":
            assert int(row.get("in_a_row") or 0) == 1 and reach_of(row) > MAX_CALL_SECONDS, "ran out: more room"
            assert row["silence"] == 90.0, "it was not quiet, so the silence is left as it was"
        else:
            assert row["silence"] == 180.0, "it went quiet: twice the silence next time"
            assert int(row.get("in_a_row") or 0) == 0, "it did not run out, so the bound is left as it was"
