# WARP2/warp2/work/side/tests/test_a_repair_counts_when_the_step_passes.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_repair_counts_when_the_step_passes.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,self_repair,
#              step}.py, warp2/work/cadence.py, warp2/work/queue.py (finish).
#  Description:
#    Fix 7.8 (Muse/Claude review, 2026-10-15). A repair of a broken side step
#    counts as done only when that step next runs and passes. Accepting the
#    revise work closed it as done whatever the step did after — a self-repair
#    loop marking its own homework. If the step breaks again in the same file,
#    the repair is opened again, saying why.
#    Open item b (2026-10-17): "passed"/"failed" became a temperature
#    (warp2/work/side/repair_temperature.py); these two keep the same cases
#    and read "measured", the temperature and the queue's state.
#  User intention (Andrew, 2026-10-15): "this is the exact reason why I
#    started this part" — the system's own success signals must be real.
# ============================================================================
from __future__ import annotations

import json

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns

ITEM = "work:revise:pkg/broken.py"
BROKEN = "def boom():\n    raise RuntimeError('found at least two devices, cuda:0 and cpu')\n"
FIXED = "def boom():\n    return {'fixed': True}\n"


def _tree(tmp_path):
    """Intention: the smallest tree a Loop will run on, with a file that breaks."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n", encoding="utf-8")
    (root / "pkg" / "broken.py").write_text(BROKEN, encoding="utf-8")
    return root


class _Calls(Step):
    """Intention: a side step whose body calls into pkg/broken.py, read fresh each turn."""
    verb, target, produced = "side_calls", "practice:calls", ("practice:calls",)

    def body(self) -> dict:
        """Intention: load the file as it is now and call it."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("broken_now", self.shared.root / "pkg" / "broken.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.boom()


def _value(machine, attr: str) -> str:
    """Intention: the repair item's latest value for one attribute, "" when it has none."""
    rows = machine.store.current(subject=ITEM, attr=attr)
    return str(rows[-1]["value"]) if rows else ""


def _broken_then_closed(tmp_path, monkeypatch):
    """Intention: the step breaks, its repair is offered and then closed as accepted work."""
    monkeypatch.setattr(turns_mod, "ORDER", (_Calls,))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="repair")
    side = SideTurns(machine, score=200)
    side.take(Cadence(share=1.0), occurrence="1")
    assert _value(machine, "repairs_step") == "side_calls"
    machine.queue.finish(ITEM, worked=True)
    return machine, side


def test_a_repair_is_proven_when_the_step_then_passes(tmp_path, monkeypatch):
    """Intention: the fix held — the step ran to the end — so the repair is proven."""
    machine, side = _broken_then_closed(tmp_path, monkeypatch)
    try:
        assert _value(machine, "repair_proven") == "pending"
        (machine.root / "pkg" / "broken.py").write_text(FIXED, encoding="utf-8")
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        side.take(cadence, occurrence="2")
        assert _value(machine, "repair_proven") == "measured"
        assert _value(machine, "state") == "done"
        reading = json.loads(machine.store.current(subject=ITEM, attr="repair_temperature")[-1]["value"])
        assert reading["turns"] == 1 and reading["temperature"] > 0.5
    finally:
        machine.close()


def test_a_repair_that_did_not_hold_is_opened_again(tmp_path, monkeypatch):
    """Intention: the step broke again in the same file — the repair was not done, whatever closed it."""
    machine, side = _broken_then_closed(tmp_path, monkeypatch)
    try:
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        side.take(cadence, occurrence="2")
        assert _value(machine, "repair_proven") == "pending"
        assert _value(machine, "state") == "open"
        assert "still breaks" in _value(machine, "retry_reason")
    finally:
        machine.close()
