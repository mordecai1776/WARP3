# WARP3/warp2/work/tests/test_lanes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_lanes.py
#  Used by   : the test suite.
#  Uses      : warp2/work/lanes.py, warp2/work/loop.py, warp2/work/sources.py,
#              warp2/work/side/turns.py, warp2/work/web_lane.py (WebKeeper),
#              warp2/research/weak_spots.py, warp2/research/wonder.py,
#              warp2/store/store.py.
#  Description:
#    The two lanes: the web lane takes only its own work, the card lane
#    leaves that work to a live web lane and takes it back when the beat goes
#    stale, the keeper starts a lane again with a doubling pause, two real
#    processes writing one store leave it whole, and what the warp is bad at
#    is asked first and ranked highest.
#  User intention (Andrew):
#    2026-09-24: "plan it out first and make sure that it will work and be the
#    best that can be done."
# ============================================================================
from __future__ import annotations

import os
import time

from warp2.work.lanes import Lane


def _tree(tmp_path):
    """Intention: the smallest tree a Loop can stand on."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: hold.\ndef hold(n):\n    return max(1, n)\n",
                                           encoding="utf-8")
    return root


def test_the_web_lane_takes_only_its_own(tmp_path):
    """Intention: research and the web steps, nothing else."""
    web = Lane("web", tmp_path)
    assert web.takes_kind("research") and not web.takes_kind("build")
    assert web.takes_step("refine_datasets") and web.takes_step("read_the_frontier")
    assert not web.takes_step("train_eye") and not web.takes_step("train_eye_blender")


def test_the_card_lane_leaves_web_work_to_a_live_web_lane_and_takes_it_back(tmp_path, monkeypatch):
    """Intention: alive = beat within the silence bound; stale hands the work back."""
    from warp2.record import heartbeat
    monkeypatch.setattr(heartbeat, "SILENT_SECONDS", 5.0)
    card, web = Lane("card", tmp_path), Lane("web", tmp_path)
    assert card.takes_kind("research") and card.takes_step("refine_datasets")
    web.beat.beat()
    assert not card.takes_kind("research") and not card.takes_step("refine_datasets")
    assert card.takes_kind("build") and card.takes_step("train_eye")
    old = time.time() - 60
    os.utime(web.beat.path, (old, old))
    assert card.takes_kind("research") and card.takes_step("read_while_quiet")
    web.beat.beat()
    web.beat.stop()
    assert card.takes_kind("research")


def test_the_loop_asks_its_lane_what_it_can_do(tmp_path):
    """Intention: a web-lane Loop cannot take a build; a card-lane one can."""
    from warp2.work.loop import Loop
    worker = lambda item, sliced: {"said": "", "model": "m"}
    web = Loop(_tree(tmp_path), tmp_path / "state", run_id="web", worker=worker,
               lane=Lane("web", tmp_path / "state"))
    try:
        assert not web.can_do({"kind": "build"}) and web.can_do({"kind": "research"})
    finally:
        web.close()
    card = Loop(_tree(tmp_path / "b"), tmp_path / "b" / "state", run_id="card", worker=worker)
    try:
        assert card.lane.card and card.can_do({"kind": "build"})
    finally:
        card.close()


def test_derive_asks_only_the_detectors_for_the_lanes_kinds(tmp_path):
    """Intention: the web lane does not look for builds or tests; that is the card lane's."""
    from warp2.work import sources
    from warp2.work.loop import Loop
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="derive")
    try:
        said = sources.derive(machine.store, machine.queue, machine.overgraph, projects=machine.projects,
                              needs=machine.needs, wanted=lambda kind: kind == "research")
        assert "unbuilt_areas" in said["skipped"] and "untested_intentions" in said["skipped"]
        assert "unanswered_needs" not in said["skipped"] and said["nothing_to_test"] == []
    finally:
        machine.close()


def test_side_turns_give_a_lane_only_its_own_steps(tmp_path):
    """Intention: the web lane's side turn is the dataset search, never the Eye or Blender."""
    from warp2.work.loop import Loop
    from warp2.work.side import SideTurns
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="side",
                   lane=Lane("web", tmp_path / "state"))
    try:
        side = SideTurns(machine, score=500)
        ran = []
        side._run = lambda step, cadence, occurrence: ran.append(step.verb) or {"outcome": "ok"}

        class _Cadence:
            def minds(self, failures):
                return None

            def due(self, verb):
                return True

        side.take(_Cadence())
        assert ran == ["refine_datasets"]
    finally:
        machine.close()


def test_the_keeper_starts_again_with_a_doubling_pause(tmp_path, monkeypatch):
    """Intention: a lane that ends quickly waits longer each time; never a fixed retry."""
    from warp2.record import heartbeat
    from warp2.work.web_lane import WebKeeper
    monkeypatch.setattr(heartbeat, "SILENT_SECONDS", 100.0)
    keeper = WebKeeper(tmp_path, tmp_path / "state")
    started = []

    class _Ended:
        returncode = 1
        pid = 1

        def poll(self):
            return 1

    def start():
        started.append(time.monotonic())
        keeper.child, keeper.began = _Ended(), time.monotonic()

    keeper.start = start
    keeper.check()
    assert len(started) == 1
    first = keeper.pause
    keeper.check()
    assert keeper.pause == 2 * first and keeper.child is None
    keeper.next_try = 0.0
    keeper.check()
    assert len(started) == 2


