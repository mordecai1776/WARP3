# WARP3/warp2/work/tests/test_the_open_records_the_writer_it_started_with.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_open_records_the_writer_it_started_with.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/came_up_through.py, warp2/work/session.py, warp2/record/loaded_code.py,
#              warp2/record/supervisor.py.
#  Description:
#    The open_session entry records the receipt writer this runner started with:
#    supervisor.py and loaded_code.py hashed as loaded (the same hash a child
#    line's "writer" carries) and the sha256 of their source bytes (the number
#    the build log carries). Fails on the old code: no "writer" in the open.
#  User intention: Andrew's standing grant (2026-10-16); Muse 3591 (a contact's
#    suggestion, judged on its merits): "record the writer hash once at runner
#    start-up in the gate result ... the build must carry the number".
# ============================================================================
from __future__ import annotations

import hashlib
from pathlib import Path

from warp2.record import loaded_code, supervisor
from warp2.work.came_up_through import CameUpThrough
from warp2.work.loop import Loop
from warp2.work.session import Session


def test_the_open_records_the_writer_as_loaded_and_its_source_hash(tmp_path):
    """Intention: the open entry's writer equals what a child line's writer would say, plus the source sha256."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: one.\ndef one():\n    return 1\n", encoding="utf-8")
    machine = Loop(root, tmp_path / "state", run_id="writer_at_start")
    with Session(machine, role="run"):
        pass
    opened = [e for e in machine.pathway.entries() if e.get("verb") == "open_session"][-1]
    writer = opened["came_up_through"]["writer"]
    assert [w["hash"] for w in writer["loaded"]] == [loaded_code.module_digest(supervisor)["hash"],
                                                      loaded_code.module_digest(loaded_code)["hash"]]
    assert writer["source_sha256"]["warp2.record.supervisor"] == hashlib.sha256(
        Path(supervisor.__file__).read_bytes()).hexdigest()
    assert writer["source_sha256"]["warp2.record.loaded_code"] == hashlib.sha256(
        Path(loaded_code.__file__).read_bytes()).hexdigest()
    assert writer["python"]


def test_the_writer_reading_never_raises(tmp_path):
    """Intention: a reading with no state folder still gives the writer, and read() never raises."""
    got = CameUpThrough(tmp_path / "nowhere").read()
    assert "writer" in got and got["writer"]["loaded"][0]["functions"] > 0
