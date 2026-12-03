# WARP3/projects/centering_image/tests/test_one_honest_verdict.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_one_honest_verdict.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/readers.py (combine, is_competent,
#              is_reasonable_degree, progress_seen).
#  Description:
#    A made picture is approved only when every reader answered, no reader
#    said the subject is not there, and the scores clear the bar; "progress"
#    lowers the bar only when the drawing really got better.
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fix 3.1 of
#    claude/warp2_fix_plan_2026_10_09.md (check findings B1, B2).
# ============================================================================
from readers import combine, is_competent, is_reasonable_degree, progress_seen

# Intention: visual operations that pass every structural test, so only the
# readers decide in these cases.
SOUND = {
    "centering": {"score": 0.9, "offset": [0.0, 0.0]},
    "contours": {"score": 0.9},
    "segmentation": {"fg_bg_contrast": 0.5},
    "sharpening": {"acutance": 0.9, "classification": "sharp image"},
}
IMPROVED = {"round": 3, "error_before": 0.30, "error_after": 0.20}


def _reader(name, score, kind="explicit", difference="", error=""):
    """Intention: one reader's answer in the shape the readers give it."""
    if error:
        return {"name": name, "error": error}
    return {"name": name, "score": score, "score_kind": kind, "difference": difference}


def test_a_reader_that_did_not_answer_blocks_approval():
    """Intention: check B1 — a caption reader at 1.0 with the vision reader timed out was approved."""
    readers = [_reader("moondream", 1.0, kind="derived"), _reader("qwen", None, error="timed out")]
    evidence = combine(readers, 2, subject="cat")
    assert evidence["complete"] is False
    assert not is_reasonable_degree(evidence, visual_ops=SOUND, progress=IMPROVED)
    assert not is_competent(evidence, IMPROVED)


def test_a_reader_saying_not_there_blocks_approval():
    """Intention: check B1 — 0.75 and 0.8 with one reader writing the cat is not present was approved."""
    readers = [_reader("qwen", 0.75, difference="The subject 'cat' is not visibly present."),
               _reader("llava", 0.8)]
    evidence = combine(readers, 2, subject="cat")
    assert evidence["absent"]
    assert not is_reasonable_degree(evidence, visual_ops=SOUND, progress=IMPROVED)


def test_a_reader_answering_no_blocks_approval():
    """Intention: a reader's own yes/no answer of "no" is the same refusal as a written one."""
    readers = [dict(_reader("qwen", 0.9), answer="no"), _reader("llava", 0.9)]
    evidence = combine(readers, 2, subject="cat")
    assert evidence["absent"]
    assert not is_competent(evidence, IMPROVED)


def test_every_reader_answering_well_is_approved():
    """Intention: the rule still lets a real pass through."""
    evidence = combine([_reader("qwen", 0.9), _reader("llava", 0.85)], 2, subject="cat")
    assert evidence["complete"] and not evidence["absent"]
    assert is_reasonable_degree(evidence, visual_ops=SOUND, progress=IMPROVED)


def test_progress_is_a_drawing_that_got_better_not_a_round_that_passed():
    """Intention: check B2 — `error_before` being set counted as progress every round."""
    assert not progress_seen({"round": 1, "error_before": 0.3})
    assert not progress_seen({"round": 6})
    assert not progress_seen({"round": 3, "error_before": 0.2, "error_after": 0.25})
    assert progress_seen(IMPROVED)
    evidence = combine([_reader("qwen", 0.62), _reader("llava", 0.65)], 2, subject="cat")
    assert not is_competent(evidence, {"round": 1, "error_before": 0.3})
    assert is_competent(evidence, IMPROVED)
