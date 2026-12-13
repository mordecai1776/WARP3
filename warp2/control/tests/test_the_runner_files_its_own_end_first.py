# WARP3/warp2/control/tests/test_the_runner_files_its_own_end_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_the_runner_files_its_own_end_first.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/control/terminal_packet.py, warp2/control/status.py, warp2/control/files.py,
#              warp2/work/loop.py (source check of the hook's place).
#  Description:
#    At a do_work end the runner files its own packet - pid, start time, census (taken, or not taken with the
#    reason), sample pointers - each its own line, labelled as its own report, and asks the watcher for a check.
#    The watcher's status answer then files its outside read beside it: seen with its own read time and the gap,
#    or a miss filed as a miss, never filled from the runner's numbers. A failed write is its own line.
#    Fails on the old code (no terminal_packet module; status.py files no check; loop.py has no hook).
#  User intention (Andrew, standing): measure, keep everything, say plainly what is known and what is not.
#    Muse 3667 (relay): "File the runner itself first", the watcher read "beside it as the check".
# ============================================================================
import json
from pathlib import Path


def _lines(state):
    """Intention: the packet file's lines as dicts."""
    return [json.loads(x) for x in (Path(state) / "diagnostics" / "terminal_packets.jsonl").read_text().splitlines()]


def _report(state, census=lambda: {"private_mb": 22273, "working_mb": 900, "peak_private_mb": 24259}):
    """Intention: a runner report with stand-in readers, so the test runs on any platform."""
    from warp2.control.terminal_packet import RunnerReport
    return RunnerReport(state, clock=lambda: 1797105229.0, census=census,
                        start=lambda: {"started": 1797098000.0, "read_by": "stand-in"}, pid=21216)


def test_the_runner_files_each_fact_on_its_own_line_and_asks_the_watcher(tmp_path):
    """Intention: four labelled lines, census taken, pointer to the last sample, and a terminal ask left."""
    state = tmp_path / "state"
    (state / "diagnostics").mkdir(parents=True)
    (state / "diagnostics" / "memory_samples.jsonl").write_text('{"sampled": 1}\n{"sampled": 1797105000.5}\n')
    (state / "control").mkdir()
    (state / "control" / "status.request").write_text('{"regions": 5}')
    packet = _report(state).file(26317, "do_work", "done")
    assert packet == "21216-26317"
    rows = _lines(state)
    assert [r["line"] for r in rows] == ["pid", "started", "census", "samples", "coverage"]  # coverage: BUILD_LOG 2910
    assert all(r["who"].startswith("runner, its own report") for r in rows)
    assert rows[0]["pid"] == 21216 and rows[1]["started"] == 1797098000.0
    assert rows[2]["census"] == "taken" and rows[2]["private_mb"] == 22273
    assert rows[3]["journal_seq"] == 26317 and rows[3]["memory_sample"]["line"] == 2
    assert rows[3]["memory_sample"]["sampled"] == 1797105000.5
    ask = json.loads((state / "control" / "status.request").read_text())
    assert ask["regions"] == 5 and ask["terminal"] == {"packet": packet, "pid": 21216, "at": 1797105229.0}


def test_a_census_not_taken_says_why(tmp_path):
    """Intention: no private bytes is 'not taken' with the reason, never a number."""
    def broken():
        """Intention: a census reader that fails, as a sealed process would."""
        raise OSError("sealed")
    _report(tmp_path, census=broken).file(7)
    census = [r for r in _lines(tmp_path) if r["line"] == "census"][0]
    assert census["census"] == "not taken" and "sealed" in census["why"] and "private_mb" not in census


def test_a_failed_write_is_its_own_line(tmp_path, monkeypatch):
    """Intention: when building the packet fails, a write_failed line is filed and nothing raises."""
    report = _report(tmp_path)
    monkeypatch.setattr(report, "rows", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    assert report.file(9) == ""
    rows = _lines(tmp_path)
    assert rows[-1]["line"] == "write_failed" and "boom" in rows[-1]["why"]


def _files(tmp_path):
    """Intention: control files over a fresh state folder."""
    from warp2.control.files import ControlFiles
    files = ControlFiles(tmp_path / "state")
    files.ready()
    return files


def test_the_watcher_files_its_check_beside_with_its_own_read_and_gap(tmp_path, monkeypatch):
    """Intention: seen -> its own numbers and read time; gap shown; runner lines untouched."""
    import warp2.control.status as status
    files = _files(tmp_path)
    _report(files.state).file(26317)
    monkeypatch.setattr(status, "status", lambda state=None: {
        "when": "x", "python": [{"pid": 21216, "started": 1797098001, "private_mb": 22100, "working_mb": 1}]})
    import warp2.control.terminal_packet as tp
    monkeypatch.setattr(tp.time, "time", lambda: 1797105233.5)
    assert status.answer_status(files)
    rows = _lines(files.state)
    check = rows[-1]
    assert check["line"] == "check" and check["who"].startswith("watcher")
    assert check["seen"] is True and check["private_mb"] == 22100 and check["started"] == 1797098001
    assert check["read_at"] == 1797105233.5 and check["gap_seconds"] == 4.5
    assert rows[2]["private_mb"] == 22273


def test_a_watcher_miss_is_filed_as_a_miss(tmp_path, monkeypatch):
    """Intention: the pid gone -> seen False with the miss; no number borrowed from the runner."""
    import warp2.control.status as status
    files = _files(tmp_path)
    _report(files.state).file(26317)
    monkeypatch.setattr(status, "status", lambda state=None: {"when": "x", "python": [{"pid": 1, "private_mb": 5}]})
    status.answer_status(files)
    check = _lines(files.state)[-1]
    assert check["seen"] is False and "missed" in check and "private_mb" not in check


def test_the_hook_sits_right_after_the_do_work_end_record():
    """Intention: loop.py files the packet right after pathway.act('do_work') returns, before anything else."""
    source = (Path(__file__).resolve().parents[2] / "work" / "loop.py").read_text(encoding="utf-8")
    act = source.index('"do_work", lookups.call_with_lookups')
    hook = source.index("RunnerReport(self.state, journal=", act)  # the call hands its journal (BUILD_LOG 2910)
    assert hook - act < 1200 and source.index("self._making", act) > hook
