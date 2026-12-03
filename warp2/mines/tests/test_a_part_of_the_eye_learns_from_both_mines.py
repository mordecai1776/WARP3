# WARP3/warp2/mines/tests/test_a_part_of_the_eye_learns_from_both_mines.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/tests/
#              test_a_part_of_the_eye_learns_from_both_mines.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/mines/lessons.py; warp2/mines/compression/home.py;
#              warp2/room/{lab_mine_job,compression_mine_job,odd_jobs}.py.
#  Description:
#    ONE PART OF THE EYE IS TAUGHT WHAT BOTH MINES FOUND. The readings of the
#    lab's mine and of the compression mine are read as changes - which mine,
#    what was turned, which way it moved, whether it won - and taught to one
#    part of the Eye, each reading once. The piece says the way a value moved
#    as a ratio, not the value itself, so what is learned carries from one
#    setting to another. The Eye here is a stand-in: what is tested is what it
#    is handed and what is kept, not the training itself (the Eye's own
#    training has its own tests, and needs its weights).
#    Both mines are also in the warp's list of odd jobs, each sizing its own
#    work, so they are dug in whatever memory is spare.
#  User intention (Andrew, 2026-11-29 15:19): "The lab should be in the warp
#    now and be a mine. There should also be a mine for the internal
#    compression ... get a part of the eye learning on both of them to
#    internalize their results to the eye." BUILD_LOG 2427, 2428.
# ============================================================================
"""One part of the Eye taught what both mines found, each reading once."""
import json
from pathlib import Path

from warp2.mines import lessons
from warp2.mines.compression.home import READINGS, mine_home
from warp2.room.odd_jobs import JOBS


class _Eye:
    """Intention: the Eye said out loud - which part was defined, what it was handed, and how it answered."""

    def __init__(self) -> None:
        self.concepts = self
        self.pairs: dict = {}
        self.defined: list = []
        self.taught: list = []

    def named(self, name: str) -> str:
        return str(name)

    def define(self, name: str, what: str, by: str) -> None:
        self.defined.append((name, what, by))
        self.pairs[name] = object()

    def train_set(self, name: str, pieces: list, made: int = 0, most: int = 0, limit: int = 0,
                  seconds: float = 0.0) -> dict:
        self.taught.append((name, list(pieces)))
        return {"right_before": 0.5, "right_after": 0.75}


class _Warp:
    """Intention: the warp around the stand-in Eye - a piece is the web it was made from, said back plainly."""

    def __init__(self) -> None:
        self.eye = _Eye()

    def piece(self, web: list, head) -> dict:
        return {"web": web, "head": str(head)}


def _lab(root: Path, rows: list) -> None:
    """Intention: the lab's own readings file, as the lab writes it."""
    path = root / "projects" / "pop_growth_lab" / "results" / "mine.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row) + "\n")


def _compression(state: Path, rows: list) -> None:
    """Intention: the compression mine's own readings file, as the mine writes it."""
    with (mine_home(state) / READINGS).open("a", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row) + "\n")


def test_both_mines_readings_are_read_as_changes(tmp_path):
    root, state = tmp_path, tmp_path / "state"
    (state / "control").mkdir(parents=True)
    _lab(root, [{"kind": "reading", "setting": "data.rotation", "value": 1.47, "better": False,
                 "said": "data.rotation: 2.94 x 0.5 -> 1.47", "key": "3_band", "when": "now"},
                {"kind": "reading", "setting": "data.rotation", "value": 5.88, "better": True,
                 "said": "data.rotation: 2.94 x 2 -> 5.88", "key": "3_band", "when": "now"}])
    _compression(state, [{"kind": "lost", "knob": "chunk_bytes", "best": 65536, "value": 32768, "on": "a@1"},
                         {"kind": "won", "knob": "chunk_bytes", "best": 65536, "value": 131072, "on": "a@1"}])
    rows = lessons.rows_of(root, state)
    assert [row["mine"] for row in rows] == ["lab", "lab", "compression", "compression"]
    assert [row["won"] for row in rows] == [False, True, False, True]
    assert lessons.which_way(rows[0]).startswith("down") and lessons.which_way(rows[1]).startswith("up")
    assert lessons.which_way(rows[3]) == "up by 2"
    # the piece says the mine, the thing turned and the way it moved - not the value itself
    web = lessons.said(rows[3])[0]
    assert web["says"] == "compression: chunk_bytes up by 2"
    assert [held["name"] for held in web["holds"]] == ["compression", "chunk_bytes", "up by 2"]


