# WARP3/warp2/parts/tests/test_reliable_size.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/tests/test_reliable_size.py
#  Used by   : pytest.
#  Uses      : warp2/parts/reliable_size.py, warp2/record/evidence.py.
#  Description:
#    The proven size held to the record: it follows where answers start to
#    fail, one lucky answer proves little, the table is read on and never
#    read again, and a model with no record of its own borrows the crowd's
#    only up to what its roster says it can write.
#  User intention (Andrew, 2026-09-23): a limit parts "could grow to where
#    that limit was their proven reliable size".
# ============================================================================
from __future__ import annotations

import json

from warp2.parts.reliable_size import BIN, ReliableSize, SizeRecord, proven, surely
from warp2.record.evidence import Evidence


def test_the_size_is_where_answers_stop_coming_back_good():
    """Intention: small answers always accepted, big ones always cut off — the proven size sits between."""
    cells = {str(at): [5, 5] for at in range(0, 20)}
    cells.update({str(at): [5, 0] for at in range(20, 40)})
    size = proven(cells)
    assert 10 * BIN < size <= 20 * BIN


def test_one_lucky_answer_proves_little():
    """Intention: measured 2026-09-23 — one accepted 48,000-character answer among twelve must not make the size 48,000."""
    cells = {"2": [10, 8], "3": [10, 7], "188": [1, 1]}
    assert proven(cells) < 188 * BIN
    assert surely(1, 1) < surely(20, 20) < 1.0


def test_the_record_is_read_on_from_where_it_stopped(tmp_path):
    """Intention: a do_work answer — inline or kept in evidence — counted once, and only new lines read next time."""
    state = tmp_path / "state"
    (state / "journals").mkdir(parents=True)
    held = Evidence(state / "evidence").put(json.dumps(
        {"model": "fixed:1b", "issues": ["no"], "files": {"a.py": "x" * 600}}))
    first = [{"verb": "do_work", "value": {"model": "fixed:1b", "issues": [], "files": {"a.py": "x" * 300}}},
             {"verb": "do_work", "value": {"evidence": held, "preview": "", "bytes": 1}}]
    journal = state / "journals" / "run.jsonl"
    journal.write_text("\n".join(json.dumps(x) for x in first) + "\n", encoding="utf-8")
    record = SizeRecord(state)
    assert record.table() == {"fixed:1b": {"1": [1, 1], "2": [1, 0]}}
    with journal.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(first[0]) + "\n")
    assert record.table()["fixed:1b"]["1"] == [2, 2]
    assert SizeRecord(state).table()["fixed:1b"]["1"] == [2, 2]


class Declares:
    """Intention: a fleet that says how much each model can write."""

    def answer_room(self, name: str) -> int:
        return 1000


class Table:
    """Intention: a record whose table the test decides."""

    def __init__(self, table) -> None:
        self._table = table

    def table(self) -> dict:
        return self._table


def test_measured_beats_declared_and_the_crowd_is_capped():
    """Intention: a model's own record decides; the crowd's only up to what the roster declares."""
    table = {"measured": {str(at): [5, 5] for at in range(0, 20)}}
    sizes = ReliableSize("unused", fleet=Declares(), record=Table(table))
    assert sizes.chars("measured") > 1000
    assert sizes.chars("new-model") == 1000
    assert ReliableSize("unused", fleet=None, record=Table({})).chars("anyone") == 0
