# WARP3/warp2/work/side/tests/test_the_picture_child_writes_its_size.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_picture_child_writes_its_size.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_device.py.
#  Description:
#    A picture child writes its own memory and the machine's free memory to
#    the device ledger while it works, so a native crash (which writes
#    nothing) still leaves its last sizes on the record. Size lines never
#    change the device's record of finishing.
#  User intention (Andrew, 2026-10-16: open item d — "picture-maker native
#    crashes under low RAM"; tell memory from the card). BUILD_LOG 315, 316.
# ============================================================================
from __future__ import annotations

import json
import sys
import time
import types
import threading

from warp2.work.side import picture_device
from warp2.work.side.picture_device import DeviceRecord, DeviceTrial, SizeWatch, ledger_path


def _lines(state):
    """Intention: every line the ledger holds, in order."""
    return [json.loads(one) for one in ledger_path(state).read_text(encoding="utf-8").splitlines()]


def test_a_started_child_writes_its_size_at_once(tmp_path, monkeypatch):
    """Intention: right after the start line there is a size line for the same run, with the sizes measured."""
    monkeypatch.setattr(picture_device, "child_size", lambda: {"private_mb": 23114, "commit_free_mb": 646})
    trial = DeviceTrial(tmp_path)
    mark = trial.begin("cuda", True)
    deadline = time.time() + 5
    while time.time() < deadline and not any(one["event"] == "size" for one in _lines(tmp_path)):
        time.sleep(0.02)
    trial.end(mark, "returned")
    sizes = [one for one in _lines(tmp_path) if one["event"] == "size"]
    assert sizes and sizes[0]["mark"] == mark
    assert sizes[0]["private_mb"] == 23114 and sizes[0]["commit_free_mb"] == 646
    assert _lines(tmp_path)[-1]["event"] == "end"


def test_size_lines_do_not_change_the_record(tmp_path):
    """Intention: a crashed run with sizes is still started-not-finished; a finished one still finished."""
    path = ledger_path(tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"event": "start", "mark": "a", "device": "cpu", "honored": True},
             {"event": "size", "mark": "a", "private_mb": 20000},
             {"event": "start", "mark": "b", "device": "cuda", "honored": True},
             {"event": "size", "mark": "b", "private_mb": 9000},
             {"event": "end", "mark": "b", "how": "returned"}]
    path.write_text("".join(json.dumps(one) + "\n" for one in lines), encoding="utf-8")
    record = DeviceRecord(path)
    assert record.started == {"cuda": 1, "cpu": 1}
    assert record.finished == {"cuda": 1, "cpu": 0}


def test_the_watch_keeps_writing_until_stopped(tmp_path):
    """Intention: several lines while running, none after stop."""
    written = []
    watch = SizeWatch(written.append, "m", every=0.02, measure=lambda: {"private_mb": 1}).start()
    time.sleep(0.2)
    watch.stop()
    count = len(written)
    time.sleep(0.1)
    assert count >= 3 and len(written) == count
    assert all(one["mark"] == "m" and one["event"] == "size" for one in written)


def test_a_size_that_cannot_be_read_is_not_fatal(tmp_path):
    """Intention: a failing measure still writes a (bare) line and the watch stops cleanly."""
    written = []

    def broken():
        """Intention: a measure that always fails."""
        raise OSError("no counters")

    watch = SizeWatch(written.append, "m", every=0.02, measure=broken).start()
    time.sleep(0.1)
    watch.stop()
    assert written and set(written[0]) == {"event", "mark", "t"}


def _fake_torch(started: bool):
    """Intention: a stand-in torch whose card holds 1 GiB allocated and 2 GiB reserved."""
    cuda = types.SimpleNamespace(is_initialized=lambda: started,
                                 memory_allocated=lambda: 2**30, memory_reserved=lambda: 2 * 2**30)
    return types.SimpleNamespace(cuda=cuda)


def test_a_size_line_says_what_the_card_holds(monkeypatch):
    """Intention: with the card started, the child's size carries torch's share of the card (BUILD_LOG 316)."""
    from warp2.control import inside
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(True))
    monkeypatch.setattr(inside, "_process_memory", lambda: {"private_mb": 9000})
    sizes = picture_device.child_size()
    assert sizes["private_mb"] == 9000
    assert sizes["card_allocated_mb"] == 1024 and sizes["card_reserved_mb"] == 2048


def test_a_card_never_started_adds_nothing(monkeypatch):
    """Intention: no torch, or a card never started, puts no card share on the line and starts nothing."""
    monkeypatch.setitem(sys.modules, "torch", _fake_torch(False))
    assert picture_device.card_memory() == {}
    monkeypatch.delitem(sys.modules, "torch")
    assert picture_device.card_memory() == {}


def _frame(module, function, values, back=None):
    """Intention: a tiny captured stack, without an Eye/model or tensor allocation."""
    return types.SimpleNamespace(f_globals={"__name__": module},
                                 f_code=types.SimpleNamespace(co_name=function),
                                 f_locals=values, f_back=back)


