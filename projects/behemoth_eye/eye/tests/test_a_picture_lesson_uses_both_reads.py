# WARP3/projects/behemoth_eye/eye/tests/test_a_picture_lesson_uses_both_reads.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_picture_lesson_uses_both_reads.py
#  Used by   : CHECK_FIXES.bat; the Eye's tests.
#  Uses      : eye/picture_measures.py, eye/concept_cycle.py, ladder/glimpse.py, ladder/scale.py, pairs/fronts.py; numpy, torch.
#  Description:
#    Intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1374): a picture lesson is
#    taught so both reads are used - the picture shown turned, resized and shifted;
#    each read's adapter taught on its own; the copies taught to land where the
#    picture does - and each measure stays on only while the held-back examples
#    say it helps. Fails on the old code (no picture_measures; one adapter for
#    both reads). BUILD_LOG 1375 adds: the colours swapped as a sixth change; the
#    other classes left at nought (neutral) or placed by how alike they read
#    (graded), each a measure; and a measure is judged class by class, so one
#    that helps on average but hurts a class is dropped. BUILD_LOG 1376 adds: every
#    part (not only pictures) is taught by own / neutral / graded / balance, and
#    balance makes every class weigh the same in the fit.
#  User intention (Andrew, 2026-11-08 08:05; BUILD_LOG 1374-1376): a picture look is read two ways and each read is taught on its own.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.concept_cycle import first_looks, line_of, sides_of  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import glimpse_width, place_width  # noqa: E402
from behemoth_eye.eye.ladder.scale import scale_width  # noqa: E402
from behemoth_eye.eye.picture_measures import (MEASURES, OTHER_MEASURES, PICTURE_MEASURES, Circumstances,  # noqa: E402
                                                MeasureChooser, PictureMeasures, measures_for)
from behemoth_eye.pairs.fronts import IMAGE, VECTOR  # noqa: E402


def _picture(seed=3, h=24, w=20):
    return np.random.default_rng(seed).integers(0, 255, (3, h, w), dtype=np.uint8)


def test_a_picture_is_shown_turned_resized_and_shifted_in_its_own_layout():
    picture = _picture()
    copies = dict(Circumstances().copies(picture))
    assert set(copies) == {"quarter_turn", "small_turn", "smaller", "bigger", "shift", "colour"}
    assert np.array_equal(copies["colour"], picture[[2, 0, 1]])
    assert copies["quarter_turn"].shape == (3, 20, 24)
    assert copies["smaller"].shape == (3, 18, 15) and copies["bigger"].shape == (3, 36, 30)
    assert np.array_equal(copies["shift"], np.roll(picture, (6, 5), (1, 2)))
    assert all(c.dtype == np.uint8 for c in copies.values())
    last = picture.transpose(1, 2, 0)
    assert dict(Circumstances().copies(last))["quarter_turn"].shape == (20, 24, 3)


def test_each_read_has_its_own_adapter_and_is_taught_on_its_own():
    eye = Eye(slots=4, device="cpu")
    taken = eye.heads.take("picture", _picture(), Metadata("picture"))
    sides = sides_of(taken)
    side = sides["data"]
    rows = [line_of(side, look) for look in first_looks(sides) if look.side == "data"]
    keys = eye.adapters.keys_for(side.modality, side.kind, side.shape)
    assert keys == ["picture:data:flower", "picture:data:square"]
    pairs = eye.adapters.pairs_for(side.modality, side.kind, side.shape)
    assert all(p.width == glimpse_width(side.shape) + place_width(side.shape) + scale_width(side.shape) for p in pairs)
    before = [x.detach().clone() for x in eye.adapters.read_each(side.modality, side.kind, side.shape, rows)]
    where = torch.tanh(torch.randn(before[0].size(1)))
    said = eye.adapters.align(side.modality, side.kind, side.shape, rows, where)
    assert set(said) == set(keys)
    after = eye.adapters.read_each(side.modality, side.kind, side.shape, rows)
    assert all(not torch.allclose(a, b) for a, b in zip(after, before))  # each moved, on its own lesson
    both = eye.adapters.read(side.modality, side.kind, side.shape, rows)
    assert torch.allclose(both, torch.stack(after).mean(0))


def _run(record, measure, on_step, off_step, classes=("a", "b")):
    held = {c: 0.5 for c in classes}
    for turn in range(16):
        on = MeasureChooser(record).settings()[measure]
        for c in classes:
            held[c] += (on_step[c] if on else off_step[c]) + (0.001 if turn % 3 else 0.0)
        MeasureChooser(record).noted(dict(held))
        if record["measures"]["trying"] != measure:
            return


