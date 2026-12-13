# WARP3/warp2/control/tests/test_the_first_packet_declares_its_coverage.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_the_first_packet_declares_its_coverage.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/control/terminal_packet.py (RunnerReport, Coverage), warp2/work/loop.py (source check).
#  Description:
#    From the first packet on, a "coverage" line names the eligible rule, the interval from this process's
#    open_session (in the runner's own journal) to this end, the hook's load time, the journal's do_work
#    candidates over that interval (any outcome, exact seqs), the wider count as context only, and what was
#    filed before it (packets, write failures, watcher seen/missed) apart - and the candidates with no packet.
#    No open or no load time: coverage "unknown" and no rate. Fails on the old code (no coverage line).
#  User intention (Andrew, standing): measure, keep everything, say plainly what is known and what is not.
#    Muse 3681 ("Only do_work ends"; name the rule; file the wider count as context), Muse 3683 / Codex 902
#    (declare the interval tied to the open with the pid; coverage starts when the hook was loaded; unknown
#    when load time is not shown, and no rate).
# ============================================================================
import json
from pathlib import Path

PID = 15996


def _journal(path, rows):
    """Intention: a journal written the way the runner writes it (compact JSON, one entry a line)."""
    path.write_text("".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in rows))


def _rows():
    """Intention: another process's work, this process's open, two do_work ends (one refused) and a side step."""
    stamp = {"pid": PID, "run": "continuous"}
    return [{"seq": 10, "verb": "do_work", "stamp": {"pid": 21216}, "ts": "2026-12-12T19:50:00+00:00"},
            {"seq": 11, "verb": "open_session", "came_up_through": {"pid": PID}, "ts": "2026-12-12T20:08:01+00:00"},
            {"seq": 12, "verb": "do_work", "stamp": stamp, "outcome": "refused", "ts": "2026-12-12T20:10:00+00:00"},
            {"seq": 13, "verb": "keep_webs", "stamp": stamp, "ts": "2026-12-12T20:11:00+00:00"},
            {"seq": 14, "verb": "do_work", "stamp": stamp, "outcome": "ok", "ts": "2026-12-12T20:12:00+00:00"}]


def _report(state, journal, loaded):
    """Intention: a runner report with stand-in readers, so the test runs on any platform."""
    from warp2.control.terminal_packet import RunnerReport
    return RunnerReport(state, clock=lambda: 1797130000.0, census=lambda: {"private_mb": 5000},
                        start=lambda: {"started": 1797105000.0}, pid=PID, journal=journal, loaded=lambda: loaded)


def _coverage(state):
    """Intention: the last coverage line filed."""
    lines = [json.loads(x) for x in (Path(state) / "diagnostics" / "terminal_packets.jsonl").read_text().splitlines()]
    return [r for r in lines if r.get("line") == "coverage"][-1]


def test_the_first_packet_declares_interval_candidates_and_misses_apart(tmp_path):
    """Intention: known coverage from the first packet: interval from the open, both candidates (refused too),
    the other process's end left out, the wider count as context, and seq 12 named as missing a packet."""
    journal = tmp_path / "continuous.jsonl"
    _journal(journal, _rows())
    loaded = 1797106000.0  # 20:06:40Z, before the open at 20:08:01Z
    _report(tmp_path, journal, loaded).file(14, "do_work", "ok")
    cov = _coverage(tmp_path)
    assert cov["eligible"].startswith("do_work ends in this process after its open_session")
    assert cov["coverage"] == "known" and cov["open"]["seq"] == 11 and cov["hook_loaded_at"] == loaded
    assert cov["interval"] == {"after_seq": 11, "to_seq": 14}
    assert cov["journal_candidates"]["seqs"] == [12, 14] and cov["journal_candidates"]["this_end_in_journal"]
    assert cov["wider_context"]["count"] == 3 and "never the denominator" in cov["wider_context"]["is"]
    assert cov["before_this"]["filed"] == 0 and cov["before_this"]["watcher_missed"] == 0
    assert cov["missing_packets"] == [12]
    assert cov["rate"]["packets"] == 1 and cov["rate"]["of"] == 2


def test_no_load_time_is_coverage_unknown_and_no_rate(tmp_path):
    """Intention: without the hook's load time the candidates are still counted, but coverage is unknown, no rate."""
    journal = tmp_path / "continuous.jsonl"
    _journal(journal, _rows())
    _report(tmp_path, journal, None).file(14)
    cov = _coverage(tmp_path)
    assert cov["coverage"] == "unknown" and "load time" in cov["why_unknown"] and cov["rate"] is None
    assert cov["journal_candidates"]["count"] == 2


def test_no_open_for_this_process_is_coverage_unknown(tmp_path):
    """Intention: a journal without this process's open gives unknown coverage, said why, and no rate."""
    journal = tmp_path / "continuous.jsonl"
    _journal(journal, [r for r in _rows() if r["verb"] != "open_session"])
    _report(tmp_path, journal, 1797106000.0).file(14)
    cov = _coverage(tmp_path)
    assert cov["coverage"] == "unknown" and "no open_session" in cov["why_unknown"] and cov["rate"] is None


def test_a_second_packet_counts_the_first_and_its_watcher_check(tmp_path):
    """Intention: what was filed before (the first packet, a watcher miss) is counted apart in the next one."""
    journal = tmp_path / "continuous.jsonl"
    rows = _rows()
    _journal(journal, rows[:3])
    report = _report(tmp_path, journal, 1797106000.0)
    report.file(12, "do_work", "refused")
    with (tmp_path / "diagnostics" / "terminal_packets.jsonl").open("a") as out:
        out.write(json.dumps({"packet": f"{PID}-12", "line": "check", "seen": False}) + "\n")
    _journal(journal, rows)
    report.file(14)
    cov = _coverage(tmp_path)
    assert cov["before_this"]["filed"] == 1 and cov["before_this"]["watcher_missed"] == 1
    assert cov["missing_packets"] == [] and cov["rate"] == {"packets": 2, "of": 2, "is": cov["rate"]["is"]}


def test_loop_names_when_the_hook_was_loaded_and_hands_its_journal():
    """Intention: loop.py carries HOOK_LOADED_AT and hands the run's journal to the end packet."""
    text = (Path(__file__).resolve().parents[2] / "work" / "loop.py").read_text(encoding="utf-8")
    assert "HOOK_LOADED_AT = time.time()" in text
    assert 'RunnerReport(self.state, journal=getattr(getattr(self.pathway, "journal", None), "path", None))' in text
