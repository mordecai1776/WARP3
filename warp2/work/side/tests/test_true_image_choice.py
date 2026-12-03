# WARP3/warp2/work/side/tests/test_true_image_choice.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_true_image_choice.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/work/side/true_image_choice.py; (stdlib) types.
#  Description:
#    The well picks its kind by worst times front and nothing is gated: an
#    unproven kind is tried, a kind that does badly comes back, the front
#    kind wins ties, every kind keeps its own place, and an old progress
#    file is carried over.
#  User intention (Andrew, 2026-10-29): "not block it from learning higher
#    concepts just because it hasn't proven something".
# ============================================================================
"""Tests for the well's kind choice."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.side.true_image_choice import (ACTIVATION, HeadErrors, KindChoice, KindErrors, KindWaits,
                                               head_of)

KINDS = ("lens bending", "defocus blur", "colour fringing", "vignetting")
RIGHT = {"right_shown": True, "right_truth": True}
WRONG = {"right_shown": False, "right_truth": True}


def _row(kind, shown, corrected, at, head_right=True, act_right=True, **more):
    """Intention: a kept row — the concept's distances, and the head's answers (right unless said)."""
    return {"why": "lesson", "kind": kind, "off_shown": shown, "off_corrected": corrected, "at": at, "head": "real",
            "head_concept": dict(RIGHT if head_right else WRONG), "activation": dict(RIGHT if act_right else WRONG),
            "learner": more.pop("learner", kind), **more}


def _all_heads_right(kinds, at):
    """Intention: every head learner answered right once at `at`, so none is unmeasured; the kinds' own measure is left
    alone (off_shown 0 — nothing to measure the concept against)."""
    rows = []
    for i, k in enumerate(kinds):
        rows.append(_row(k, 0.0, 0.0, at + i, learner=head_of(k)))
    rows.append(_row(kinds[0], 0.0, 0.0, at + len(kinds), learner=ACTIVATION))
    return rows


def test_a_kind_never_taught_is_tried_before_a_measured_one_behind_it():
    """Intention: unproven is as bad as it gets, so the first untaught kind gets a turn — the well folds out."""
    rows = _all_heads_right(KINDS, 115.0) + [_row("lens bending", 0.04, 0.028, 100.0 + i) for i in range(20)]
    choice = KindChoice(KINDS)
    assert choice.choose({"results": rows}, now=200.0) == "defocus blur"
    # Intention: and when the front kind still does badly (0.9 of the error left), it keeps its turn.
    bad = _all_heads_right(KINDS, 115.0) + [_row("lens bending", 0.04, 0.036, 100.0 + i) for i in range(20)]
    assert choice.choose({"results": bad}, now=200.0) == "lens bending"


def test_the_head_learns_the_same_way_its_parts_are_learners_right_behind_their_kind():
    """Andrew (2026-10-29): "the head should run and learn the same as the concept pair system". The head concept of a
    kind stands right behind the kind; the activation layer last; an unmeasured head part is tried; a head part that
    answers wrong comes back; the lesson goes to one learner and the rest hold still."""
    choice = KindChoice(KINDS)
    assert choice.learners[:3] == ("lens bending", head_of("lens bending"), "defocus blur")
    assert choice.learners[-1] == ACTIVATION
    # Never measured: the head concept of lens bending is tried right after lens bending has shown it can learn.
    rows = [_row("lens bending", 0.04, 0.028, 100.0 + i) for i in range(20)]
    for row in rows:
        row.pop("head_concept"), row.pop("activation")
    assert choice.choose({"results": rows}, now=200.0) == head_of("lens bending")
    assert choice.kind_for(head_of("lens bending"), {"results": rows}, now=200.0) == "lens bending"
    # A head concept answering wrong has error 1 and wins over its kind at 0.7.
    rows = _all_heads_right(KINDS, 115.0) + [_row("lens bending", 0.04, 0.028, 100.0 + i, head_right=False)
                                            for i in range(20)]
    errors = HeadErrors().of(rows, KINDS)
    assert errors[head_of("lens bending")] > 0.9 and errors[ACTIVATION] < 0.1
    assert choice.choose({"results": rows}, now=200.0) == head_of("lens bending")
    # The activation layer takes its lessons from the kinds' own pick.
    assert choice.kind_for(ACTIVATION, {"results": rows}, now=200.0) in KINDS
    # Who learns from a lesson of each learner.
    assert KindChoice.concept_learns("lens bending") and not KindChoice.concept_learns(head_of("lens bending"))
    assert KindChoice.head_learn("lens bending") == "none" and KindChoice.head_learn(head_of("lens bending")) == "concept"
    assert KindChoice.head_learn(ACTIVATION) == "activation" and not KindChoice.concept_learns(ACTIVATION)


def test_a_measured_kind_that_does_badly_comes_back_before_untaught_kinds_far_back():
    """Intention: lens bending doing nothing (ratio 1) at the front outweighs an untaught kind at the back."""
    rows = _all_heads_right(KINDS, 115.0)
    rows += [_row("lens bending", 0.04, 0.04, 100.0 + i) for i in range(20)]
    rows += [_row("defocus blur", 0.04, 0.01, 130.0 + i) for i in range(20)]
    rows += [_row("colour fringing", 0.04, 0.01, 160.0 + i) for i in range(20)]
    choice = KindChoice(KINDS)
    weights = choice.weights({"results": rows}, now=200.0)
    assert weights["lens bending"] > weights["vignetting"]
    assert choice.choose({"results": rows}, now=200.0) == "lens bending"


def test_nothing_is_gated_every_kind_is_a_candidate():
    """Intention: with no results at all, every kind is in the pool and the front kind is picked."""
    choice = KindChoice(KINDS)
    names = [c.name for c in choice.candidates({"results": []}, now=1.0)]
    assert names == list(choice.learners) and all(k in names for k in KINDS)
    assert choice.choose({"results": []}, now=1.0) == "lens bending"


def test_the_error_leaves_out_nothing_to_see_and_the_not_real_head():
    rows = [_row("lens bending", 0.04, 0.02, 1.0), _row("lens bending", 0.0005, 0.002, 2.0, nothing_to_see=True),
            _row("lens bending", 0.04, 0.04, 3.0, head="not real"), _row("lens bending", 0.0, 0.0, 4.0)]
    errors = KindErrors().of(rows, KINDS)
    assert abs(errors["lens bending"] - 0.5) < 1e-9 and errors["defocus blur"] is None


def test_waits_count_from_the_last_lesson_and_never_taught_is_forever():
    rows = [_row("lens bending", 0.04, 0.02, 10.0), _row("lens bending", 0.04, 0.02, 30.0)]
    waits = KindWaits().of(rows, KINDS + (head_of("lens bending"),), now=40.0)
    assert waits["lens bending"] == 10.0 and waits["defocus blur"] == float("inf")
    assert waits[head_of("lens bending")] == float("inf"), "the head concept never learned a row"


def test_each_kind_keeps_its_own_place_and_an_old_file_is_carried_over():
    """Intention: the one place from before is filed under its kind; another kind starts at the front of its ladder."""
    kept = SimpleNamespace(place_of=lambda row: SimpleNamespace(**row), kept_of=lambda p: dict(vars(p)))
    progress = {"place": {"kind": 0, "size": 0, "strength": 6, "frames": 9, "passed": [[0, 0, 0]]}}
    choice = KindChoice(KINDS)
    mine = choice.place_for(progress, "lens bending", kept)
    assert mine.strength == 6 and progress["places"]["lens bending"]["strength"] == 6
    fresh = choice.place_for(progress, "defocus blur", kept)
    assert (fresh.kind, fresh.size, fresh.strength, fresh.frames, fresh.passed) == (1, 0, 0, 0, [])
    choice.keep(progress, SimpleNamespace(kind=1, size=0, strength=2, frames=3, passed=[]), kept)
    assert progress["place"]["strength"] == 2 and progress["places"]["defocus blur"]["strength"] == 2
    assert progress["places"]["lens bending"]["strength"] == 6


def test_competence_is_one_minus_the_mean_error_of_what_is_measured():
    rows = [_row("lens bending", 0.04, 0.02, 1.0), _row("defocus blur", 0.04, 0.04, 2.0)]
    # Intention: the kinds' errors 0.5 and 1.0, the two head concepts' and the activation's 0 (answered right).
    assert abs(KindChoice(KINDS).competence({"results": rows}) - (1.0 - 1.5 / 5)) < 1e-9
    assert KindChoice(KINDS).competence({"results": []}) is None
