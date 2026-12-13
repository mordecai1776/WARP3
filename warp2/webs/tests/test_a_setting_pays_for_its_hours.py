# WARP3/warp2/webs/tests/test_a_setting_pays_for_its_hours.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_setting_pays_for_its_hours.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/{settings,setting_costs,home}.py.
#  Description:
#    A webs setting value whose turns ran for hours is drawn far less than
#    one whose turns were quick, and a turn a restart cut is still counted -
#    as a lower bound, named as cut - so a cut never teaches that a slow
#    value is cheap. A finished turn is counted from its part note's end.
#  User intention (Andrew, 2026-09-24): "settings that can be set and learn
#    from actions"; temperatures, not bars (2026-10-24). Muse 3716 / BUILD_LOG 2918; Muse 3719 / BUILD_LOG 2919;
#    Muse 3721 / BUILD_LOG 2920 (the supervisor's outside bound, its source named).
#    Muse 3725 / BUILD_LOG 2923 (how long the writes have stayed flat, look after look).
# ============================================================================
from __future__ import annotations

import json
import os
import random


def _write(state, name, data):
    """Intention: put a small json file in state/webs."""
    from warp2.webs.home import folder
    path = folder(state) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_an_hours_long_value_is_seldom_drawn(tmp_path):
    """Intention: with equal usefulness, the vigilance whose turns took hours loses the draw almost always."""
    from warp2.webs import setting_costs, settings
    state = tmp_path / "state"
    _write(state, "settings.json", {"vigilance": {v: [50.0, 2.0] for v in
                                                  ("0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9")}})
    for v in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        for _ in range(5):
            setting_costs.add(state, {"vigilance": v}, 1500.0, cut=False)
    setting_costs.add(state, {"vigilance": 0.9}, 19325.0, cut=False)
    drawn = [settings.choose(state, random.Random(seed))["vigilance"] for seed in range(200)]
    assert drawn.count(0.9) <= 2


def test_a_cut_turn_is_counted_as_a_lower_bound(tmp_path):
    """Intention: a turn with no end on its part note is counted as cut, up to its last sign of life."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    setting_costs.begin(state, {"vigilance": 0.3}, started=1000.0)
    note = _write(state, "part_now.json", {"part": "meaning", "finished": False})
    os.utime(note, (8200.0, 8200.0))
    got = setting_costs.settle(state, now=99999.0)
    assert (got["seconds"], got["cut"], got["alive_from"]) == (7200.0, True, "part_now.json")
    record = json.loads((state / "webs" / "setting_seconds.json").read_text())
    assert record["values"]["vigilance"]["0.3"]["cut"] == [7200.0, 1]
    assert setting_costs.settle(state) is None


def test_a_finished_turn_is_counted_from_its_end(tmp_path):
    """Intention: a turn whose part note says it ended is counted whole, from start to that end."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    setting_costs.begin(state, {"vigilance": 0.7}, started=0.0)
    _write(state, "part_now.json", {"part": "", "finished": True, "ended": "1970-01-01T01:00:00+00:00"})
    got = setting_costs.settle(state)
    assert (got["seconds"], got["cut"], got["note_by"]) == (3600.0, False, "runner")


def test_the_receipts_seed_the_record_once(tmp_path):
    """Intention: finished turns on the old receipts are counted once, not again on a second seed."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    journal = tmp_path / "continuous.jsonl"
    line = {"verb": "assemble_webs", "value": {"settings": {"vigilance": 0.9}, "seconds": {"meaning": 100, "a": 20}}}
    journal.write_text(json.dumps(line) + "\n" + json.dumps(line) + "\n", encoding="utf-8")
    assert setting_costs.seed_from_receipts(state, journal) == 2
    assert setting_costs.seed_from_receipts(state, journal) == 0
    record = json.loads((state / "webs" / "setting_seconds.json").read_text())
    assert record["values"]["vigilance"]["0.9"]["finished"] == [240.0, 2]


def test_a_growing_write_journal_keeps_a_cut_turn_alive(tmp_path):
    """Intention: in the long meaning part the step notes stay still for hours while the webs write journal grows;
    a cut turn is counted up to the journal's last change, not the stale note's (BUILD_LOG 2919)."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    setting_costs.begin(state, {"vigilance": 0.3}, started=1000.0)
    note = _write(state, "part_now.json", {"part": "meaning", "finished": False})
    os.utime(note, (2000.0, 2000.0))
    journal = _write(state, "webs.sqlite3-journal", {})
    os.utime(journal, (22000.0, 22000.0))
    got = setting_costs.settle(state, now=99999.0)
    assert (got["seconds"], got["cut"], got["alive_from"]) == (21000.0, True, "webs.sqlite3-journal")


