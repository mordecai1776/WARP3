# WARP3/warp2/house/tests/test_a_pending_house_line_is_rejoined_as_a_new_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_pending_house_line_is_rejoined_as_a_new_line.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/house/rejoin.py, warp2/house/residency.py,
#              warp2/record/journal.py and warp2/record/evidence.py (the real
#              receipt path), warp2/webs/builder.py (read as text).
#  Description:
#    BUILD_LOG 2254. An oracle tried line that said "pending" is written to a
#    real receipts lane - inline, and put out of line into the evidence store
#    as a big receipt is - and read back. When the house's late line for that
#    id comes, ONE new "rejoined" line says how long each side took and that
#    it was late; the receipt is not changed by a single byte, and a second
#    run writes nothing more. With no house line, the pending line stays open
#    until close_after() and is then closed as "never answered". The assemble
#    turn runs it after the oracle.
#    All fail on the old code: warp2/house/rejoin.py did not exist.
#  User intention (Andrew): keep everything; records are written, not rewritten.
#    (Claude 696 / Muse 2418 / Muse 2420; Codex 617: the timeout id read back
#    through the receipt/evidence path.)
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.house import rejoin
from warp2.house.residency import PENDING, Residency
from warp2.record.evidence import Evidence
from warp2.record.journal import Journal

SENT = "0f" * 16


def _tried(sent=SENT, seconds=600.2):
    """Intention: an oracle receipt value as builder writes it, with one pending house attempt."""
    return {"did": "assembled", "oracle": {"did": "nothing", "tried": [
        {"model": "granite-4.1-3b", "seconds": seconds, "got": "error", "error": "Unreachable: timeout",
         "request_id": sent, "house": PENDING},
        {"model": "qwen3-1.7b", "seconds": 62.0, "got": "yes", "error": ""}]}}


def _lane(state: Path, value: dict, big: bool = False) -> Path:
    """Intention: the receipt written by the real journal; `big` puts its value out of line into evidence."""
    if big:
        value = {**value, "padding": "x" * 20000}
    lane = Journal(state / "journals" / "continuous.jsonl", evidence=Evidence(state / "evidence"))
    lane.append({"verb": "assemble_webs", "target": "state:webs", "outcome": "ok", "value": value})
    return lane.path


def _house_line(state: Path, sent=SENT, took=1272.0):
    """Intention: the house's own late line for that id, as the house server writes it."""
    now = time.time()
    Residency(state, own=lambda: 0, clock=lambda: now).note(
        "/api/chat", "granite-4.1-3b", 200, "card", [], asked_at=now - took, request_id=sent)


def _book(state: Path) -> list:
    path = state / "house" / "rejoined.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_a_late_house_line_is_rejoined_once_and_the_receipt_is_unchanged(tmp_path):
    lane = _lane(tmp_path, _tried())
    before = lane.read_bytes()
    assert rejoin.run(tmp_path) == {"rejoined": 0, "never_answered": 0, "still_pending": 1}
    assert _book(tmp_path) == []
    _house_line(tmp_path)
    assert rejoin.run(tmp_path)["rejoined"] == 1
    [line] = _book(tmp_path)
    assert line["kind"] == "rejoined" and line["request_id"] == SENT and line["house"] == "200"
    assert line["late"] is True and abs(line["house_seconds"] - 1272.0) < 0.01
    assert abs(line["late_by"] - (1272.0 - 600.2)) < 0.01
    assert line["pending"]["seq"] == 0 and line["pending"]["at"] == "value/oracle/tried/0"
    assert lane.read_bytes() == before
    assert rejoin.run(tmp_path) == {"rejoined": 0, "never_answered": 0, "still_pending": 0}
    assert len(_book(tmp_path)) == 1


def test_the_id_is_read_back_from_a_receipt_put_into_evidence(tmp_path):
    lane = _lane(tmp_path, _tried(), big=True)
    stored = json.loads(lane.read_text(encoding="utf-8").splitlines()[-1])
    assert isinstance(stored.get("value"), dict) and stored["value"].get("evidence")  # out of line, as the runner's
    _house_line(tmp_path, took=30.0)
    assert rejoin.run(tmp_path)["rejoined"] == 1
    [line] = _book(tmp_path)
    assert line["request_id"] == SENT and line["late"] is False and line["late_by"] == 0.0


def test_a_line_the_house_never_wrote_is_closed_only_after_its_time(tmp_path):
    _lane(tmp_path, _tried(seconds=600.0))
    limit = rejoin.close_after(600.0)
    assert rejoin.run(tmp_path, now=time.time() + limit - 60)["still_pending"] == 1
    assert _book(tmp_path) == []
    assert rejoin.run(tmp_path, now=time.time() + limit + 60)["never_answered"] == 1
    [line] = _book(tmp_path)
    assert line["kind"] == "never_answered" and line["closed_after"] == limit and line["request_id"] == SENT


def test_the_close_time_is_four_times_the_wait_with_a_two_hour_floor():
    assert rejoin.close_after(10) == 7200.0
    assert rejoin.close_after(3000) == 12000.0
    assert rejoin.close_after(None) == 7200.0


def test_the_assemble_turn_rejoins_after_the_oracle():
    text = (Path(__file__).resolve().parents[2] / "webs" / "builder.py").read_text(encoding="utf-8")
    assert text.index("oracle.turn(") < text.index("rejoin.run(state_dir)")
