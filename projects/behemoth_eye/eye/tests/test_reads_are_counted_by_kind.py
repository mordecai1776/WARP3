# WARP3/projects/behemoth_eye/eye/tests/test_reads_are_counted_by_kind.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_reads_are_counted_by_kind.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : behemoth_eye.eye (Eye, keeping, room_cycle, save_phases).
#  User intention: measure and store only; never supply training input or direction.
#  Description:
#    BUILD_LOG 2970 (Muse 3807): pairs read back are counted by why they were
#    read - a tree part, the hierarchy's company, or any other read - and the
#    save line carries the split. Fails on the old code (no reading_as, no
#    by-kind counts); passes now.
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.room_cycle import RoomCycle  # noqa: E402
from behemoth_eye.eye.save_phases import ReadsSinceSave  # noqa: E402


def test_a_read_counts_under_the_kind_it_was_read_as():
    """Intention: reads inside reading_as count under that kind; a read again after a let-go counts by kind too."""
    room = {}
    cycle = RoomCycle(room)
    cycle.note_read("x")
    with cycle.reading_as("part"):
        cycle.note_read("p")
    cycle.note_let_go("c")
    with cycle.reading_as("company"):
        cycle.note_read("c")
    assert cycle.kind == "own"
    assert room["distinct_by_kind"] == {"own": 1, "part": 1, "company": 1}
    assert room["read_again_by_kind"] == {"company": 1}


def test_the_save_line_carries_the_split():
    """Intention: the save line carries both by-kind counts as they stand."""
    line = ReadsSinceSave().take({"read_again_by_kind": {"company": 3}, "distinct_by_kind": {"part": 2}}, 1)
    assert line["read_again_by_kind"] == {"company": 3}
    assert line["distinct_by_kind"] == {"part": 2}


def test_a_real_pair_read_back_as_company_is_counted_as_company():
    """Intention: a saved pair read back by the Eye inside reading_as("company") lands in the company count."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in "ab":
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    eye = keeping.load(home / "eye.pt", "cpu")
    eye.concepts.pairs["a"].pair
    keeping.release(eye, home / keeping.PAIRS, "a", "cpu")  # Intention: the pair now waits on disk to be read back.
    before = dict(keeping.ROOM.get("distinct_by_kind") or {}).get("company", 0)
    with keeping.CYCLE.reading_as("company"):
        eye.concepts.pairs["a"].pair
    assert keeping.ROOM["distinct_by_kind"]["company"] == before + 1
