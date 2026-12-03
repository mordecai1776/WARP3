# WARP3/warp2/tests/test_a_missing_measure_is_a_no.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_a_missing_measure_is_a_no.py
#  Used by   : pytest.
#  Uses      : projects/centering_image/readers.py (combine, measured_at),
#              warp2/work/side/images.py (readers_passed),
#              warp2/train/dataset_curator.py (DatasetCurator),
#              warp2/ask/visual.py, warp2/ask/reference.py (usable).
#  Description:
#    Fix 7.7: a number filled in where a measure is missing never says yes.
#    For each decision point found saying yes on a missing measure, the
#    measure is cut off — a reader that did not answer, a curated picture
#    no reader judged — and the decision
#    must not say yes.
#  User intention (Andrew, 2026-10-15, Muse/Claude review): "the system's own
#    record must not arrive with authority"; fix plan 7.7: "a filled-in number
#    counts as no at every gate". Defect rule 7: no silent degradation.
# ============================================================================
from __future__ import annotations

from PIL import Image

from projects.centering_image.readers import combine, measured_at


def _reader(name, score, kind="explicit"):
    """Intention: one reader's answer, as the readers give it."""
    return {"name": name, "score": score, "score_kind": kind, "answer": "yes"}


def test_a_reader_that_did_not_answer_is_not_a_pass_at_any_bar():
    """Intention: the readers' mean covers only those that answered; one at
    0.9 with the other down made a mean of 0.9 and the picture was confirmed."""
    evidence = combine([_reader("a", 0.9), {"name": "b", "error": "timed out"}], expected=2, subject="cat")
    assert evidence["score"] == 0.9
    assert not measured_at(evidence, 0.70)
    whole = combine([_reader("a", 0.9), _reader("b", 0.8)], expected=2, subject="cat")
    assert measured_at(whole, 0.70) and not measured_at(whole, 0.85)


def test_a_reader_that_said_no_is_not_a_pass():
    """Intention: a "no" from any reader is a no, whatever the scores."""
    evidence = combine([_reader("a", 0.9), dict(_reader("b", 0.9), answer="no")], expected=2, subject="cat")
    assert not measured_at(evidence, 0.70)


def test_practice_confirms_only_what_every_reader_passed():
    """Intention: practice self-confirmed a picture at 0.70 or more of the
    mean, with a reader missing; now only a pass or every reader at the bar."""
    from warp2.work.side.images import readers_passed
    one_down = {"approved": False, "evidence": combine([_reader("a", 0.95), {"name": "b", "error": "busy"}],
                                                       expected=2, subject="cat")}
    assert not readers_passed(one_down, 0.70)
    assert readers_passed({"approved": True, "evidence": {}}, 0.70)
    both = {"approved": False, "evidence": combine([_reader("a", 0.95), _reader("b", 0.9)], expected=2, subject="cat")}
    assert readers_passed(both, 0.70)


def _png(path):
    """Intention: a small real picture on disk."""
    Image.new("RGB", (8, 8), (200, 40, 40)).save(path)
    return path


def test_a_curated_picture_no_reader_judged_is_not_confirmed(tmp_path):
    """Intention: every curated sample was written "confirmed", "verified",
    at a made-up 0.85 when the reader failed — and taught as the subject."""
    from warp2.ask.reference import usable
    from warp2.ask.visual import VisualLearning
    from warp2.train.dataset_curator import DatasetCurator
    state = tmp_path / "state"
    state.mkdir()
    unjudged = {"path": str(_png(tmp_path / "a.png")), "quality_score": 0.6}
    passed = {"path": str(_png(tmp_path / "b.png").with_name("b.png")), "reader_score": 0.92,
              "reader_verdict": "verified"}
    Image.new("RGB", (8, 8), (10, 200, 10)).save(passed["path"])
    DatasetCurator(tmp_path, state).ingest_into_visual_learning([unjudged, passed], "cat")
    refs = VisualLearning(tmp_path, state)._load()["references"]
    by_score = {row.get("reader_score"): row for row in refs.values()}
    assert not usable(by_score[None])
    assert by_score[None]["status"] == "pending"
    assert usable(by_score[0.92]) and by_score[0.92]["status"] == "confirmed"
