# WARP2/warp2/work/side/tests/test_the_picture_device_is_a_trial.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_picture_device_is_a_trial.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_device.py, warp2/work/side/asked_child.py.
#  Description:
#    The picture child's device is drawn from each device's record of
#    finishing: an untried device gets tried, one that keeps crashing is drawn
#    less, the processor is chosen by hiding the card from this process only,
#    and the child writes a start line before the work and an end line after.
#  User intention (Andrew, 2026-10-16: open item d — a CPU-only trial to tell
#    memory from the card; "nothing is a solid bar").
# ============================================================================
from __future__ import annotations

import json
import os
import random

from warp2.work.side import picture_device
from warp2.work.side.picture_device import DeviceRecord, DeviceTrial, ledger_path


def _write(state, lines):
    """Intention: a ledger with the given lines, as children would have left it."""
    path = ledger_path(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(one) + "\n" for one in lines), encoding="utf-8")


def _runs(device, started, finished):
    """Intention: `started` start lines for a device, the first `finished` of them ended "returned"."""
    lines = []
    for i in range(started):
        mark = f"{device}-{i}"
        lines.append({"event": "start", "mark": mark, "device": device, "honored": True})
        if i < finished:
            lines.append({"event": "end", "mark": mark, "how": "returned"})
    return lines


def test_a_crash_is_a_start_without_an_end(tmp_path):
    """Intention: a native crash writes nothing more, so it counts as started and not finished."""
    _write(tmp_path, _runs("cuda", 5, 1) + _runs("cpu", 2, 2))
    record = DeviceRecord(ledger_path(tmp_path))
    assert record.started == {"cuda": 5, "cpu": 2}
    assert record.finished == {"cuda": 1, "cpu": 2}


def test_an_untried_processor_is_tried_after_card_crashes(tmp_path):
    """Intention: five card crashes and no processor runs — the processor is drawn most of the time."""
    _write(tmp_path, _runs("cuda", 5, 0))
    rng = random.Random(7)
    chosen = [DeviceTrial(tmp_path, rng).choose() for _ in range(200)]
    assert chosen.count("cpu") > 150


def test_nothing_is_ruled_out_for_good(tmp_path):
    """Intention: a device with a bad record is still drawn sometimes — a temperature, not a switch."""
    _write(tmp_path, _runs("cuda", 4, 0) + _runs("cpu", 4, 4))
    rng = random.Random(3)
    chosen = [DeviceTrial(tmp_path, rng).choose() for _ in range(2000)]
    assert 0 < chosen.count("cuda") < 400


def test_an_unhonored_start_is_not_counted(tmp_path):
    """Intention: a processor choice that could not be carried out does not count as a processor run."""
    _write(tmp_path, [{"event": "start", "mark": "x", "device": "cpu", "honored": False}])
    assert DeviceRecord(ledger_path(tmp_path)).started["cpu"] == 0


def test_the_processor_hides_the_card_in_this_process(monkeypatch, tmp_path):
    """Intention: choosing the processor sets CUDA_VISIBLE_DEVICES to -1 here (an empty value is deleted on Windows)."""
    monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    monkeypatch.setattr(picture_device, "card_already_started", lambda: False)
    monkeypatch.setattr(picture_device, "card_visible", lambda: False)
    assert DeviceTrial(tmp_path).apply("cpu") is True
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "-1"
    monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    monkeypatch.setattr(picture_device, "card_already_started", lambda: True)
    assert DeviceTrial(tmp_path).apply("cpu") is False
    assert "CUDA_VISIBLE_DEVICES" not in os.environ


def test_the_child_writes_its_start_and_end(monkeypatch, tmp_path):
    """Intention: the picture child puts its device on the record before the work and its end after."""
    from warp2.work.side import asked as asked_mod
    from warp2.work.side.asked_child import AskedInChild

    class Body:
        """Intention: the picture body, stood in — it only says it is done."""

        def __init__(self, shared):
            """Intention: take the shared stand-in like the real step."""
            self.shared = shared

        def body(self):
            """Intention: one finished turn."""
            return {"done": True}

    monkeypatch.setattr(asked_mod, "AskedImageStep", Body)
    monkeypatch.setattr(picture_device, "card_already_started", lambda: True)
    said = AskedInChild(tmp_path, tmp_path, "")()
    lines = [json.loads(one) for one in ledger_path(tmp_path).read_text(encoding="utf-8").splitlines()]
    # Intention (BUILD_LOG 315): size lines may sit between; the run is still one start and one end.
    lines = [one for one in lines if one["event"] != "size"]
    assert [one["event"] for one in lines] == ["start", "end"]
    assert lines[1]["how"] == "returned" and lines[0]["mark"] == lines[1]["mark"]
    assert said["device"] == lines[0]["device"]


def test_a_card_still_seen_after_hiding_is_not_honored(monkeypatch, tmp_path):
    """Intention (BUILD_LOG 306): the 06:14 "cpu" child still had the card; a start like that is written as not honored."""
    monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    monkeypatch.setattr(picture_device, "card_already_started", lambda: False)
    monkeypatch.setattr(picture_device, "card_visible", lambda: True)
    assert DeviceTrial(tmp_path).apply("cpu") is False


def _timed_run(device, mark, seconds, end=None):
    """Intention: one run as a child leaves it — start, size lines a minute apart for `seconds`, and an optional end."""
    lines = [{"event": "start", "mark": mark, "device": device, "honored": True, "t": 0.0}]
    t = 60.0
    while t <= seconds:
        lines.append({"event": "size", "mark": mark, "t": t})
        t += 60.0
    if end:
        lines.append({"event": "end", "mark": mark, "how": end, "t": float(seconds)})
    return lines


def test_a_run_cut_off_at_the_deadline_is_not_a_crash(tmp_path):
    """Intention (BUILD_LOG 441, muse-369): alive to the deadline means cut off — counted apart, not as a crash."""
    _write(tmp_path, _timed_run("cpu", "cut", 3600.0) + _timed_run("cpu", "crash", 900.0)
           + _timed_run("cpu", "ok", 600.0, end="returned"))
    record = DeviceRecord(ledger_path(tmp_path), deadline=3600.0)
    assert record.started == {"cuda": 0, "cpu": 3}
    assert record.finished == {"cuda": 0, "cpu": 1}
    assert record.cut_off == {"cuda": 0, "cpu": 1}


def test_cut_off_runs_do_not_pull_the_draw_down(tmp_path):
    """Intention: twenty cut-offs and one clean finish draw like one clean finish alone."""
    lines = _timed_run("cpu", "ok", 600.0, end="returned")
    for i in range(20):
        lines += _timed_run("cpu", f"cut{i}", 3600.0)
    _write(tmp_path, lines)
    record = DeviceRecord(ledger_path(tmp_path), deadline=3600.0)
    draws = [record.draw("cpu", random.Random(i)) for i in range(400)]
    assert sum(draws) / len(draws) > 0.6
