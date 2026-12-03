# WARP3/warp2/work/tests/test_a_sitting_stopped_from_outside_is_listed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_a_sitting_stopped_from_outside_is_listed.py
#  Used by   : pytest (stdlib only; also runs without pytest).
#  Uses      : warp2/work/session.py (sittings, FORCED_STOP, RESTART_FORCED,
#              UNKNOWN_CAUSE).
#  Description:
#    A sitting that a restart had to force writes no seal. It must still be
#    listed, with its own end kind, so the record says it was cut — not that
#    it finished, and not nothing at all.
#  User intention (Andrew):
#    The hand: open → health → act → close → seal. Every session ends,
#    including the ones that end badly.
# ============================================================================
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace


def _lane(folder: Path) -> SimpleNamespace:
    """Intention: a lane as the 2026-10-24 22:54 restart left it — a sealed
    sitting, a cut one (runner 24192, forced), and the new one still open."""
    rows = [
        {"verb": "open_session", "role": "run", "ts": "2026-10-24T10:00:00+00:00",
         "health": {"score": 1.0}},
        {"verb": "work", "ts": "2026-10-24T10:30:00+00:00"},
        {"verb": "seal_session", "role": "run", "opened": "2026-10-24T10:00:00+00:00",
         "closed": "2026-10-24T11:07:28+00:00", "seconds": 4048.0, "passes": 3,
         "actions": 2, "ended_because": "the source changed", "health_at_close": 1.0},
        {"verb": "open_session", "role": "run", "ts": "2026-10-24T11:08:00+00:00",
         "health": {"score": 0.833}},
        {"verb": "do_work", "ts": "2026-10-24T12:00:00+00:00"},
        {"verb": "make_asked_image", "ts": "2026-10-24T17:19:04+00:00"},
        {"verb": "unconfirmed_from_earlier_run", "ts": "2026-10-24T22:54:50+00:00"},
        {"verb": "open_session", "role": "run", "ts": "2026-10-24T22:54:58+00:00",
         "health": {"score": 0.833}},
        {"verb": "work", "ts": "2026-10-24T23:00:49+00:00"},
    ]
    path = folder / "continuous.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return SimpleNamespace(journal=SimpleNamespace(path=str(path)))


def test_a_forced_stop_is_listed_with_its_own_end_kind(tmp_path=None):
    """Intention: the old reader took only seals, so the cut sitting was not
    there at all. Fails on the old code (2 rows wanted, 1 found)."""
    from warp2.work.session import FORCED_STOP, sittings
    folder = Path(tmp_path or tempfile.mkdtemp())
    found = sittings(_lane(folder))
    assert [row["ended_because"] for row in found] == ["the source changed", FORCED_STOP]
    cut = found[1]
    assert cut["opened"] == "2026-10-24T11:08:00+00:00"
    assert cut["closed"] == "2026-10-24T17:19:04+00:00"      # last entry it wrote
    assert cut["actions"] == 2                                 # bookkeeping not counted
    assert cut["seconds"] == 22264.0
    assert cut["health_at_open"] == 0.833 and cut["passes"] is None


def test_the_sitting_still_open_is_not_called_stopped(tmp_path=None):
    """Intention: an open sitting at the end of a lane may be running now;
    only a later open proves the earlier one is over."""
    from warp2.work.session import sittings
    folder = Path(tmp_path or tempfile.mkdtemp())
    found = sittings(_lane(folder))
    assert all(row["opened"] != "2026-10-24T22:54:58+00:00" for row in found)



def _lane_with_restart_log(folder: Path) -> SimpleNamespace:
    """Intention: two cut sittings — runner 24192, which the 22:54 UTC restart
    stopped (the log names it), and runner 3336, which nothing in the log
    stopped (the supervisor found it already gone) — and the open one. As in
    the real lane, open_session has no stamp; the pid is on the work entries."""
    journals, control = folder / "journals", folder / "control"
    journals.mkdir(parents=True, exist_ok=True)
    control.mkdir(parents=True, exist_ok=True)
    rows = [
        {"verb": "open_session", "role": "run", "ts": "2026-10-24T02:05:00+00:00",
         "health": {"score": 0.9}},
        {"verb": "do_work", "ts": "2026-10-24T04:40:00+00:00", "stamp": {"pid": 3336}},
        {"verb": "open_session", "role": "run", "ts": "2026-10-24T11:08:00+00:00",
         "health": {"score": 0.833}},
        {"verb": "make_asked_image", "ts": "2026-10-24T17:19:04+00:00",
         "stamp": {"pid": 24192}},
        {"verb": "open_session", "role": "run", "ts": "2026-10-24T22:54:58+00:00",
         "health": {"score": 0.833}},
    ]
    path = journals / "continuous.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    # The watcher writes "when" in the host's local time; so does this test.
    from datetime import datetime
    def local(iso: str) -> str:
        return time.strftime("%Y-%m-%d %H:%M:%S",
                             time.localtime(datetime.fromisoformat(iso).timestamp()))
    log = [
        {"outcome": "restarted", "why": "supervisor: expected runner process is absent",
         "when": local("2026-10-24T11:09:50+00:00"),
         "steps": [{"step": "found", "runners": []}, {"step": "no_runner"}]},
        {"outcome": "restarted", "why": "child 10244 private memory 14.9 GB",
         "when": local("2026-10-24T22:54:59+00:00"),
         "steps": [{"step": "runner_stopped", "pids": [24192], "forced": [24192]}]},
    ]
    (control / "restart.log.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in log), encoding="utf-8")
    return SimpleNamespace(journal=SimpleNamespace(path=str(path)))


def test_a_forced_stop_carries_the_cause_the_restart_log_proves(tmp_path=None):
    """Intention: one end kind, and under it the cause — "restart-forced" only
    where the restart log names that runner, "unknown" where it cannot tell.
    Fails on the old code (no stop_cause field)."""
    from warp2.work.session import FORCED_STOP, RESTART_FORCED, UNKNOWN_CAUSE, sittings
    folder = Path(tmp_path or tempfile.mkdtemp())
    found = sittings(_lane_with_restart_log(folder))
    assert [row["ended_because"] for row in found] == [FORCED_STOP, FORCED_STOP]
    assert [row["stop_cause"] for row in found] == [UNKNOWN_CAUSE, RESTART_FORCED]
    assert found[0]["stop_why"] == ""
    assert found[1]["stop_why"] == "child 10244 private memory 14.9 GB"


if __name__ == "__main__":
    test_a_forced_stop_is_listed_with_its_own_end_kind()
    test_the_sitting_still_open_is_not_called_stopped()
    test_a_forced_stop_carries_the_cause_the_restart_log_proves()
    print("3 passed")
