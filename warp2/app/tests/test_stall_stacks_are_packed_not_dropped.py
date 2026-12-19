# WARP3/warp2/app/tests/test_stall_stacks_are_packed_not_dropped.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_stall_stacks_are_packed_not_dropped.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/app/ui_stall.py (_dumps_where, StallBook, packed_away).
#  Description:
#    The window's stall stacks file does not grow without end (seen 2026-12-19: 169 MB in one three-day run, in a
#    OneDrive folder), and nothing is thrown away: a full stacks file is packed (gzip) into ui_stall_kept/ and
#    begun again, and the run before the last is packed there instead of being overwritten (BUILD_LOG 3081).
#    No Qt is made here.
#  User intention (Andrew): keep everything; nothing thrown away.
# ============================================================================
from __future__ import annotations

import gzip
import json

from warp2.app import ui_stall


def test_a_full_stacks_file_is_packed_and_begun_again(tmp_path, monkeypatch):
    """Intention: past the roll size, the old stacks are in the kept folder whole and the live file is small."""
    monkeypatch.setattr(ui_stall, "ROLL_BYTES", 2000, raising=False)
    where = tmp_path / "ui_stall_where.txt"
    old = "OLD STACKS\n" * 400
    where.write_text(old, encoding="utf-8")
    said = ui_stall._dumps_where(where)(0)
    assert said and said[0].startswith("ui_stall_where.txt at ")
    assert where.stat().st_size < len(old)
    packed = list((tmp_path / "ui_stall_kept").glob("ui_stall_where.full.*.txt.gz"))
    assert len(packed) == 1
    assert gzip.open(packed[0], "rt", encoding="utf-8").read() == old


def test_the_run_before_the_last_is_packed_not_overwritten(tmp_path):
    """Intention: three window runs leave the first run's lines and stacks in the kept folder."""
    home = tmp_path / "diagnostics"
    for run in ("first", "second", "third"):
        book = ui_stall.StallBook(tmp_path)
        book.write({"run": run})
        book.where.write_text(f"stacks of {run}\n", encoding="utf-8")
    kept = home / "ui_stall_kept"
    lines = [gzip.open(p, "rt", encoding="utf-8").read() for p in kept.glob("ui_stalls.before.*.jsonl.gz")]
    stacks = [gzip.open(p, "rt", encoding="utf-8").read() for p in kept.glob("ui_stall_where.before.*.txt.gz")]
    assert [json.loads(text)["run"] for text in lines] == ["first"]
    assert stacks == ["stacks of first\n"]
    assert json.loads((home / "ui_stalls.before.jsonl").read_text())["run"] == "second"
    assert (home / "ui_stall_where.before.txt").read_text() == "stacks of second\n"
