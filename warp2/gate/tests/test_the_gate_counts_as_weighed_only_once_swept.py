# WARP3/warp2/gate/tests/test_the_gate_counts_as_weighed_only_once_swept.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/gate/tests/test_the_gate_counts_as_weighed_only_once_swept.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/gate/candles.py (GateCandles.measure_once, mark_start).
#  Description:
#    BUILD_LOG 3000. The candle file used to be written BEFORE the debt sweep,
#    so a sweep cut off by a restart was never run again for that gate: its
#    debts were left unstated and nothing said so. Now "weighed" means the
#    weighing and its sweep both finished; a cut-off run is run again, and
#    the cut-off starts are counted on the report.
#  User intention (Andrew, 2026-09-23): a new gate is new rules, and every
#    file made before it is grandfathered "with a system to update things
#    like that" — the debts must be stated, not dropped.
# ============================================================================
from __future__ import annotations

import json

import pytest

from warp2.gate.candles import GateCandles


class Rows:
    """Intention: an empty yardstick, so weighing is quick and certain."""

    # Intention: no rows, so weighing ends at once.
    def rows(self) -> list:
        return []


class NoMend:
    """Intention: a door that mends nothing."""

    # Intention: mend nothing and say nothing.
    def mend(self, *args, **kwargs):
        return None


class CutOff(Exception):
    """Intention: stands for a restart landing in the middle of the sweep."""


def _candles(tmp_path) -> GateCandles:
    """Intention: a gate of one file, weighed against empty yardsticks."""
    (tmp_path / "warp2" / "gate").mkdir(parents=True, exist_ok=True)
    (tmp_path / "warp2" / "gate" / "checks.py").write_text("# one\n", encoding="utf-8")
    return GateCandles(tmp_path, tmp_path / "state", good=Rows(), crowd=Rows(), mend=NoMend())


# Intention: stand in for a sweep that is cut off partway.
def _cut(_report):
    raise CutOff()


def test_a_sweep_cut_off_is_run_again_not_skipped(tmp_path):
    """Intention: a cut-off sweep leaves no "weighed" mark, so the next start weighs and sweeps again."""
    candles = _candles(tmp_path)
    with pytest.raises(CutOff):
        candles.measure_once(after=_cut)
    assert not candles.kept().is_file()
    report = candles.measure_once(after=lambda r: {"owed": 3, "stated": 3, "ended": 0})
    assert report["fresh"] is True
    assert report["after"] == {"owed": 3, "stated": 3, "ended": 0}


def test_the_cut_off_starts_are_counted_on_the_report(tmp_path):
    """Intention: a gate that keeps being cut off says how many times, never goes quiet."""
    candles = _candles(tmp_path)
    for _ in range(2):
        with pytest.raises(CutOff):
            candles.measure_once(after=_cut)
    report = candles.measure_once(after=lambda r: {})
    assert report["cut_off_before"] == 2
    kept = json.loads(candles.kept().read_text(encoding="utf-8"))
    assert kept["cut_off_before"] == 2


def test_a_finished_weighing_is_read_back_with_its_sweep(tmp_path):
    """Intention: once finished, the same gate is not weighed or swept again, and the sweep's answer is kept."""
    candles = _candles(tmp_path)
    calls = []
    candles.measure_once(after=lambda r: calls.append(1) or {"owed": 1, "stated": 1, "ended": 0})
    again = candles.measure_once(after=lambda r: calls.append(1) or {})
    assert again["fresh"] is False and calls == [1]
    assert again["after"] == {"owed": 1, "stated": 1, "ended": 0}
    assert again["cut_off_before"] == 0
