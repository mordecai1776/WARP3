# WARP2/warp2/work/side/tests/test_failures_and_self_repair.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_failures_and_self_repair.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/{failures,self_repair,step,turns}.py,
#              warp2/work/cadence.py, warp2/work/loop.py (Loop).
#  Description:
#    A side step that keeps failing is spaced out by its streak, the streak
#    survives a restart because it is read from the receipts lane, one success
#    ends it, and a failure offers the file it broke in as revise work.
#  User intention (Andrew, 2026-09-23):
#    "fix why it didnt restart itself and try to correct its own problem."
# ============================================================================
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone

from warp2.record.deadline import Deadlines
from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.failures import StepFailures, lines_backwards
from warp2.work.side.self_repair import SelfRepair
from warp2.work.side.step import Step, where_it_broke
from warp2.work.side.turns import SideTurns


def _ts(minutes_ago: float) -> str:
    """Intention: a lane time, some minutes back."""
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def _lane(path, rows) -> None:
    """Intention: a receipts lane holding exactly these rows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _try(key, verb, began, ended, outcome="incomplete"):
    """Intention: one try — its intent and how it settled."""
    return [{"kind": "intent", "key": key, "verb": verb, "ts": _ts(began)},
            {"kind": "receipt", "key": key, "verb": verb, "outcome": outcome, "ts": _ts(ended)}]


def test_lines_come_back_last_first_across_blocks(tmp_path):
    """Intention: the lane is read from the end; a small block proves the seams join."""
    path = tmp_path / "lane.jsonl"
    path.write_text("".join(f"line {n}\n" for n in range(50)), encoding="utf-8")
    got = [raw.decode() for raw in lines_backwards(path, block=7)]
    assert got == [f"line {n}" for n in reversed(range(50))]


def test_the_streak_counts_back_to_the_last_success(tmp_path):
    """Intention: an old success ends the streak; everything after it counts."""
    lane = tmp_path / "receipts.jsonl"
    _lane(lane, _try("a", "chat", 100, 99, "ok") + _try("b", "chat", 60, 40) + _try("c", "chat", 30, 10))
    seen = StepFailures(lane, ["chat"])
    assert seen.tries["chat"] == 2
    assert seen.hold("chat") == 3.0
    assert 1150 < seen.last_took("chat") < 1250
    assert 1750 < seen.since_began("chat", time.time()) < 1850


def test_a_kill_weighs_more_than_an_error(tmp_path):
    """Intention: a try that took the process down cost the whole sitting."""
    lane = tmp_path / "receipts.jsonl"
    _lane(lane, _try("b", "chat", 60, 40) + [
        {"kind": "intent", "key": "k", "verb": "chat", "ts": _ts(30)},
        {"kind": "abandoned", "key": "k", "verb": "chat", "ts": _ts(5)}])
    seen = StepFailures(lane, ["chat"])
    assert seen.weight["chat"] == 3.0
    # The try that ended on its own says what a try costs, not the kill's gap.
    assert 1150 < seen.last_took("chat") < 1250


def test_a_healthy_step_is_untouched(tmp_path):
    """Intention: no streak, no change — the old rules exactly."""
    lane = tmp_path / "receipts.jsonl"
    _lane(lane, _try("a", "chat", 10, 9, "ok"))
    seen = StepFailures(lane, ["chat", "never"])
    assert seen.hold("chat") == 1.0 and seen.hold("never") == 1.0
    pace = Cadence(Deadlines(tmp_path / "d.json"), share=0.5)
    pace.minds(seen)
    assert pace.due("chat") and pace.due("never")


def test_a_failing_step_is_not_free_after_a_restart(tmp_path):
    """THE DEFECT, 2026-09-23. A fresh sitting made a failing step's first
    turn free, so every restart walked straight back into it."""
    lane = tmp_path / "receipts.jsonl"
    _lane(lane, _try("b", "chat", 30, 10))            # took 20 min, began 30 min ago
    pace = Cadence(Deadlines(tmp_path / "d.json"), share=0.5)
    pace.minds(StepFailures(lane, ["chat"]))
    assert pace.due("chat") is False                  # 1200 / 0.5 * 2 = 80 min
    assert 4700 < pace.wait("chat") < 4900


def test_one_success_ends_the_streak(tmp_path):
    """Intention: nothing is held down for good."""
    lane = tmp_path / "receipts.jsonl"
    _lane(lane, _try("b", "chat", 30, 10) + _try("c", "chat", 9, 8))
    seen = StepFailures(lane, ["chat"])
    assert seen.hold("chat") == 3.0
    seen.worked("chat")
    assert seen.hold("chat") == 1.0


def test_where_it_broke_is_the_deepest_file_in_the_tree(tmp_path):
    """Intention: the file to fix, not the step that called down into it."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    deep = root / "pkg" / "deep.py"
    deep.write_text("def boom():\n    raise RuntimeError('two devices')\n", encoding="utf-8")
    namespace: dict = {}
    exec(compile(deep.read_text(encoding="utf-8"), str(deep), "exec"), namespace)
    try:
        namespace["boom"]()
    except RuntimeError as exc:
        found = where_it_broke(exc, root)
    assert found == {"path": "pkg/deep.py", "line": 2, "function": "boom"}


def test_the_rank_rises_smoothly_and_never_reaches_one():
    """Intention: a person's request always outranks a self-repair."""
    ranks = [SelfRepair.rank(w) for w in (1, 3, 9, 1000)]
    assert ranks == sorted(ranks) and ranks[0] == 0.5 and ranks[-1] < 1.0


def _tree(tmp_path):
    """Intention: the smallest tree a Loop will run on, with a file that breaks."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")
    (root / "pkg" / "broken.py").write_text(
        "def boom():\n    raise RuntimeError('found at least two devices, cuda:0 and cpu')\n",
        encoding="utf-8")
    return root


class _Breaks(Step):
    """Intention: a side step whose body breaks inside a file of the tree."""
    verb, target, produced = "side_breaks", "practice:breaks", ("practice:breaks",)

    def body(self) -> dict:
        """Intention: call down into the broken file."""
        import importlib.util
        path = self.shared.root / "pkg" / "broken.py"
        spec = importlib.util.spec_from_file_location("broken_for_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.boom()


def test_a_failure_becomes_revise_work_for_the_file_it_broke_in(tmp_path, monkeypatch):
    """Intention: the machine puts fixing its own problem on its own list."""
    monkeypatch.setattr(turns_mod, "ORDER", (_Breaks,))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="breaks")
    try:
        side = SideTurns(machine, score=200)
        cadence = Cadence(share=1.0)
        done = side.take(cadence, occurrence="1")
        assert done["outcome"] != "ok"
        assert done["repair"]["offered"] is True, done["repair"]
        assert done["repair"]["item"] == "work:revise:pkg/broken.py"
        assert side.failures.hold("side_breaks") == 2.0
        opened = [i["item"] for i in machine.queue.open_items()]
        assert "work:revise:pkg/broken.py" in opened
    finally:
        machine.close()