def test_size_line_carries_the_matching_cascade_timing(monkeypatch):
    """An old cascade has no invented zero timings; a timed cascade exposes its identity."""
    tags = types.SimpleNamespace(tags=[], _seen={})
    values = {"tags": tags, "cycle": 2}
    frame = _frame("behemoth_eye.eye.concept_cycle", "run", values)
    monkeypatch.setattr(sys, "_current_frames", lambda: {threading.main_thread().ident: frame})
    assert "cascade_timing" not in picture_device.cascade_size()
    receipt = {"cascade_id": "measured", "current_phase": "tag_read", "current_elapsed_seconds": 12.0}
    values["run"] = types.SimpleNamespace(timing=types.SimpleNamespace(snapshot=lambda: dict(receipt)))
    assert picture_device.cascade_size()["cascade_timing"] == receipt


def test_completed_batch_reads_are_observed_without_mutating_them(monkeypatch):
    """Intention: distinguish fixed selected looks from advancing completed reads."""
    tags = types.SimpleNamespace(tags=[1, 2, 3], _seen={"a": [1, 2]})
    looks, readings = [1, 2, 3], ["returned"]
    run = _frame("projects.behemoth_eye.eye.concept_cycle", "run",
                 {"tags": tags, "looks": looks, "cycle": 9})
    batch = _frame("projects.behemoth_eye.eye.tags", "seen_by_many",
                   {"self": tags, "looks": looks, "readings": readings}, run)
    monkeypatch.setattr(sys, "_current_frames", lambda: {threading.main_thread().ident: batch})
    # Intention (BUILD_LOG 651): the tag cut (641) and tag split (648) have their own tests;
    # held off here so an Eye module another test loaded cannot add keys to this exact count.
    monkeypatch.setattr(picture_device, "tag_cut_now", lambda: {})
    monkeypatch.setattr(picture_device, "tag_split_of", lambda tags, now=None: {})
    sizes = picture_device.cascade_size()
    # Intention (BUILD_LOG 485): the counts are checked exactly; the memory measures
    # (cascade_lists*, BUILD_LOG 482; cascade_tag_objects, 485) have their own tests.
    sizes = {key: value for key, value in sizes.items()
             if not key.startswith(("cascade_lists", "cascade_tag_objects"))}
    assert sizes == {"cascade_tags": 3, "cascade_readable_tags": 2, "cascade_looks": 3,
                     "cascade_cycle": 9, "cascade_batch_looks_done": 1, "cascade_batch_looks_total": 3}
    readings.append("another returned")
    assert picture_device.cascade_size()["cascade_batch_looks_done"] == 2
    assert tags.tags == [1, 2, 3] and looks == [1, 2, 3] and len(readings) == 2
    # Intention: no cached progress leaks into the next batch.
    batch.f_locals["readings"] = []
    assert picture_device.cascade_size()["cascade_batch_looks_done"] == 0


def test_missing_or_unrelated_batch_does_not_report_stale_progress(monkeypatch):
    """Intention: between phases and for another layer, progress is unknown, not zero."""
    tags = types.SimpleNamespace(tags=[], _seen={})
    run = _frame("behemoth_eye.eye.concept_cycle", "run", {"tags": tags, "cycle": 4})
    frames = {threading.main_thread().ident: run}
    monkeypatch.setattr(sys, "_current_frames", lambda: frames)
    assert "cascade_batch_looks_done" not in picture_device.cascade_size()
    frames[threading.main_thread().ident] = _frame("behemoth_eye.eye.tags", "seen_by_many",
                                                  {"self": object(), "looks": [1], "readings": []}, run)
    assert "cascade_batch_looks_done" not in picture_device.cascade_size()
    frames.clear()
    assert picture_device.cascade_size() == {}


def test_progress_can_be_read_from_real_python_frames():
    """Intention: exercise the actual frame API without loading a model or Torch."""
    batch_scope = {"__name__": "isolated.eye.tags", "measure": picture_device.cascade_size}
    exec('''def seen_by_many(self, looks):
    """Intention: one completed read appears between two measurements."""
    readings = [None] * len(looks)
    before = measure()
    readings[0] = (object(), {})
    return before, measure()
''', batch_scope)
    run_scope = {"__name__": "isolated.eye.concept_cycle", "read": batch_scope["seen_by_many"]}
    exec('''def run(tags):
    """Intention: the batch is owned by this enclosing cascade layer."""
    looks, cycle = [1, 2], 9
    return read(tags, looks)
''', run_scope)
    tags = types.SimpleNamespace(tags=[1], _seen={"a": [1]})
    before, after = run_scope["run"](tags)
    assert before["cascade_batch_looks_done"] == 0
    assert after["cascade_batch_looks_done"] == 1
    assert after["cascade_batch_looks_total"] == 2
