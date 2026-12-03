# WARP3/warp2/room/tests/test_look_identity_keeps_build_and_place.py
# Used by: CHECK_FIXES.bat, pytest.
# Uses: warp2/room/odd_job_trace.py, warp2/room/odd_jobs.py.
# Description: the implementation row names the Python build/options and the code's file/line next to its hash.
# User intention: Codex 647 via muse-2551 - a hash mismatch must carry the facts that tell metadata from scheduling.
"""The loaded-code identity carries its build and place; look rows stay apart from it."""
import sys

from warp2.room import odd_jobs
from warp2.room.odd_job_trace import Trace


def test_implementation_row_has_build_and_code_place(tmp_path):
    """Intention: version, options, file and first line sit beside the hash."""
    trace = Trace(tmp_path, odd_jobs.look, origin="isolated-fixture")
    trace({"did": "nothing"})
    first = list(trace.lane.entries())[0]
    code = odd_jobs.look.__code__
    assert first["kind"] == "implementation"
    assert first["python"] == sys.version
    assert first["python_implementation"] == sys.implementation.name
    assert first["python_flags"]["optimize"] == sys.flags.optimize
    assert first["look_code_file"] == code.co_filename
    assert first["look_code_firstlineno"] == code.co_firstlineno
    assert first["look_code_name"].endswith("look")
    assert len(first["look_code_sha256"]) == 64


def test_look_rows_do_not_repeat_identity(tmp_path):
    """Intention: code identity stays separate from the same-row job-order evidence."""
    trace = Trace(tmp_path, odd_jobs.look, origin="isolated-fixture")
    trace({"did": "nothing"})
    trace({"did": "running"})
    looks = [row for row in trace.lane.entries() if row["kind"] == "look"]
    assert len(looks) == 2
    for row in looks:
        assert "look_code_sha256" not in row and "look_code_file" not in row and "python" not in row
        assert row["implementation_seq"] is not None