def test_two_processes_writing_one_store_leave_it_whole(tmp_path, monkeypatch):
    """Intention: the card lane and the web lane are two writers of one store;
    the cross-process lock must keep every fact and the lane must verify."""
    import subprocess
    import sys
    from pathlib import Path

    from warp2.record.locks import close_handles
    from warp2.store.store import Store, store_home
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    close_handles()
    state = tmp_path / "state"
    tree = str(Path(__file__).resolve().parents[3])
    writer = ("import os, sys\n"
              "os.environ['WARP3_RUNTIME_DIR'] = sys.argv[1]\n"
              "sys.path.insert(0, sys.argv[3])\n"
              "from warp2.store.store import Store, store_home\n"
              "s = Store(store_home(sys.argv[2]), run=sys.argv[4])\n"
              "for i in range(30):\n"
              "    s.assert_fact(f'thing:{sys.argv[4]}{i}', 'has', attr='n', value=str(i))\n"
              "s.close()\n")
    runs = [subprocess.Popen([sys.executable, "-c", writer, str(tmp_path / "runtime"), str(state), tree, who])
            for who in ("card", "web")]
    for run in runs:
        assert run.wait() == 0
    store = Store(store_home(state), run="check")
    try:
        assert len(store.current(attr="n")) == 60
        checked = store.verify()
        assert checked["ok"] and checked["checked"] == 60
    finally:
        store.close()


def test_what_the_warp_is_bad_at_is_asked_first_and_ranked_highest(tmp_path):
    """Intention: a gate rule that refuses often and a task the Eye could not do
    become questions, weakest first, and their research is lifted by the weakness."""
    from warp2.capability.notes import TaskNotes
    from warp2.research.need import Needs
    from warp2.research.weak_spots import WEAKNESS, WeakSpots, boost
    from warp2.research.wonder import Wonder
    from warp2.work.loop import Loop
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="weak")
    try:
        store = machine.store
        store.assert_fact("clause:no_todo_markers", "has", attr="fired", value="3")
        store.assert_fact("clause:no_todo_markers", "has", attr="passed", value="1")
        TaskNotes(tmp_path / "state").add({"task": "image-classification", "shape": "not yet",
                                           "said": "no column is a named class"})
        spots = WeakSpots(store, tmp_path / "state").questions()
        assert [s["about"] for s in spots] == ["task:image-classification", "clause:no_todo_markers"]
        assert abs(spots[1]["weakness"] - 0.75) < 1e-9
        wonder = Wonder(store, Needs(store), machine.queue)
        asked = wonder.weak_spots(WeakSpots(store, tmp_path / "state"), room=5)
        assert len(asked) == 2 and wonder.weak_spots(WeakSpots(store, tmp_path / "state"), room=5) == []
        assert all(store.current(subject=need, attr=WEAKNESS) for need in asked)
        assert max(boost(store, need) for need in asked) == 2.0
    finally:
        machine.close()


def test_the_keeper_ends_a_live_child_that_has_stopped_beating(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 940): a child process that is alive but whose beat is gone past the silence bound is
    ended and started again; one still inside its starting time is left alone."""
    from warp2.record import heartbeat
    from warp2.work.web_lane import WebKeeper
    monkeypatch.setattr(heartbeat, "SILENT_SECONDS", 100.0)
    keeper = WebKeeper(tmp_path, tmp_path / "state")
    ended, started = [], []

    class _Alive:
        returncode = None
        pid = 7

        def poll(self):
            return self.returncode

        def terminate(self):
            ended.append("terminate")
            self.returncode = -15

        def wait(self, timeout=None):
            return self.returncode

    keeper.child, keeper.began = _Alive(), time.monotonic()
    keeper.check()
    assert ended == [], "still inside its starting time: left alone"
    keeper.began = time.monotonic() - 1000.0
    keeper.start = lambda: started.append(1)
    keeper.next_try = 0.0
    keeper.check()
    assert ended == ["terminate"], "ended"
    # Intention (Codex241): the existing retry backoff still applies after ending a silent child.
    assert keeper.child is None and started == []
    assert keeper.next_try > time.monotonic(), "replacement waits for the retry backoff"
    keeper.next_try = time.monotonic() - 1.0
    keeper.check()
    assert started == [1], "then the start-again path"


def test_the_research_reads_come_before_the_side_step_in_a_pass(tmp_path, monkeypatch):
    """Intention (Andrew 2026-11-21 18:24, "do it all" - "Research gets its own turns"): in a pass that closed nothing,
    the research reads run before the side step, so a side step that runs for hours never holds research back."""
    from warp2.work.loop import Loop
    from warp2.work.side import SideTurns
    order = []
    monkeypatch.setattr(SideTurns, "take", lambda self, cadence, occurrence="": order.append("side") or {})
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="web", lane=Lane("web", tmp_path / "state"))
    try:
        monkeypatch.setattr(machine, "_research_turn", lambda: order.append("research"))
        machine.run(passes=1, index_first=False)
        assert order[:2] == ["research", "side"]
    finally:
        machine.close()