def test_a_measure_is_kept_while_it_helps_and_dropped_when_it_hurts():
    record = {}
    assert MeasureChooser(record).state["trying"] == MEASURES[0]
    _run(record, MEASURES[0], {"a": 0.02, "b": 0.02}, {"a": -0.01, "b": -0.01})
    assert record["measures"]["on"][MEASURES[0]] is True and record["measures"]["trying"] == MEASURES[1]
    _run(record, MEASURES[1], {"a": -0.02, "b": -0.02}, {"a": 0.01, "b": 0.01})
    assert record["measures"]["on"][MEASURES[1]] is False and record["measures"]["trying"] == MEASURES[2]
    assert [d["measure"] for d in record["measures"]["decided"]] == list(MEASURES[:2])


def test_a_measure_that_helps_on_average_but_hurts_one_class_is_dropped():
    record = {}
    _run(record, MEASURES[0], {"a": 0.08, "b": -0.02}, {"a": -0.01, "b": 0.01})
    decided = record["measures"]["decided"][-1]
    assert decided["gap"] > 0 and decided["hurt"] == ["b"] and record["measures"]["on"][MEASURES[0]] is False


def test_the_other_classes_are_opposite_neutral_or_graded_by_how_alike_they_read():
    eye = Eye(slots=4, device="cpu")
    part = _Part(eye, ["cat", "dog", "truck"])
    for c in part.classes:
        eye.define(part.concept(c), c, "test")
    measures = PictureMeasures(part)
    assert measures.others("cat", {"neutral": False, "graded": False}) == {"dog": -1.0, "truck": -1.0}
    assert measures.others("cat", {"neutral": True, "graded": False}) == {"dog": 0.0, "truck": 0.0}
    eye.readings = lambda taken, names, part=None: ({"pics: dog": 0.6, "pics: truck": -0.6}, None)
    graded = measures.others("cat", {"neutral": False, "graded": True}, taken=object())
    assert graded["dog"] == 0.0 and -1.0 <= graded["truck"] < graded["dog"]


class _Warp:
    """Stand-in for WarpEye: the part's record, its kept set, and pieces of the Eye's heads."""

    def __init__(self, eye):
        self.eye, self.parts, self.pending = eye, {"pics": {}}, {"pics": []}

    def piece(self, array, modality, not_dehydrated=False):
        # Changed by BUILD_LOG 2828: the real WarpEye.piece takes not_dehydrated (BUILD_LOG 2512); the stand-in too.
        return self.eye.heads.take(modality, np.asarray(array), Metadata(modality))

    def keep(self, part, array, modality, label, weight=1.0, rows=None):
        self.pending[part].append((array, modality, label, weight, rows))


class _Part:
    def __init__(self, eye, classes=("cat", "dog"), kind=IMAGE):
        self.warp, self.eye, self.name, self.classes, self.kind = _Warp(eye), eye, "pics", list(classes), kind

    def concept(self, label):
        return f"{self.name}: {label}"


def test_a_picture_lesson_shows_the_copies_and_teaches_both_reads_and_marks_rows_stale():
    eye = Eye(slots=4, device="cpu")
    part = _Part(eye)
    part.warp.pending["pics"].append((_picture(9), "picture", "dog", 1.0, torch.zeros(1, 4)))
    said = PictureMeasures(part).lesson(_picture(), "picture", "cat", 1.0)
    on = said["on"]
    assert on == PictureMeasures(part).chooser().settings()
    kept = part.warp.pending["pics"]
    assert said["shown"] == (6 if on["shown"] else 0) and len(kept) == 1 + said["shown"]
    assert all(k[2] == "cat" for k in kept[1:])
    assert said["aligned"] == (1 if on["own"] else 0) + (6 if on["agree"] else 0)
    assert all(k[4] is None for k in kept)  # adapters moved: every kept row is read again


def test_every_part_is_taught_by_the_measures_its_kind_can_use():
    assert measures_for(IMAGE) == PICTURE_MEASURES and measures_for(VECTOR) == OTHER_MEASURES
    assert "shown" not in OTHER_MEASURES and "balance" in OTHER_MEASURES
    eye = Eye(slots=4, device="cpu")
    part = _Part(eye, kind=VECTOR)
    record = part.warp.parts["pics"]
    chooser = PictureMeasures(part).chooser()
    assert tuple(record["measures"]["list"]) == OTHER_MEASURES and chooser.state["trying"] == OTHER_MEASURES[0]


def test_balance_makes_every_class_weigh_the_same_and_keeps_the_total():
    eye = Eye(slots=4, device="cpu")
    part = _Part(eye, kind=VECTOR)
    measures = PictureMeasures(part)
    per_row = [("a", 1.0)] * 6 + [("b", 1.0)] * 2
    record = part.warp.parts["pics"]
    measures.chooser()
    record["measures"]["on"]["balance"] = True
    record["measures"]["trying"] = "own"
    out = measures.balanced(per_row)
    weight = {c: sum(w for l, w in out if l == c) for c in ("a", "b")}
    assert abs(weight["a"] - weight["b"]) < 1e-9 and abs(sum(w for _, w in out) - 8.0) < 1e-9
    record["measures"]["on"]["balance"] = False
    assert measures.balanced(per_row) == per_row
