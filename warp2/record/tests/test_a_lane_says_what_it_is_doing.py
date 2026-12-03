# WARP3/warp2/record/tests/test_a_lane_says_what_it_is_doing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_lane_says_what_it_is_doing.py
#  Used by   : pytest.
#  Uses      : warp2/record/pathway.py (Pathway.act), warp2/record/doing_now.py (read_now), warp2/record/stop.py,
#              warp2/record/stamp.py.
#  Description:
#    While a step runs, the lane's 'now' file names it and when it started; after it ends, the file names the
#    step that ended, how it ended and how long it took - no watcher, window or model needed to read it.
#  User intention (Andrew, 2026-11-21 18:24): "do it all" - first, "Each lane says what step it's in".
# ============================================================================
from __future__ import annotations

from warp2.record import stop as stop_mod
from warp2.record.doing_now import read_now
from warp2.record.pathway import Pathway
from warp2.record.stamp import Stamps


def test_a_step_is_named_while_it_runs_and_its_end_is_said_after(tmp_path, monkeypatch):
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    state = tmp_path / "state"
    pathway = Pathway(tmp_path, state, "web", stamps=Stamps(tmp_path, run_id="web", clauses="c", model="m"))
    seen_inside = {}

    def body():
        seen_inside.update(read_now(state, "web") or {})
        return "read"

    result = pathway.act("read_the_frontier", body, target="research:needs", isolate=False)
    assert result["outcome"] == "ok"
    assert seen_inside["doing"] == "read_the_frontier" and seen_inside["target"] == "research:needs"
    after = read_now(state, "web")
    assert after["doing"] is None and after["last"] == "read_the_frontier" and after["outcome"] == "ok"
    assert after["seconds"] >= 0 and after["for_seconds"] >= 0
    assert read_now(state, "continuous") is None
