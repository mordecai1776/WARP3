"""A refused admission survives restart without becoming a failed try."""
from warp2.record.pathway import Pathway
from warp2.record.stamp import Stamps
from warp2.work.side.failures import StepFailures
import pytest


def test_room_refusal_is_kept_and_does_not_add_to_the_streak(tmp_path, monkeypatch):
    """Intention: use the real pathway and receipts; memory is the only stand-in."""
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    p = Pathway(tmp_path, tmp_path / "state", "check",
                stamps=Stamps(tmp_path, run_id="check", clauses="c", model="m"))
    result = {"outcome": "error", "seconds": 20.0, "error": "body broke", "isolated": True}
    monkeypatch.setattr(p.supervisor, "run", lambda *args, **kw: dict(result))
    p.act("train_eye", lambda: None, mutating=True, score=900, occurrence="failed")
    before = StepFailures(p.receipts.journal.path, ["train_eye"])
    result.update(outcome="refused", error="no room", memory={"needed_mb": 17705, "room_mb": 0})
    got = p.act("train_eye", lambda: None, mutating=True, score=900, occurrence="room")
    rows = list(p.receipts.journal.entries())
    assert rows[-1]["outcome"] == "incomplete"
    assert rows[-1]["effect"]["refused_for"] == "room"
    assert not p.receipts.completed(got["entry"]["receipt"])
    after = StepFailures(p.receipts.journal.path, ["train_eye"])
    assert after.weight == before.weight
    assert after.tries == before.tries
    assert after.began == before.began
    assert after.took == before.took


def test_unknown_refusals_still_count_as_failures(tmp_path):
    """Intention: old incomplete records have no proven reason; do not reinterpret them."""
    import json
    lane = tmp_path / "receipts.jsonl"
    rows = [{"kind": "intent", "key": "x", "verb": "x", "ts": "2026-11-26T20:00:00+00:00"},
            {"kind": "receipt", "key": "x", "verb": "x", "outcome": "incomplete",
             "effect": {}, "ts": "2026-11-26T20:00:05+00:00"}]
    lane.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    assert StepFailures(lane, ["x"]).weight["x"] == 1.0


@pytest.mark.parametrize("change", [
    {"outcome": "error"}, {"isolated": False}, {"memory": None},
    {"memory": {"room_mb": 0}}, {"memory": {"needed_mb": 10, "room_mb": 1}},
])
def test_only_proven_room_refusals_get_the_reason(change):
    """Intention: a missing reading, another refusal or a body error gets no exemption."""
    from warp2.record.pathway import _judged
    result = {"outcome": "refused", "isolated": True,
              "memory": {"needed_mb": 10, "room_mb": 0}}
    result.update(change)
    assert "refused_for" not in _judged(result, None, "train_eye")

