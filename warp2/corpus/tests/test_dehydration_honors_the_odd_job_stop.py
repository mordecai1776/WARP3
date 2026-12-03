# WARP3/warp2/corpus/tests/test_dehydration_honors_the_odd_job_stop.py
# Pathway   : warp2/corpus/tests/test_dehydration_honors_the_odd_job_stop.py
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : corpus/convert/rest.py, state_text.py; corpus/kinds/keep.py; room/side_step_jobs.py; pathlib, os.
# Description: BUILD_LOG 2568. A scheduler stop reaches dehydration and prevents starting another file, keeping completed work and unfinished folder position.
# User intention: authorized bounded worker repair; respect existing stops and preserve active work at safe file boundaries.
"""Dehydration receives its odd-job stop and observes it between files."""
import os
import pytest


@pytest.mark.parametrize("usual", [None, 600.0])
def test_the_odd_job_hands_dehydration_its_stop(tmp_path, monkeypatch, usual):
    """Intention: exercise the real scheduler factory and callable, with only the expensive walk stood in for."""
    from warp2.room.side_step_jobs import SideStepJob
    from warp2.corpus.convert import rest
    seen = []
    stop = lambda: True

    def walking(state, stop=None):
        """Intention: capture the callback at the final walk boundary."""
        seen.append(stop)
        return {"did": "nothing new"}

    monkeypatch.setattr(rest, "rest", walking)
    job = SideStepJob("dehydrate_what_is_not")
    monkeypatch.setattr(job, "usual", lambda state: usual)
    job.work(tmp_path, stop, lambda line: None)
    assert seen == [stop]


def test_text_finishes_the_current_file_and_leaves_the_next_unread(tmp_path, monkeypatch):
    """Intention: callback changes while a file runs; the current file finishes, then the next stays pending."""
    from warp2.corpus.convert.state_text import TextTurn
    turn = TextTurn(tmp_path)
    stopping, seen = [False], []

    def one(collection, path, stamp, size, handed):
        """Intention: one completed file asks the keeper to stop before the following file."""
        seen.append(path.name)
        stopping[0] = True

    monkeypatch.setattr(turn, "_one", one)
    try:
        turn.take("state", [(tmp_path / "a", 1, 1), (tmp_path / "b", 1, 1)], stop=lambda: stopping[0])
        assert seen == ["a"]
        assert turn.stopped and turn.done["not_looked_at"] == 1
    finally:
        turn.close()


def test_kinds_finish_the_current_file_and_leave_the_next_pending(tmp_path, monkeypatch):
    """Intention: a non-text keeper honors the same stop between its real waiting-file entries."""
    from warp2.corpus.kinds.keep import KindsTurn
    turn, stopping, seen = KindsTurn(tmp_path), [False], []
    files = []
    for name in ("a.bin", "b.bin"):
        path = tmp_path / name
        path.write_bytes(b"\x00\xff")
        stamp = path.stat().st_mtime_ns - 10 ** 12
        os.utime(path, ns=(stamp, stamp))
        files.append(("state", name, path, stamp, path.stat().st_size))

    def one(collection, name, path, stamp, kind, quick=False):
        """Intention: one finished keeping operation requests a stop without interrupting its writes."""
        seen.append(name)
        stopping[0] = True

    monkeypatch.setattr(turn, "_one", one)
    try:
        turn.keep(files, stop=lambda: stopping[0])
        assert seen == ["a.bin"]
        assert turn.stopped and turn.done["not_looked_at"] == 1
    finally:
        turn.close()


def test_an_already_requested_stop_does_not_start_a_web_snapshot(tmp_path, monkeypatch):
    """Intention: an existing stop is observed before optional whole-web work begins."""
    from warp2.corpus.convert import rest

    def forbidden(*args):
        """Intention: the already-stopped job must not begin an expensive web snapshot."""
        raise AssertionError("web work began after stop")

    monkeypatch.setattr(rest, "_webs", forbidden)
    done = rest.rest(tmp_path, stop=lambda: True)
    assert done["webs"] == "not now" and done["webs_why"] == "stop requested"