def test_a_hand_note_is_filed_as_hand_and_the_graph_size_beside_it(tmp_path):
    """Intention: an open note written by hand after the turn began (no "by") is filed as hand, never read as the
    runner's own; the webs file size is filed beside the seconds (Muse 3719)."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    _write(state, "setting_seconds_open.json", {"tried": {"vigilance": 0.3}, "started": 0.0, "closed": False})
    (state / "webs" / "webs.sqlite3").write_bytes(b"x" * 1234)
    _write(state, "part_now.json", {"finished": True, "ended": "1970-01-01T01:00:00+00:00"})
    setting_costs.settle(state)
    turn = json.loads((state / "webs" / "setting_seconds.json").read_text())["turns"][-1]
    assert (turn["note_by"], turn["graph_bytes"], turn["cut"]) == ("hand", 1234, False)


def test_a_cut_turn_stays_out_of_the_usual_length(tmp_path):
    """Intention: short cut turns (lower bounds) do not shrink the scale and make finished turns look dear."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    for _ in range(5):
        setting_costs.add(state, {"vigilance": 0.3}, 3000.0, cut=False)
    for _ in range(10):
        setting_costs.add(state, {"vigilance": 0.5}, 60.0, cut=True)
    assert setting_costs.price(state)["vigilance"]["0.3"] == 1.0


def test_a_rolled_back_journal_leaves_the_supervisor_s_bound(tmp_path):
    """Intention: a restart rolls the write journal back and deletes it; the supervisor's own side note still holds
    the turn open at its last look, so the cut is counted to there, with the source named apart from the writer's
    signs of life (Muse 3721, BUILD_LOG 2920)."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    setting_costs.begin(state, {"vigilance": 0.3}, started=1000.0)
    note = _write(state, "part_now.json", {"part": "meaning", "finished": False})
    os.utime(note, (2000.0, 2000.0))
    setting_costs.supervisor_saw(state, {"verb": "assemble_webs", "since": 1000.0}, now=20000.0)
    setting_costs.supervisor_saw(state, {"verb": "assemble_webs", "since": 1000.0}, now=20060.0)
    got = setting_costs.settle(state, now=99999.0)
    assert (got["seconds"], got["cut"], got["bound_from"], got["alive_from"]) == \
        (19060.0, True, "supervisor", "part_now.json")
    assert (got["supervisor_running_seconds"], got["supervisor_gap_since_last_look"]) == (19060.0, 60.0)


def test_the_supervisor_s_note_of_another_turn_is_no_bound(tmp_path):
    """Intention: a side note left from an older webs step never stretches this turn; the writer's sign stands."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    setting_costs.supervisor_saw(state, {"verb": "assemble_webs", "since": 10.0}, now=900000.0)
    setting_costs.begin(state, {"vigilance": 0.3}, started=50000.0)
    note = _write(state, "part_now.json", {"part": "meaning", "finished": False})
    os.utime(note, (51000.0, 51000.0))
    got = setting_costs.settle(state, now=99999.0)
    assert (got["seconds"], got["bound_from"]) == (1000.0, "writer: part_now.json")
    assert "supervisor_seen_at" not in got


