# WARP3/warp2/control/tests/test_a_wait_line_names_its_writer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_wait_line_names_its_writer.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/reload_wait_count.py (ReloadWaitCount, writer_stamp).
#  Description:
#    The waiting line and the taken line each name the process that wrote them: pid, process start ("not known"
#    when it cannot be read), and the sha256 of the LOADED code (marshalled code objects, hashed at import) - never
#    the file on disk. Fails on the old code (no writer fields). BUILD_LOG 3079, Muse 4015.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import marshal
import os
import re
import time

from warp2.control import reload_wait_count as rwc


def _expected_loaded() -> str:
    """Intention: the loaded-code hash worked out the same way, from the code objects in memory."""
    digest = hashlib.sha256()
    for code in (rwc.ReloadWaitCount.seen.__code__, rwc.ReloadWaitCount.taken.__code__, rwc.why_said.__code__):
        digest.update(marshal.dumps(code, 2))
    return digest.hexdigest()


def test_the_waiting_and_taken_lines_carry_pid_start_and_loaded_hash(tmp_path):
    """Intention: both lines carry this process's pid, a start time or "not known", and the loaded-code hash."""
    count = rwc.ReloadWaitCount(tmp_path / "state")
    line = count.seen(time.time() - 60, (("a.py", 1, 1),), (("a.py", 2, 1),), pass_end=True)
    kept = count.taken("the source changed")
    row = json.loads((tmp_path / "state" / "locks" / "reload.waits.jsonl").read_text(encoding="utf-8"))
    for stamp in (line["writer"], kept["taken_by"], row["writer"], row["taken_by"]):
        assert stamp["pid"] == os.getpid()
        assert stamp["process_started"] == rwc.NOT_KNOWN or re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$",
                                                                     stamp["process_started"])
        assert stamp["loaded_code_sha256"] == _expected_loaded()
        assert "never the file on disk" in stamp["loaded_code_is"]


def test_the_hash_is_the_loaded_code_not_the_file_on_disk():
    """Intention: the stamped hash is not the disk bytes' hash; it was fixed at import and does not move."""
    disk = hashlib.sha256(open(rwc.__file__, "rb").read()).hexdigest()
    assert rwc.writer_stamp()["loaded_code_sha256"] != disk
    assert rwc.writer_stamp()["loaded_code_sha256"] == rwc._LOADED
