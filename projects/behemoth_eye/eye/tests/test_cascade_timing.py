# Pathway: Eye / cascade timing tests. Used by pytest and CHECK_FIXES.bat.
# Uses: CascadeTiming and a deterministic clock; no training or live state.
# Intention: long and failed phases remain measurable without changing outcomes.
"""Phase receipts distinguish returned work from a still-running call."""
import pytest
from projects.behemoth_eye.eye.cascade_timing import CascadeTiming


def test_long_call_is_visible_and_not_counted_twice():
    """An in-progress call becomes one completed call, retaining its cascade identity."""
    now = [10.0]
    timing = CascadeTiming(clock=lambda: now[0])
    with timing.measure("tag_read"):
        now[0] = 14.0
        during = timing.snapshot()
        assert during["completed_seconds"] == {} and during["calls"] == {}
        assert during["current_phase"] == "tag_read" and during["current_elapsed_seconds"] == 4.0
    after = timing.snapshot()
    assert after["cascade_id"] == during["cascade_id"]
    assert after["completed_seconds"] == {"tag_read": 4.0} and after["calls"] == {"tag_read": 1}
    assert after["current_phase"] is None and after["current_elapsed_seconds"] == 0.0
    after["completed_seconds"]["tag_read"] = -1
    assert timing.snapshot()["completed_seconds"]["tag_read"] == 4.0


def test_failed_call_keeps_exception_and_records_elapsed_time():
    """A diagnostic must not convert a failed read into a success."""
    now = [1.0]
    timing = CascadeTiming(clock=lambda: now[0])
    error = ValueError("read failed")
    with pytest.raises(ValueError) as raised:
        with timing.measure("pair_strength"):
            now[0] = 3.0
            raise error
    assert raised.value is error
    assert timing.snapshot()["completed_seconds"] == {"pair_strength": 2.0}
    assert timing.snapshot()["current_phase"] is None


def test_cascades_and_phases_keep_independent_totals():
    """Repeated calls accumulate, without leaking into another cascade or phase."""
    now = [0.0]
    timing, other = CascadeTiming(clock=lambda: now[0]), CascadeTiming()
    for name, elapsed in (("pair_strength", 2), ("tag_read", 7), ("pair_strength", 3)):
        with timing.measure(name):
            now[0] += elapsed
    assert timing.snapshot()["completed_seconds"] == {"pair_strength": 5.0, "tag_read": 7.0}
    assert timing.snapshot()["calls"] == {"pair_strength": 2, "tag_read": 1}
    assert other.snapshot()["completed_seconds"] == {}
    assert other.cascade_id != timing.cascade_id


def test_completed_eye_observation_publishes_the_same_cascade_receipt():
    """Exercise the real now-payload expression without constructing or training an Eye."""
    import ast
    from pathlib import Path
    from types import SimpleNamespace
    source = ast.parse((Path(__file__).parents[1] / "eye.py").read_text(encoding="utf-8"))
    payload = next(node for node in ast.walk(source) if isinstance(node, ast.Dict)
                   and any(isinstance(key, ast.Constant) and key.value == "cascade_timing"
                           for key in node.keys))
    field = next(value for key, value in zip(payload.keys, payload.values)
                 if isinstance(key, ast.Constant) and key.value == "cascade_timing")
    timing = CascadeTiming(clock=lambda: 1.0)
    with timing.measure("tag_read"):
        pass
    expression = ast.fix_missing_locations(ast.Expression(body=field))
    result = eval(compile(expression, "eye.py completed observation", "eval"),
                  {"run": SimpleNamespace(timing=timing)})
    assert result == timing.snapshot()
    assert result["calls"] == {"tag_read": 1} and result["current_phase"] is None
    assert eval(compile(expression, "old cascade has no timing", "eval"),
                {"run": SimpleNamespace()}) is None
