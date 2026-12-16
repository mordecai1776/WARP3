# WARP3/warp2/app/tests/test_the_window_says_when_it_froze_and_where.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_the_window_says_when_it_froze_and_where.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/app/ui_stall.py (StallWatch, StallBook, NOTICED).
#  Description:
#    A silence of the window's thread shorter than a person notices writes nothing; a longer one is written when
#    the beats come back, with a stack taken when it was noticed and again each time it doubled, the free memory,
#    and the pages read back during it; this run's file starts fresh with the last run's kept beside it.
#  User intention (Andrew, 2026-12-02 22:19): "why is the gui still freezing up" - answered from a record.
# ============================================================================
from __future__ import annotations

import json

from warp2.app.ui_stall import BEFORE, FILE, NOTICED, StallBook, StallWatch


def _watch():
    """Intention: a watch on a made-up clock, with a made-up stack and machine."""
    at = {"now": 0.0, "faults": 100}
    watch = StallWatch(7, clock=lambda: at["now"], stack_of=lambda thread: [f"feed.py:10 read at {at['now']}"],
                       machine=lambda: {"free_mb": 300, "page_faults": at["faults"], "in_memory_mb": 400},
                       others=lambda thread: ["warp_tasks.py:58 get_warp_tasks"])
    return watch, at


def test_a_silence_nobody_would_notice_writes_nothing():
    watch, at = _watch()
    at["now"] = NOTICED / 2.0
    watch.look()
    assert watch.beat() is None


def test_a_freeze_is_written_with_where_it_was_each_time_it_doubled():
    watch, at = _watch()
    for now in (NOTICED, NOTICED * 1.5, NOTICED * 2.0, NOTICED * 3.0, NOTICED * 4.0, NOTICED * 8.0):
        at["now"] = now
        watch.look()
    at["now"], at["faults"] = NOTICED * 9.0, 5100
    line = watch.beat()
    assert line["seconds"] == round(NOTICED * 9.0, 3)
    assert [row["after"] for row in line["stacks"]] == [NOTICED, NOTICED * 2.0, NOTICED * 4.0, NOTICED * 8.0]
    assert line["stacks"][0]["stack"] == [f"feed.py:10 read at {NOTICED}"] and line["stacks"][0]["free_mb"] == 300
    assert line["page_faults_during"] == 5000
    assert line["stacks"][0]["others"] == ["warp_tasks.py:58 get_warp_tasks"]      # where the other threads were
    assert watch.beat() is None                                    # the freeze is over; the next beat is plain


def test_this_runs_file_starts_fresh_and_the_last_run_is_kept_beside_it(tmp_path):
    first = StallBook(tmp_path)
    first.write({"seconds": 1.0, "stacks": [], "next": 2.0})
    assert json.loads((tmp_path / "diagnostics" / FILE).read_text(encoding="utf-8")) == {"seconds": 1.0, "stacks": []}
    second = StallBook(tmp_path)
    assert not (tmp_path / "diagnostics" / FILE).exists()
    assert "1.0" in (tmp_path / "diagnostics" / BEFORE).read_text(encoding="utf-8")
    second.write({"seconds": 2.0})
    StallBook(tmp_path)                                            # a third run: only the second is kept beside it
    assert "2.0" in (tmp_path / "diagnostics" / BEFORE).read_text(encoding="utf-8")


def test_a_beat_in_the_middle_of_a_look_does_not_break_the_watcher():
    """BUILD_LOG 2549: the window beat while the watcher was reading the stack; the watcher raised and watched no more."""
    watch, at = _watch()
    at["now"] = NOTICED * 2.0

    def stack_then_beat(thread):
        watch.beat()                                               # the window's thread comes back right here
        return ["feed.py:10 read"]

    watch.stack_of = stack_then_beat
    watch.look()                                                   # must not raise
    assert watch.beat() is None                                    # and no silence is left open


def test_the_task_card_reads_the_one_store_the_window_holds_and_opens_none(tmp_path, monkeypatch):
    """BUILD_LOG 2550: the card opened a whole store on every read; measured, opening it is 20 s of Python work."""
    import warp2.work.warp_tasks as warp_tasks
    from warp2.ui import snapshot
    from warp2.store.store import store_home
    opened = []
    monkeypatch.setattr(warp_tasks, "Store", lambda path: opened.append(path) or (_ for _ in ()).throw(AssertionError("opened")))
    home = store_home(tmp_path)
    home.mkdir(parents=True)
    held = object()
    monkeypatch.setitem(snapshot._STORES, str(home), held)
    seen = {}
    monkeypatch.setattr(warp_tasks, "_tasks_from_store", lambda store, limit: seen.update(store=store, limit=limit) or [])
    assert snapshot.shared_store(tmp_path) is held
    assert snapshot.shared_store(tmp_path / "nowhere") is None            # no store folder: none is made
    import importlib
    view = importlib.import_module("warp2.app.parts.warp_tasks_view")
    assert view.tasks_now(tmp_path) == [] and seen == {"store": held, "limit": 4} and not opened


def test_a_stack_is_read_only_when_it_will_be_kept():
    """BUILD_LOG 2993: the look read every thread's stack at the screen's pace through a whole silence and kept one
    each time it doubled - 3,446 dumps written for 358 kept. Now a stack is read only for a look that keeps it."""
    watch, at = _watch()
    read = []
    watch.stack_of = lambda thread: read.append(at["now"]) or [f"feed.py:10 read at {at['now']}"]
    step = 1.0 / 60.0                                              # the screen's pace
    while at["now"] < NOTICED * 8.0:
        at["now"] += step
        watch.look()
    at["now"] += step
    line = watch.beat()
    assert len(line["stacks"]) >= 3                                # once noticed, then each time it doubled
    assert len(read) == len(line["stacks"])                        # and no stack read that was not kept
