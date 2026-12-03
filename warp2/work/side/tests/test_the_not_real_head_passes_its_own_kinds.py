# WARP3/warp2/work/side/tests/test_the_not_real_head_passes_its_own_kinds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_not_real_head_passes_its_own_kinds.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (NotRealPassed,
#              PooledSizes, HeadConcepts.mark_passed_not_real).
#  Description:
#    The not-real head is taught its own lessons but was never marked
#    passed, so it could run 0 kinds. A kind now passes there on the
#    not-real head's own lessons, by the real head's bar; real-head rows
#    and nothing-to-see rows do not count; a pass is filed and kept; and
#    the passed kinds reach the not-real head itself. A pass is filed as
#    "pooled", with its beats by size and by step beside it (BUILD_LOG 1068).
#    A pooled pass covers only the sizes where it has its own beats; other
#    sizes are filed as not yet passed; a size that earns its beats later
#    joins the same row; the covered sizes reach the not-real head
#    (Muse-1052; BUILD_LOG 1070).
#  User intention: Andrew, 2026-10-28: "shovel it to an alternate version
#    of the head that can handle that with its own concepts, its own
#    errors, and its own functions." Muse-1048 (2026-11-02). BUILD_LOG 1066.
# ============================================================================
from __future__ import annotations

from warp2.work.side.true_image_lessons import HeadConcepts, NotRealPassed


def _rows(kind: str, head: str, beats: int, misses: int, **extra) -> list:
    """Intention: kept lesson rows of one kind on one head — `beats` that beat what was shown, `misses` that did not."""
    beat = {"kind": kind, "head": head, "off_shown": 0.05, "off_corrected": 0.04, **extra}
    miss = {"kind": kind, "head": head, "off_shown": 0.05, "off_corrected": 0.06, **extra}
    return [dict(beat) for _ in range(beats)] + [dict(miss) for _ in range(misses)]


def test_ten_beats_on_its_own_lessons_pass_a_kind():
    """Intention: ten of ten not-real beats pass (the same bar as a streak of ten); a mixed kind keeps going."""
    progress = {"results": _rows("vignetting", "not real", 10, 0) + _rows("flare", "not real", 6, 5), "lessons": 99}
    assert NotRealPassed().kinds(progress) == ["vignetting"]
    assert progress["not_real_passed"][0]["beats"] == 10 and progress["not_real_passed"][0]["lessons"] == 10


def test_a_pass_is_filed_as_pooled_with_its_steps_beside_it():
    """Intention (Muse-1050; BUILD_LOG 1068): the filed pass says "pooled" and carries beats by size and by step
    (size at strength) beside the pooled total, so a later ladder can be compared step by step."""
    rows = _rows("vignetting", "not real", 6, 0, size="1/1", strength=0.02) + \
        _rows("vignetting", "not real", 4, 0, size="1/2", strength=0.05)
    progress = {"results": rows}
    NotRealPassed().kinds(progress)
    filed = progress["not_real_passed"][0]
    assert filed["pass"] == "pooled"
    assert filed["by_size"] == {"1/1": [6, 6], "1/2": [4, 4]}
    assert filed["by_step"] == {"1/1 at 0.02": [6, 6], "1/2 at 0.05": [4, 4]}


def test_real_and_nothing_to_see_rows_do_not_count():
    """Intention: the real head's beats and nothing-to-see rows never pass a kind on the not-real head."""
    rows = _rows("vignetting", "real", 30, 0) + _rows("vignetting", "not real", 10, 0, nothing_to_see=True)
    assert NotRealPassed().kinds({"results": rows}) == []


def test_a_pass_is_kept_when_its_rows_roll_out():
    """Intention: once filed, a kind stays passed even when the kept rows that showed it are gone."""
    progress = {"results": _rows("vignetting", "not real", 10, 0)}
    NotRealPassed().kinds(progress)
    progress["results"] = []
    assert NotRealPassed().kinds(progress) == ["vignetting"]


class _Head:
    """Intention: a stand-in picture head that records what it was marked passed with."""

    def __init__(self, other=None) -> None:
        """Intention: a head with (or without) a not-real head made."""
        self._other = other
        self.passed = None

    @property
    def other(self):
        """Intention: the not-real head, made when first asked."""
        if self._other is None:
            self._other = _Head()
        return self._other

    def mark_passed(self, kinds, sizes=None) -> None:
        """Intention: what it was marked with (and, for a pooled pass, at which sizes — BUILD_LOG 1070)."""
        self.passed, self.sizes = sorted(kinds), sizes


class _Concepts(HeadConcepts):
    """Intention: HeadConcepts over the stand-in head (no Eye opened)."""

    def __init__(self, head) -> None:
        """Intention: the stand-in head."""
        self.head = head

    def eye(self):
        """Intention: an object whose picture_head is the stand-in."""
        return type("Eye", (), {"picture_head": self.head})()


def test_passed_kinds_reach_the_not_real_head_only():
    """Intention: the not-real head is marked; the real head is left as it was; none is made for nothing."""
    head = _Head(other=_Head())
    _Concepts(head).mark_passed_not_real(["vignetting"])
    assert head._other.passed == ["vignetting"] and head.passed is None
    empty = _Head()
    _Concepts(empty).mark_passed_not_real([])
    assert empty._other is None


def test_a_pooled_pass_covers_only_the_sizes_with_its_own_beats():
    """Intention (Muse-1052; BUILD_LOG 1070): as seen live 2026-11-02 — flare 24 of 24 at 1/8, 0 of 1 at 1/2 — the pass
    covers 1/8 only; 1/2 (and the unknown row) are filed as not yet passed, never as passed."""
    rows = _rows("flare", "not real", 24, 0, size="1/8", strength=0.25) + \
        _rows("flare", "not real", 0, 1, size="1/2", strength=0.25)
    progress = {"results": rows}
    NotRealPassed().kinds(progress)
    filed = progress["not_real_passed"][0]
    assert filed["covers"] == ["1/8"] and filed["not_yet_passed"] == ["1/2"]
    assert NotRealPassed().sizes(progress) == {"flare": ["1/8"]}


def test_a_size_that_earns_its_beats_joins_the_same_row():
    """Intention (BUILD_LOG 1070): one pass row per kind — a size that earns its own beats later joins it (the
    breakdown brought up to date, the pooled total it passed on kept), and a covered size stays covered."""
    progress = {"results": _rows("vignetting", "not real", 10, 0, size="1/8", strength=0.4)}
    NotRealPassed().kinds(progress)
    progress["results"] = _rows("vignetting", "not real", 3, 1, size="1/2", strength=0.4)
    NotRealPassed().kinds(progress)
    assert len(progress["not_real_passed"]) == 1
    filed = progress["not_real_passed"][0]
    assert filed["covers"] == ["1/2", "1/8"] and filed["beats"] == 10 and filed["by_size"] == {"1/2": [3, 4]}


def test_the_covered_sizes_reach_the_not_real_head():
    """Intention (BUILD_LOG 1070): the not-real head is marked with each kind's covered sizes."""
    head = _Head(other=_Head())
    _Concepts(head).mark_passed_not_real(["vignetting"], {"vignetting": ["1/8"]})
    assert head._other.passed == ["vignetting"] and head._other.sizes == {"vignetting": ["1/8"]}
