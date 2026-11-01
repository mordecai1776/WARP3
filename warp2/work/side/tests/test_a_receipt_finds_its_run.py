# WARP2/warp2/work/side/tests/test_a_receipt_finds_its_run.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_receipt_finds_its_run.py
#  Used by   : pytest; CHECK_FIXES.bat; the Linux runner (no pytest needed).
#  Uses      : warp2/work/side/picture_device.py (run_of_receipt, ledger_path).
#  Description:
#    A journal entry's "child_pid" and time window lead to that child's own
#    run on the picture ledger — and never to an older child that happened to
#    get the same process id.
#  User intention (handoff 2026-10-22 22:55, muse-378: "the join is
#    half-built — field yes, reader no"; BUILD_LOG 444, 449).
# ============================================================================
from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from warp2.work.side import picture_device

END = 1792717600.0  # Intention: a fixed end time, so the windows are exact.


def _reader():
    """Intention: the reader under test; on the old file it does not exist, so every test fails."""
    return getattr(picture_device, "run_of_receipt")


def _ledger(lines) -> Path:
    """Intention: a ledger file holding the given lines, as children would have left it."""
    path = picture_device.ledger_path(Path(tempfile.mkdtemp()))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(one) + "\n" for one in lines), encoding="utf-8")
    return path


def _entry(pid, seconds=21600.0):
    """Intention: a journal entry as the pathway writes it: child_pid, ISO end time, seconds."""
    ts = datetime.fromtimestamp(END, tz=timezone.utc).isoformat()
    return {"child_pid": pid, "ts": ts, "seconds": seconds, "outcome": "cancelled"}


def _run(pid, start, end_how=None, sizes=2, cycle=9):
    """Intention: one child's lines: a start, `sizes` size lines, and an end line unless cut off."""
    mark = f"{pid}-{start:.3f}"
    lines = [{"event": "start", "mark": mark, "device": "cpu", "honored": True, "t": start}]
    for i in range(sizes):
        lines.append({"event": "size", "mark": mark, "t": start + 60 * (i + 1),
                      "cascade_cycle": cycle, "cascade_batch_looks_done": 1000 * (i + 1)})
    if end_how:
        lines.append({"event": "end", "mark": mark, "how": end_how, "t": start + 600})
    return lines


def test_the_receipt_finds_its_cut_off_run():
    """Intention: a cut-off entry leads to its child's run, with no end line and its last size line."""
    path = _ledger(_run(11880, END - 21590.0, sizes=3))
    got = _reader()(path, _entry(11880))
    assert got is not None and got["mark"].startswith("11880-")
    assert got["how"] is None and got["sizes"] == 3
    assert got["last_size"]["cascade_batch_looks_done"] == 3000


def test_a_reused_pid_from_an_older_run_is_not_joined():
    """Intention: Windows reuses pids; a run with the same pid that started before the window is not this entry's."""
    old = _run(11880, END - 90000.0, end_how="returned")
    path = _ledger(old)
    assert _reader()(path, _entry(11880)) is None
    path = _ledger(old + _run(11880, END - 100.0, end_how="raised"))
    got = _reader()(path, _entry(11880, seconds=200.0))
    assert got["how"] == "raised" and got["mark"] == f"11880-{END - 100.0:.3f}"


def test_an_entry_with_no_child_or_another_pid_finds_nothing():
    """Intention: an inline entry (no child_pid) or a different pid joins nothing; nothing is guessed."""
    path = _ledger(_run(11880, END - 100.0))
    assert _reader()(path, {"ts": _entry(1)["ts"], "seconds": 200.0}) is None
    assert _reader()(path, _entry(4242, seconds=200.0)) is None
    assert _reader()(path, {"child_pid": 11880, "ts": "not a time", "seconds": 200.0}) is None


def test_a_returned_child_does_not_turn_its_last_sample_into_a_total():
    """Child completion cannot prove the sampled cascade completed or covers the image."""
    for how in (None, "returned", "raised"):
        lines = _run(11880, END - 100.0, end_how=how)
        size = next(one for one in reversed(lines) if one["event"] == "size")
        size["cascade_timing"] = {"cascade_id": "last-cascade", "completed_seconds": {"tag_read": 12},
                                  "calls": {"tag_read": 1}, "current_phase": None}
        entry = dict(_entry(11880, 200.0), outcome="ok" if how == "returned" else "cancelled", receipt="r")
        found = _reader()(_ledger(lines), entry)
        sample = found["timing_sample"]
        assert sample["childmark"] == found["mark"] and sample["cascade_id"] == "last-cascade"
        assert sample["partial"] is True and sample["child_end"] == how
        assert sample["step_outcome"] == entry["outcome"] and sample["receipt"] == "r"
        sample["timing"]["completed_seconds"]["tag_read"] = -1
        assert found["last_size"]["cascade_timing"]["completed_seconds"]["tag_read"] == 12


def test_last_cascade_is_not_combined_with_another_cascade_or_reused_pid():
    """A selected child's last UUID is retained literally, without adding other samples."""
    old = _run(11880, END - 90000.0)
    old[-1]["cascade_timing"] = {"cascade_id": "old-child", "completed_seconds": {"tag_read": 999}}
    current = _run(11880, END - 100.0)
    current[1]["cascade_timing"] = {"cascade_id": "first", "completed_seconds": {"tag_read": 20}}
    current[2]["cascade_timing"] = {"cascade_id": "second", "completed_seconds": {"tag_read": 3}}
    sample = _reader()(_ledger(old + current), _entry(11880, 200.0))["timing_sample"]
    assert sample["cascade_id"] == "second" and sample["timing"]["completed_seconds"] == {"tag_read": 3}


def test_missing_latest_timing_is_unknown_and_does_not_reuse_an_older_sample():
    """Between cascades a missing observation is not zero and not a previous cascade."""
    current = _run(11880, END - 100.0)
    current[1]["cascade_timing"] = {"cascade_id": "earlier"}
    assert "timing_sample" not in _reader()(_ledger(current), _entry(11880, 200.0))
    current[2]["cascade_timing"] = {"cascade_id": ""}
    assert "timing_sample" not in _reader()(_ledger(current), _entry(11880, 200.0))


def test_completed_cascade_events_survive_raised_image_without_upgrading_samples():
    """One closed cascade and one partial next cascade are different retained evidence."""
    lines = _run(11880, END - 100.0, end_how="raised")
    mark = lines[0]["mark"]
    event = {"event": "cascade_completed", "mark": mark, "cascade_id": "closed", "partial": False,
             "timing": {"completed_seconds": {"tag_read": 4}}}
    lines[2]["cascade_timing"] = {"cascade_id": "next", "current_phase": "tag_read"}
    lines[2:2] = [event, dict(event)]
    got = _reader()(_ledger(lines), _entry(11880, 200.0))
    assert got["completed_cascade_events"] == [event]
    assert got["how"] == "raised" and got["timing_sample"]["partial"] is True
    assert got["timing_sample"]["cascade_id"] == "next"