def test_each_reading_is_taught_once_and_where_it_got_to_is_kept(tmp_path):
    root, state = tmp_path, tmp_path / "state"
    (state / "control").mkdir(parents=True)
    _lab(root, [{"kind": "reading", "setting": "a", "value": 2.0, "better": True, "said": "a: 1.0 x 2 -> 2.0"}])
    _compression(state, [{"kind": "lost", "knob": "chunk_bytes", "best": 65536, "value": 32768, "on": "a@1"}])
    warp = _Warp()
    said = lessons.teach(warp, root, state)
    assert said["taught"] == 2 and said["won"] == 1 and said["lost"] == 1 and said["waiting"] == 0
    assert warp.eye.defined and warp.eye.defined[0][0] == lessons.NAME      # the part is made, with what it is
    name, pieces = warp.eye.taught[0]
    assert name == lessons.NAME and [is_it for _piece, is_it in pieces] == [True, False]
    again = lessons.teach(warp, root, state)
    assert again["taught"] == 0 and len(warp.eye.taught) == 1               # nothing is taught twice
    _compression(state, [{"kind": "won", "knob": "zipf_bands", "best": 8, "value": 16, "on": "a@1"}])
    more = lessons.teach(warp, root, state)
    assert more["taught"] == 1 and len(warp.eye.taught) == 2                # a new reading is taught by itself
    assert lessons.where_it_got_to(state) == {"lab": 1, "compression": 2}


def test_one_lesson_holds_no_more_readings_than_it_was_asked_for(tmp_path):
    root, state = tmp_path, tmp_path / "state"
    (state / "control").mkdir(parents=True)
    _compression(state, [{"kind": "lost", "knob": "chunk_bytes", "best": 65536, "value": 32768 + at, "on": "a@1"}
                         for at in range(5)])
    warp = _Warp()
    said = lessons.teach(warp, root, state, most=2)
    assert said["taught"] == 2 and said["waiting"] == 3
    assert lessons.where_it_got_to(state)["compression"] == 2


def test_both_mines_are_odd_jobs_that_size_their_own_work():
    names = [job.name for job in JOBS]
    assert "dig_the_lab" in names and "dig_the_compression" in names
    for job in JOBS:
        if job.name in ("dig_the_lab", "dig_the_compression", "dig_the_mine"):
            assert job.adapts or job.name == "dig_the_mine"
    # the mines go last: anything that can be finished goes before work that always has more to dig
    assert names.index("dig_the_lab") > names.index("transfer")
    assert names[-3:] == ["dig_the_lab", "dig_the_compression", "dig_the_mine"]


def test_a_reading_that_does_not_say_what_was_turned_teaches_nothing(tmp_path):
    # Intention (BUILD_LOG 2434): the lab writes a row for the best as it stands, with the reading but no setting
    # name. Measured 2026-11-29: 8 of its 354 rows were like that, and each made a piece saying only "lab:
    # changed" - a lesson with nothing in it.
    root, state = tmp_path, tmp_path / "state"
    (state / "control").mkdir(parents=True)
    _lab(root, [{"kind": "best", "key": "2_corner", "reading": {"right": 0.89}, "when": "now"},
                {"kind": "reading", "setting": "data.batch_size", "value": 512, "better": False,
                 "said": "data.batch_size: 1024 x 0.5 -> 512", "key": "2_corner", "when": "now"}])
    rows = lessons.rows_of(root, state)
    assert [row["setting"] for row in rows] == ["data.batch_size"]
