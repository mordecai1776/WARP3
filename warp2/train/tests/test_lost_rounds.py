# WARP3/warp2/train/tests/test_lost_rounds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_lost_rounds.py
#  Used by   : pytest.
#  Uses      : warp2/train/lost_rounds.py, warp2/train/round_ledger.py,
#              warp2/train/runner.py (finish_lost), warp2/train/cycle.py,
#              warp2/train/candidate_check.py (keep, kept_path, main),
#              warp2/store/store.py (a store in a temp folder, never the live one).
#  Description:
#    A round the warp stopped in the middle of is found again: the one that
#    saved an adapter is checked, written down as ended, and carried when it
#    beat where training stood; every other unfinished start is written down
#    as lost. The check child keeps its own card, so a stop cannot lose it.
#  User intention (Andrew, 2026-09-25):
#    "then change it make it right and I will run it". Measured 09-24: round
#    28's check finished after the warp had stopped, and nothing kept it.
# ============================================================================
from __future__ import annotations

import json

from warp2.store.store import Store
from warp2.train import candidate_check as cc
from warp2.train.cycle import Cycle
from warp2.train.lost_rounds import LostRounds
from warp2.train.round_ledger import RoundLedger
from warp2.train.runner import TrainingRunner

MODEL = "qwen3-1.7b"
# Intention: 2026-09-24T17:01:43Z in nanoseconds, the way the trainer names adapters.
SAVED_NS = 1790269303695601000


def _rows(state):
    """Intention: the ledger as written, one dict a line."""
    return [json.loads(line) for line in
            (state / "training" / "round_ledger.jsonl").read_text().splitlines()]


def _stopped_round(state):
    """Intention: what the warp left on 09-24 — two starts with no end, the second saved an adapter."""
    path = state / "training" / "round_ledger.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"event": "started", "skill": "gate_compliance", "round": 28, "model": MODEL,
             "arm": "control", "items": [], "weights": [], "at": "2026-09-24T15:52:12+00:00"},
            {"event": "started", "skill": "gate_compliance", "round": 28, "model": MODEL,
             "arm": "control", "items": [], "weights": [], "at": "2026-09-24T16:59:41+00:00"}]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    adapter = state / "checkpoints" / MODEL / f"adapter-{SAVED_NS}"
    adapter.mkdir(parents=True)
    (state / "training" / "progress.jsonl").write_text(json.dumps(
        {"stage": "finished", "at": "2026-09-24T17:01:43.9+00:00", "final_train_loss": 1.2488}) + "\n")
    return str(adapter)


def test_the_stopped_round_is_finished_and_carried(tmp_path):
    state = tmp_path / "state"
    adapter = _stopped_round(state)
    store = Store(state)
    asked = []

    def prove(name, adapter="", against=None):
        asked.append(adapter)
        return {"pass_rate": 1 / 3, "passed_tasks": 1, "total_tasks": 3,
                "against": 0.0, "better": True}
    print("\n  [..] a round trained and saved an adapter; the warp stopped before it ended")
    done = TrainingRunner(state, store=store).finish_lost("gate_compliance", MODEL, prove)
    assert asked == [adapter]
    assert done["carried"] is True and done["checked"]["better"] is True
    assert Cycle(store).start_from("gate_compliance", MODEL)["carry_from"] == adapter
    assert [row["event"] for row in _rows(state)][-2:] == ["lost", "ended"]
    assert RoundLedger(state).unfinished("gate_compliance") == []
    print("  [OK] finished from its adapter, 1 of 3 against 0, carried into the next round")
    print(f"  [OK] the older start is written down as lost: {_rows(state)[-2]['why']}")


def test_nothing_to_finish_costs_nothing(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    called = []
    assert TrainingRunner(state, store=None).finish_lost(
        "gate_compliance", MODEL, lambda *a, **k: called.append(1)) == {}
    assert called == []
    print("\n  [OK] no stopped round: no check is run")


def test_a_start_that_saved_nothing_is_written_down_as_lost(tmp_path):
    state = tmp_path / "state"
    _stopped_round(state)
    for adapter in (state / "checkpoints" / MODEL).iterdir():
        adapter.rmdir()
    assert LostRounds(state).next_to_finish("gate_compliance") is None
    lost = [row for row in _rows(state) if row["event"] == "lost"]
    assert len(lost) == 2 and all("saved an adapter" in row["why"] for row in lost)
    print("\n  [OK] two starts that saved nothing: both written down as lost, none dropped")


def test_the_check_child_keeps_its_own_card(tmp_path, monkeypatch):
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setattr(cc, "run_here", lambda s, m, a: {"pass_rate": 0.5, "passed_tasks": 1})
    cc.main([str(state), MODEL, "/c/adapter-1"])
    kept = cc.kept_path(state, MODEL, "/c/adapter-1")
    assert json.loads(kept.read_text())["pass_rate"] == 0.5

    def no_second_check(*args):
        raise AssertionError("checked twice")
    monkeypatch.setattr(cc.CandidateCheck, "_child", no_second_check)
    assert cc.CandidateCheck(state).measured(MODEL, "/c/adapter-1")["pass_rate"] == 0.5
    print("\n  [OK] the child wrote its card itself; reading it back runs no second check")


def test_a_failed_check_is_kept_but_never_read_as_a_score(tmp_path, monkeypatch):
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setattr(cc, "run_here", lambda s, m, a: {"status": "error", "reason": "held-out broke"})
    cc.main([str(state), MODEL, "/c/adapter-2"])
    kept = cc.kept_path(state, MODEL, "/c/adapter-2")
    assert not kept.is_file()
    assert "held-out broke" in kept.with_suffix(".failed.json").read_text()
    print("\n  [OK] a failed check says why on disk, and the next ask checks again")
