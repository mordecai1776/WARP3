# WARP3/warp2/sweep/tests/test_the_judging_turn_names_where_its_time_went.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/tests/test_the_judging_turn_names_where_its_time_went.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/sweep/kg_sweep.py (by_models, PartClock).
#  Description:
#    BUILD_LOG 3057. Measured 2026-12-18: the KG judging took 1,542 s to judge one concept; the panel was 617 s
#    of it and the other 925 s had no name. The turn now says its seconds part by part - choosing the batch, the
#    batch outside the panel, the panel, saving what was seen, the three upkeep jobs - and what is left unnamed.
#  User intention (Andrew, 2026-12-02 09:43): "Then speed it up." (measure first, then speed up)
# ============================================================================
"""The KG judging turn names where its time went."""
from __future__ import annotations

import time

from warp2.sweep import kg_sweep
from warp2.sweep.tests.test_the_judging_keeps_up import _Panel, _Store


# Intention: the panel stood in for and the three upkeep jobs made slow on purpose, so their seconds can be seen.
def _slow_upkeep(monkeypatch):
    monkeypatch.setattr("warp2.make.judges.Judges", _Panel)
    monkeypatch.setattr("warp2.store.calibration.reckon", lambda *a, **k: time.sleep(0.05) or {"reckoned": 0})
    monkeypatch.setattr("warp2.store.sureness.grade_what_is_judged", lambda *a, **k: {"graded": 0})
    monkeypatch.setattr("warp2.store.sureness.measure_again", lambda *a, **k: {"restated": 0})
    monkeypatch.setattr("warp2.sweep.kg_sweep._keep_the_readings", lambda store, batch, verdict: len(batch))


# Intention: a judged turn carries every part's seconds, the slow part shows its own time, and the parts add up.
def test_a_judged_turn_names_each_parts_seconds(tmp_path, monkeypatch):
    _slow_upkeep(monkeypatch)
    said = kg_sweep.by_models(tmp_path, _Store(20), object(), object(), room=0)
    parts = said["part_seconds"]
    for name in ("pick", "batch_outside_panel", "panel", "seen_save", "reckon", "grade", "remeasure", "unnamed"):
        assert name in parts
    assert parts["reckon"] >= 0.04
    assert sum(parts.values()) <= said["seconds"] + 0.2


# Intention: a turn with nothing to judge still says where its time went.
def test_a_turn_with_nothing_to_judge_still_names_its_seconds(tmp_path, monkeypatch):
    _slow_upkeep(monkeypatch)
    kg_sweep.by_models(tmp_path, _Store(3), object(), object(), room=0)
    said = kg_sweep.by_models(tmp_path, _Store(3), object(), object(), room=0)
    assert said["did"] == "nothing" and said["part_seconds"]["reckon"] >= 0.04


# Intention: a part timed twice keeps the sum of both, and a part that fails still has its seconds kept.
def test_the_clock_adds_up_repeats_and_keeps_a_failed_parts_time():
    clock = kg_sweep.PartClock()
    began = time.monotonic()
    for _ in range(2):
        with clock.timing("pick"):
            time.sleep(0.02)
    try:
        with clock.timing("grade"):
            raise ValueError("a part that fails")
    except ValueError:
        pass
    got = clock.seconds(began, 0.0)
    assert got["pick"] >= 0.035 and "grade" in got and got["panel"] == 0.0
