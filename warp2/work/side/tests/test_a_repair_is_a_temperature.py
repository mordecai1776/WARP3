# WARP3/warp2/work/side/tests/test_a_repair_is_a_temperature.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_repair_is_a_temperature.py
#  Used by   : pytest (and the plain runner on the Linux VM).
#  Uses      : warp2/work/side/repair_temperature.py (RepairTemperature),
#              warp2/work/loop.py (Loop), warp2/work/side/{turns,self_repair,
#              step}.py, warp2/work/cadence.py, warp2/work/queue.py (finish).
#  Description:
#    Open item b (2026-10-17). A repair is read as a temperature, not passed
#    by the next "ok": an "ok" that stepped past an error is colder than a
#    clean one, a colder repair offered again is ranked higher, and an "ok"
#    that stepped past an error IN THE REPAIRED FILE offers the repair again.
#    Fails on the old code (no repair_temperature module; the 7.8 check
#    called the try/except "passed").
#  User intention (Andrew, 2026-10-16, approved direction packet): no solid
#    bars, only adaptive temperatures; reality and history are the judges.
# ============================================================================
from __future__ import annotations

import json

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.repair_temperature import RepairTemperature
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns

ITEM = "work:revise:pkg/broken.py"
BROKEN = "def boom():\n    raise RuntimeError('found at least two devices, cuda:0 and cpu')\n"
HIDDEN = ("from warp2.record.swallowed import noted\n"
          "def boom():\n    try:\n        raise RuntimeError('still two devices')\n"
          "    except RuntimeError as exc:\n        noted('pkg/broken.py:boom', exc)\n"
          "    return {'fixed': True}\n")


def test_an_ok_that_stepped_past_is_colder_than_a_clean_one():
    """Intention: the same turns, one with an error stepped past: it reads colder."""
    before = RepairTemperature.before(0.2, 10.0, 0.1)
    clean = RepairTemperature.observe({}, True, 0.2, 10.0, 0, 0.1)
    faked = RepairTemperature.observe({}, True, 0.2, 10.0, 1, 0.1)
    warm = RepairTemperature.reading(before, clean)["temperature"]
    cold = RepairTemperature.reading(before, faked)["temperature"]
    assert cold < warm


def test_the_other_steps_drift_is_taken_out_of_the_gain():
    """Intention: the step rose only as much as everything rose — no warmer than unchanged."""
    before = RepairTemperature.before(0.2, None, 0.1)
    after = RepairTemperature.observe({}, True, 0.3, None, 0, 0.2)
    assert abs(RepairTemperature.reading(before, after)["parts"]["gain"] - 0.5) < 1e-9


def test_a_colder_repair_is_ranked_higher_and_stays_below_one():
    """Intention: ranking pressure, not a switch; a person's request still outranks it."""
    base = 0.5
    assert RepairTemperature.pressed_rank(base, 0.5) == base
    assert RepairTemperature.pressed_rank(base, 0.1) > base > RepairTemperature.pressed_rank(base, 0.9)
    assert RepairTemperature.pressed_rank(0.99, 0.0) < 1.0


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


def _value(machine, attr: str):
    """Intention: the repair item's latest value for one attribute, None when it has none."""
    rows = machine.store.current(subject=ITEM, attr=attr)
    return rows[-1]["value"] if rows else None


def test_an_ok_that_hid_an_error_in_the_repaired_file_is_offered_again(tmp_path, monkeypatch):
    """Intention: the fake the 7.8 check missed — the step ends ok, the error caught in the repaired file."""
    monkeypatch.setattr(turns_mod, "ORDER", (_Calls,))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="repair_t")
    try:
        side = SideTurns(machine, score=200)
        side.take(Cadence(share=1.0), occurrence="1")
        machine.queue.finish(ITEM, worked=True)
        assert _value(machine, "state") == "done"
        (machine.root / "pkg" / "broken.py").write_text(HIDDEN, encoding="utf-8")
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        side.take(cadence, occurrence="2")
        reading = machine.store.current(subject=ITEM, attr="repair_temperature")
        first = json.loads(reading[0]["value"])
        assert first["stepped_past"] == 1 and first["parts"]["clean"] < 0.5
        assert _value(machine, "state") == "open"
        assert "stepped past" in str(_value(machine, "retry_reason"))
    finally:
        machine.close()
