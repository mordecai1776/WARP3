# WARP3/warp2/work/side/tests/test_raw_concepts_are_learned_in_the_dehydrated_form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_raw_concepts_are_learned_in_the_dehydrated_form.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (RawFromWebTags, EyeStep._retrain_owed_raw);
#              projects/behemoth_eye/eye/eye.py (RAW_MADE), eye/tensegrity/trainable.py; torch.
#  Description:
#    BUILD_LOG 2636. A raw concept is learned from a confirmed picture's web-tag pieces: a name with no concept
#    becomes a synthetic pair first; the pieces are trained with made ones by tensegrity training; out of time,
#    as one weighted block. The retraining of owed raw concepts runs again though the Eye's array picture part
#    is set aside, because it no longer gives the Eye an array.
#  User intention (Andrew, 2026-09-19): "Raw concept training: one raw example plus synthetic data"; 2026-12-03
#    23:01: "do not leave things like that form not on".
# ============================================================================
"""Raw concepts are learned from web tags through the door, by tensegrity, or as a block when time runs out."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

pytest.importorskip("torch")

from projects.behemoth_eye.eye.eye import RAW_MADE  # noqa: E402
from projects.behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired  # noqa: E402
from warp2.work.side.eye import EyeStep, RawFromWebTags  # noqa: E402


class _Eye:
    """Intention: a stand-in Eye that writes down what it was asked to do."""

    def __init__(self, out_of_time: bool = False) -> None:
        self.out_of_time, self.did = out_of_time, []
        self.concepts = SimpleNamespace(pairs={}, add_synthetic=self._add)
        self.concept_activation = SimpleNamespace(join=lambda name: self.did.append(("joined", name)))
        self.growth = SimpleNamespace(record=lambda *said: self.did.append(("growth", said[0])))

    def named(self, name: str) -> str:
        return str(name).lower()

    def _add(self, name: str, by: str):
        self.concepts.pairs[name] = True
        self.did.append(("synthetic", name))
        return SimpleNamespace(name=name)

    def train_set(self, name, pieces, made=0, seconds=0.0):
        if self.out_of_time:
            raise TrainingBudgetExpired("no time")
        self.did.append(("map", name, len(pieces), made, seconds))
        return {"goal_before": 0.7, "goal_after": 0.5, "how": "map"}

    def block_set(self, name, pieces, made=0):
        self.did.append(("block", name, len(pieces), made))
        return {"goal_before": 0.7, "goal_after": 0.6, "how": "block"}


class _Warp:
    """Intention (BUILD_LOG 2707): the warp's door as the raw round uses it - each window looked at with its name on
    it, written down."""

    def __init__(self, eye) -> None:
        """Intention: the stand-in Eye the looks are written down on."""
        self.eye = eye

    def look_many(self, piece, names) -> dict:
        """Intention: one window looked at with its names on it - written down, one hidden concept said made."""
        self.eye.did.append(("looked", piece, tuple(names)))
        return {"made": ["hidden 1"]}


class _Raw(RawFromWebTags):
    """Intention: the picture's pieces handed in, so no picture or book is read."""

    def pieces(self, path) -> list:
        return ["window one", "window two"]


def test_a_new_name_becomes_a_synthetic_pair_then_its_pieces_are_trained_by_the_map():
    """Intention: every window is a piece that is it; made ones are asked for; the turn's seconds are passed on."""
    eye = _Eye()
    said = _Raw(None, _Warp(eye), eye).learn("Basketball", "x.png", "a person's confirmed reference", seconds=9.0)
    assert said["how"] == "map" and said["looked"] == 2 and said["made_by_looks"] == 2
    # Intention (BUILD_LOG 2707): each window is looked at by the whole Eye with the name on it first, then the map.
    assert eye.did == [("synthetic", "basketball"), ("joined", "basketball"), ("growth", "synthetic"),
                       ("looked", "window one", ("basketball",)), ("looked", "window two", ("basketball",)),
                       ("map", "basketball", 2, RAW_MADE, 9.0)]


def test_out_of_time_the_pieces_are_taught_as_one_block():
    """Intention: the turn still teaches when the map cannot finish."""
    eye = _Eye(out_of_time=True)
    eye.concepts.pairs["basketball"] = True
    said = _Raw(None, _Warp(eye), eye).learn("basketball", "x.png", "a person", seconds=0.1)
    assert said["how"] == "block" and eye.did[-1] == ("block", "basketball", 2, RAW_MADE)


def test_owed_raw_concepts_are_retrained_though_the_array_picture_part_is_set_aside(monkeypatch):
    """Intention: the owed retrain reads its rows again - it gives the Eye web tags now, not an array."""
    from warp2.work.side import eye as eye_step
    eye = _Eye()
    rows = [{"subject": "League", "path": "x.png"}]
    monkeypatch.setattr(eye_step, "RawFromWebTags", _Raw)
    paid = []
    warp = SimpleNamespace(eye=eye, set_aside=SimpleNamespace(names=lambda: {"pictures"}),
                           look_many=_Warp(eye).look_many,
                           used_by_master=SimpleNamespace(paid=lambda name, **how: paid.append(name)))
    step = SimpleNamespace(shared=SimpleNamespace(state=None), _owed_raw_row=lambda w: rows.pop() if rows else None,
                           _raw_seconds=lambda w, left: 1.0, _raw_measured=lambda seconds, knowledge: None,
                           _raw_round_kept=lambda given, seconds, knowledge: None)
    eye.within = lambda seconds: __import__("contextlib").nullcontext()
    said = {}
    EyeStep._retrain_owed_raw(step, warp, eye, said, 10.0, __import__("time").monotonic())
    assert paid == ["league"] and said["retrained_after_master_use_count"] == 1
