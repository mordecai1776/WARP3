# WARP2/warp2/work/side/tests/test_a_pooled_pass_counts_only_rungs_climbed.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_pooled_pass_counts_only_rungs_climbed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (NotRealPassed,
#              PooledSizes, RungClimbed);
#              projects/behemoth_eye/eye/errors/training_size.py (the
#              rung's own size).
#  Description:
#    A lesson row's "1/N" is the frame's own shrink: at rung 0 a small or
#    faintly bent frame is shown bigger than the rung's own size. Such a
#    row is kept, beside the pass with its rung, but never covers a size
#    for the not-real head's pooled pass. Only a row whose size is its
#    rung's own size (the rung climbed there) counts. A pass covered on
#    labels before this rule keeps those covers in their own words and is
#    counted again on rungs climbed.
#  User intention: Andrew, 2026-10-29: "the ladder orders sizes and
#    strengths within a kind". Muse-1056 (its view): "Only when the rung
#    itself climbed there ... Keep them, filed beside the pass, with both
#    numbers on each row." BUILD_LOG 1077.
# ============================================================================
from __future__ import annotations

from warp2.work.side.true_image_lessons import NotRealPassed, RungClimbed


def _rows(kind: str, beats: int, misses: int, **extra) -> list:
    """Intention: kept not-real lesson rows of one kind — `beats` that beat what was shown, `misses` that did not."""
    beat = {"kind": kind, "head": "not real", "off_shown": 0.05, "off_corrected": 0.04, **extra}
    miss = {"kind": kind, "head": "not real", "off_shown": 0.05, "off_corrected": 0.06, **extra}
    return [dict(beat) for _ in range(beats)] + [dict(miss) for _ in range(misses)]


def test_a_rung_0_frame_labelled_bigger_does_not_cover_that_size():
    """Intention: as seen live 2026-11-02 — vignetting 8 of 8 at 1/8 and 8 of 8 labelled 1/2, all at rung 0 — the
    pass covers 1/8 only; the 1/2 rows are kept as label-only rows with their rung, and 1/2 is not yet passed."""
    rows = _rows("vignetting", 8, 0, size="1/8", rung=0, strength=0.4) + \
        _rows("vignetting", 8, 0, size="1/2", rung=0, strength=0.4)
    progress = {"results": rows}
    NotRealPassed().kinds(progress)
    filed = progress["not_real_passed"][0]
    assert filed["covers"] == ["1/8"] and filed["not_yet_passed"] == ["1/2"]
    assert filed["label_only"] == {"1/2 at rung 0": [8, 8]}
    assert filed["by_size"] == {"1/8": [8, 8], "1/2": [8, 8]}
    assert NotRealPassed().sizes(progress) == {"vignetting": ["1/8"]}


def test_a_climbed_rung_covers_its_own_size():
    """Intention: rows at rung 2 labelled 1/2 (the rung's own size) cover 1/2; full size at rung 3 covers 1/1."""
    rows = _rows("flare", 10, 0, size="1/8", rung=0) + _rows("flare", 3, 1, size="1/2", rung=2) + \
        _rows("flare", 2, 0, size="1/1", rung=3)
    progress = {"results": rows}
    NotRealPassed().kinds(progress)
    assert progress["not_real_passed"][0]["covers"] == ["1/1", "1/2", "1/8"]
    assert RungClimbed().of({"size": "1/1", "rung": 0}) is False and RungClimbed().of({"size": "1/8"}) is None


def test_an_old_label_cover_is_kept_in_its_own_words_and_counted_again():
    """Intention: a row filed before this rule (covers on labels, no "counted") keeps those covers as
    "covers_by_label" and is counted again on rungs climbed; nothing is thrown away."""
    progress = {"results": _rows("vignetting", 8, 0, size="1/8", rung=0) + _rows("vignetting", 2, 0, size="1/2", rung=0),
                "not_real_passed": [{"kind": "vignetting", "pass": "pooled", "beats": 10, "lessons": 10,
                                     "covers": ["1/2", "1/8"], "not_yet_passed": []}]}
    NotRealPassed().kinds(progress)
    filed = progress["not_real_passed"][0]
    assert filed["covers_by_label"] == ["1/2", "1/8"] and filed["covers"] == ["1/8"]
    assert filed["counted"] == "rung climbed" and filed["beats"] == 10
    NotRealPassed().kinds(progress)
    assert filed["covers_by_label"] == ["1/2", "1/8"] and filed["covers"] == ["1/8"]
