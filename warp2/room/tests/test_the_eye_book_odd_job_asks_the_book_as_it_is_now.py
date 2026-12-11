# WARP3/warp2/room/tests/test_the_eye_book_odd_job_asks_the_book_as_it_is_now.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_eye_book_odd_job_asks_the_book_as_it_is_now.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/side_step_jobs.py (has_more, eye_book_behind, EYE_BOOK_INDEX); (stdlib) sqlite3, json.
#  Description:
#    BUILD_LOG 2864. The odd job that keeps the Eye's book small has work while the book's index says it holds more
#    room than tensors - even when the step's last answer here (side_step_said.json) is old and said no room. On
#    2026-12-10 that old answer (from 2026-12-04) kept the job idle while the room grew to 56 GB and the disk filled.
#  User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger
#    than they were before"; 2026-11-25 08:24: "We need to make space").
# ============================================================================
"""The Eye's book odd job is judged by the book as it is now, not only by an old answer."""
from __future__ import annotations

import json
import sqlite3

from warp2.room import side_step_jobs
from warp2.room.odd_job import room_folder
from warp2.room.side_step_jobs import EYE_BOOK_INDEX, eye_book_behind, has_more

STALE = {"made_smaller": 0, "room_given_back": 0, "room_after": 0, "tensor_bytes": 2779296330}


def _index(state, tensors: int, room: int) -> None:
    """Intention: a small index shaped like the book's (tensor and room tables with their bytes)."""
    path = state.joinpath(*EYE_BOOK_INDEX)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE tensor (tag BLOB, page TEXT, place INTEGER, bytes INTEGER)")
        db.execute("CREATE TABLE room (page TEXT, place INTEGER, bytes INTEGER)")
        db.execute("INSERT INTO tensor VALUES (x'01', 'page-01.bin', 0, ?)", (tensors,))
        db.execute("INSERT INTO room VALUES ('page-01.bin', ?, ?)", (tensors, room))
    db.close()


def _stale_answer(state) -> None:
    """Intention: the step's last answer here, from before the room grew - it says nothing is left."""
    home = room_folder(state)
    home.mkdir(parents=True, exist_ok=True)
    (home / "side_step_said.json").write_text(json.dumps({"keep_eye_book_small": STALE}), encoding="utf-8")


# Intention: a book with more room than tensors has work even after an old answer said none.
def test_a_book_with_more_room_than_tensors_has_work_even_after_an_old_answer_said_none(tmp_path):
    side_step_jobs._BEHIND_SEEN.clear()
    _stale_answer(tmp_path)
    _index(tmp_path, tensors=12, room=56)
    assert eye_book_behind(tmp_path)
    assert has_more(tmp_path, "keep_eye_book_small")


# Intention: a book with little room stands aside and no book is not behind.
def test_a_book_with_little_room_stands_aside_and_no_book_is_not_behind(tmp_path):
    side_step_jobs._BEHIND_SEEN.clear()
    _stale_answer(tmp_path)
    assert not eye_book_behind(tmp_path), "no book yet: nothing to give back"
    _index(tmp_path, tensors=12, room=3)
    assert not eye_book_behind(tmp_path)
    assert not has_more(tmp_path, "keep_eye_book_small")


# Intention: the index is asked again when it moved.
def test_the_index_is_asked_again_when_it_moved(tmp_path):
    side_step_jobs._BEHIND_SEEN.clear()
    _index(tmp_path, tensors=12, room=3)
    assert not eye_book_behind(tmp_path)
    _index(tmp_path, tensors=12, room=40)
    assert eye_book_behind(tmp_path)


# Intention: other steps are not judged by the eye book.
def test_other_steps_are_not_judged_by_the_eye_book(tmp_path):
    side_step_jobs._BEHIND_SEEN.clear()
    home = room_folder(tmp_path)
    home.mkdir(parents=True, exist_ok=True)
    (home / "side_step_said.json").write_text(json.dumps({"keep_in_the_pieces_book": {"waiting": 0}}), encoding="utf-8")
    _index(tmp_path, tensors=12, room=56)
    assert not has_more(tmp_path, "keep_in_the_pieces_book")
