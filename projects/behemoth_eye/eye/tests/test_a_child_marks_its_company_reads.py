# WARP3/projects/behemoth_eye/eye/tests/test_a_child_marks_its_company_reads.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_child_marks_its_company_reads.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : behemoth_eye.eye (company_mark, save_phases).
#  User intention: measure and store only; never supply training input or direction.
#  Description:
#    BUILD_LOG 2986 (Muse 3822/3824): each child keeps a fixed-size mark of
#    its company reads beside the Eye, and the next child's save line counts
#    how many of its company reads the earlier child probably read too -
#    never under-counted, said so on its face, with the mark's size and fill.
#    Fails on the old code (no company_mark, add() takes no overlap).
# ============================================================================
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.company_mark import BITS, FOLDER, IS, BitMark, CompanyMark  # noqa: E402
from behemoth_eye.eye.save_phases import SavePhaseLog  # noqa: E402


def test_a_name_added_is_never_missed():
    """Intention: every name put in the mark is found again - the count can only over-count."""
    mark = BitMark()
    names = [f"pair_{n}" for n in range(5000)]
    for name in names:
        mark.add(name)
    assert all(mark.has(name) for name in names)
    assert len(mark.bits) * 8 == BITS
    assert BitMark(bytes(mark.bits)).has("pair_7")


def test_the_second_child_counts_what_the_first_read():
    """Intention: the first child has nothing to compare; the second counts its overlap with the first's mark."""
    home = Path(tempfile.mkdtemp())
    first = CompanyMark(home, own="100_1").file_and_compare({"a", "b", "c"})
    assert first["with_child"] is None and first["probably_read_before"] is None
    assert (home / FOLDER / "100_1.bits").stat().st_size == BITS // 8
    second = CompanyMark(home, own="200_2").file_and_compare({"b", "c", "d", "e"})
    assert second["with_child"] == "100_1"
    assert second["probably_read_before"] >= 2  # Intention: never under the true 2.
    assert second["probably_read_before"] <= 4
    assert second["is"] == IS and second["mark_bits"] == BITS and second["their_filled"] > 0
    # Intention: a child saving again never compares with itself, and both marks are kept.
    again = CompanyMark(home, own="200_2").file_and_compare({"b"})
    assert again["with_child"] == "100_1"
    assert sorted(p.stem for p in (home / FOLDER).glob("*.bits")) == ["100_1", "200_2"]


def test_the_save_line_carries_the_overlap():
    """Intention: the overlap rides the save's line under its own name, apart from the reads."""
    home = Path(tempfile.mkdtemp())
    assert SavePhaseLog(home).add({"eye_pt": 1.0}, overlap={"probably_read_before": 3, "is": IS}) == ""
    line = json.loads((home / "save_phases.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert line["company_overlap"]["probably_read_before"] == 3