def test_the_supervisor_copies_a_webs_step_to_its_own_note(tmp_path, monkeypatch):
    """Intention: each supervisor look at a webs step in flight writes the webs' side note; another step writes none."""
    from types import SimpleNamespace
    from warp2.control import overdue, supervisor, work_done
    from warp2.webs.home import folder
    state = tmp_path / "state"
    step = {"verb": "assemble_webs", "since": 1000.0, "running_seconds": 500.0}
    monkeypatch.setattr(overdue, "step_in_flight", lambda s: dict(step))
    monkeypatch.setattr(work_done, "StepWork", lambda *a, **k: SimpleNamespace(look=lambda *a, **k: {}))
    watch = supervisor.RunnerSupervisor(clock=lambda: 1500.0)
    watch._look_at_the_step(SimpleNamespace(state=state, dir=tmp_path), [], 1500.0)
    seen = json.loads((folder(state) / "setting_seconds_supervisor.json").read_text())
    assert (seen["since"], seen["seen_at"], seen["running_seconds"]) == (1000.0, 1500.0, 500.0)
    (folder(state) / "setting_seconds_supervisor.json").unlink()
    step["verb"] = "learn_pictures"
    watch._look_at_the_step(SimpleNamespace(state=state, dir=tmp_path), [], 1600.0)
    assert not (folder(state) / "setting_seconds_supervisor.json").exists()


def test_the_side_note_carries_the_turn_s_own_mark(tmp_path):
    """Intention: the supervisor's side note names the turn by the runner's own pid and start, and a cut record
    carries them, so whose bound it was needs no join of other reads (Muse 3723, BUILD_LOG 2921)."""
    from warp2.webs import setting_costs
    state = tmp_path / "state"
    setting_costs.begin(state, {"vigilance": 0.3}, started=1000.0)
    lane = state / "lanes" / "continuous.now.json"
    lane.parent.mkdir(parents=True, exist_ok=True)
    lane.write_text(json.dumps({"doing": "assemble_webs", "pid": 4242, "since": 1000.2}), encoding="utf-8")
    setting_costs.supervisor_saw(state, {"verb": "assemble_webs", "since": 1000.0}, now=5000.0)
    got = setting_costs.settle(state, now=99999.0)
    assert (got["supervisor_turn_pid"], got["supervisor_turn_since"]) == (4242, 1000.2)



def test_the_side_note_counts_how_long_the_writes_have_stayed_flat(tmp_path):
    """Intention: each look files the webs file's own time and the journal's size; while neither moves the flat
    clock keeps its first look and counts the looks; one move starts it again; a cut record carries it
    (Muse 3725, BUILD_LOG 2923)."""
    from warp2.webs import setting_costs
    from warp2.webs.home import folder
    state = tmp_path / "state"
    setting_costs.begin(state, {"vigilance": 0.3}, started=1000.0)
    db = _write(state, "webs.sqlite3", {"x": 1})
    journal = _write(state, "webs.sqlite3-journal", {"j": 1})
    os.utime(db, (3000.0, 3000.0))
    os.utime(journal, (3000.0, 3000.0))
    step = {"verb": "assemble_webs", "since": 1000.0}
    for now in (4000.0, 4300.0, 4600.0):
        setting_costs.supervisor_saw(state, step, now=now)
    seen = json.loads((folder(state) / "setting_seconds_supervisor.json").read_text(encoding="utf-8"))
    assert (seen["db_modified"], seen["journal_modified"]) == (3000.0, 3000.0)
    assert seen["journal_bytes"] == os.path.getsize(journal)
    assert (seen["write_flat_since"], seen["write_flat_looks"]) == (4000.0, 3)
    os.utime(db, (4650.0, 4650.0))
    setting_costs.supervisor_saw(state, step, now=4700.0)
    seen = json.loads((folder(state) / "setting_seconds_supervisor.json").read_text(encoding="utf-8"))
    assert (seen["write_flat_since"], seen["write_flat_looks"]) == (4700.0, 1)
    got = setting_costs.settle(state, now=99999.0)
    assert (got["supervisor_db_modified"], got["supervisor_write_flat_since"]) == (4650.0, 4700.0)
