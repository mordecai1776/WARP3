# WARP3/warp2/given/tests/test_every_giver_settlement_is_measured_by_ticket.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/given/tests/test_every_giver_settlement_is_measured_by_ticket.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/given/giver.py (Giver), warp2/given/settle_bracket.py.
#  Description:
#    Each ticket the Giver settles writes one line in
#    state/diagnostics/giver_brackets.jsonl, keyed by the ticket, saying
#    what was done (settled / no_point / failed) with memory before and
#    after - and a settlement that fails is still written and never stops
#    the try. On the old giver no line is written (BUILD_LOG 2877).
#  User intention (Andrew, defect rule 7: no silent degradation); Codex 868's
#    ask for a passive, ticket-keyed bracket around the Eye save.
# ============================================================================
from __future__ import annotations

import json
import random

from warp2.given.giver import Giver


class _Point:
    """A stand-in action pair: asked gives an id; settling records, or fails when told to."""

    # Intention: Initialize this test stand-in with its configured point or failure behavior.
    def __init__(self, fail: bool) -> None:
        self.fail = fail
        self.settled = []

    # Intention: Return a deterministic stand-in ticket id without opening the Eye.
    def ask(self, tags, prior):
        return {"id": f"row{len(self.settled)}", "graduated": False}

    # Intention: Record this stand-in settlement, or simulate the configured save failure.
    def settle(self, row_id, outcome):
        if self.fail:
            raise RuntimeError("eye save failed")
        self.settled.append((row_id, outcome))


class _Decisions:
    """A stand-in registry handing out one point."""

    # Intention: Initialize this test stand-in with its configured point or failure behavior.
    def __init__(self, point) -> None:
        self.point = point

    # Intention: Return the stand-in point for this test.
    def get(self, name, choices):
        return self.point


# Intention: Read the bracket records emitted in the scratch test state.
def _lines(tmp_path) -> list:
    path = tmp_path / "diagnostics" / "giver_brackets.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


# Intention: Build a deterministic Giver using only the stand-in decision point.
def _giver(tmp_path, point) -> Giver:
    giver = Giver(tmp_path, rng=random.Random(4))
    giver.decisions = _Decisions(point)  # Intention: no Eye skills, so only the settle path is in play.
    return giver


# Intention: Verify each settled ticket writes one keyed line.
def test_each_settled_ticket_writes_one_keyed_line(tmp_path):
    point = _Point(fail=False)
    giver = _giver(tmp_path, point)
    tickets = [giver.choose("build", part, "m", 0, 0) for part in ("coding rules", "style")]
    giver.saw(tickets, True)
    rows = [row for row in _lines(tmp_path) if row["what"] == "settle"]
    assert len(rows) == 2 and len(point.settled) == 2
    assert [row["part"] for row in rows] == ["coding rules", "style"]
    assert all(row["done"] == "settled" and row["ticket"] and row["key"] == "build" for row in rows)
    assert all("before_mb" in row and "after_mb" in row and row["seconds"] >= 0 for row in rows)


# Intention: Verify a failed settlement is written and the try goes on.
def test_a_failed_settlement_is_written_and_the_try_goes_on(tmp_path):
    giver = _giver(tmp_path, _Point(fail=True))
    ticket = giver.choose("build", "coding rules", "m", 0, 0)
    assert giver.saw([ticket], False) == 1
    rows = _lines(tmp_path)
    assert rows and rows[0]["done"] == "failed"


# Intention: Verify a ticket with no point is written as such.
def test_a_ticket_with_no_point_is_written_as_such(tmp_path):
    giver = Giver(tmp_path, rng=random.Random(5))  # Intention: no registry - nothing to settle.
    ticket = giver.choose("build", "coding rules", "m", 0, 0)
    ticket["id"] = "given-by-hand"
    giver.saw([ticket], True)
    assert [row["done"] for row in _lines(tmp_path)] == ["no_point"]
