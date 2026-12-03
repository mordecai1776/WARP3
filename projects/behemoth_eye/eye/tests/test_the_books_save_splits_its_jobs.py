# WARP3/projects/behemoth_eye/eye/tests/test_the_books_save_splits_its_jobs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_books_save_splits_its_jobs.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2539).
#  Uses      : eye/books_inside.py (BooksInside), eye/save_phases.py (SavePhaseLog), eye/warp_eye.py
#              (_atomic_torch; source read for _write_all); stdlib json, sys, pathlib.
#  Description:
#    The "books" part of the Eye's save is split into its jobs - each with
#    its seconds, its tensor-book writes and the bytes those writes reported -
#    and the save line carries them as "books_inside". On the old code there
#    is no books_inside.py, _atomic_torch takes no books and add() takes no
#    books=, so these tests fail there and pass now.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 743 via Muse 2949: call count and natural bytes
#    beside elapsed time; the books phase is not all writing.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import warp_eye  # noqa: E402
from behemoth_eye.eye.books_inside import BooksInside  # noqa: E402
from behemoth_eye.eye.save_phases import SavePhaseLog  # noqa: E402


class _Clock:
    """Intention: a clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_each_job_keeps_its_seconds_writes_and_bytes():
    """Intention: writes and bytes go to the job running when they happen; a job marked twice adds up."""
    clock = _Clock()
    books = BooksInside(clock)
    clock.now = 1.0
    books.mark("parts_json")
    books.wrote({"bytes": 100, "write": 0.1})
    books.wrote({"bytes": 50})
    clock.now = 3.5
    books.mark("painters")
    books.wrote(None)
    clock.now = 4.0
    books.mark("painters")
    assert books.kept() == {"parts_json": {"seconds": 1.0, "book_writes": 0, "bytes": 0, "bytes_unknown": 0},
                            "painters": {"seconds": 3.0, "book_writes": 3, "bytes": 150, "bytes_unknown": 1}}


def test_a_book_write_tells_the_books(tmp_path, monkeypatch):
    """Intention: _atomic_torch gives back keep_only's parts and counts the write on the save's books."""
    from behemoth_eye.eye.held_small import door
    monkeypatch.setattr(door, "keep_home_only", lambda path, data, named=None: {"write": 0.2, "bytes": 7})
    books = BooksInside()
    assert warp_eye._atomic_torch(tmp_path / "x.pt", {"a": 1}, books) == {"write": 0.2, "bytes": 7}
    books.mark("best")
    assert books.kept()["best"]["book_writes"] == 1 and books.kept()["best"]["bytes"] == 7


def test_the_line_carries_the_books_jobs(tmp_path):
    """Intention: the save line holds the books jobs beside the part seconds."""
    jobs = {"maps": {"seconds": 2.0, "book_writes": 0, "bytes": 0}}
    assert SavePhaseLog(tmp_path).add({"books": 2.0}, books=jobs) == ""
    line = json.loads((tmp_path / "save_phases.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert line["books_inside"] == jobs


def test_the_warp_eye_save_marks_its_books_jobs():
    """Intention: WarpEye._write_all marks every books job and hands them to the log."""
    text = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    for job in ("parts_json", "prerequisites", "used_by_master", "pending", "kept_rows", "replay", "painters",
                "best", "depth", "picture_head", "painter_json", "master_practice", "speaking", "answers", "maps"):
        assert f'books.mark("{job}")' in text, job
    assert 'books=getattr(self, "save_books", None)' in text
