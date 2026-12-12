# WARP3/warp2/decide/tests/test_putting_the_eye_down_frees_the_deciders_part.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/decide/tests/test_putting_the_eye_down_frees_the_deciders_part.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/decide/{registry,decider}.py, warp2/models/free_card.py
#              (_put_down_the_eye). A stand-in Eye and part, so no torch.
#  Description:
#    BUILD_LOG 2890. Putting the Eye down to give memory back must free it:
#    the decision points held their parts of the Eye, a part holds its Eye,
#    so the old code freed nothing (do_work grew the runner 28 GB and gave
#    back 0 MB on 2026-12-12). Now the deciders let go too, keep their open
#    decisions, and come back from the saved Eye when next asked.
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if
#    it doesn't have enough, it needs to adjust."
# ============================================================================
from __future__ import annotations

import gc
import sys
import types
import weakref

import warp2.decide.decider as decider_module
from warp2.decide import Decisions
from warp2.models.free_card import _put_down_the_eye


class _Eye:
    """Intention: stands in for the WARP's Eye - the big thing that must be freed."""

    unsaved = False


class _Model:
    """Intention: stands in for DecisionModel - a part whose `pair.warp` is the open Eye, as the real part's is."""

    made = 0

    def __init__(self, point, choices, state=None, fresh=True) -> None:
        """Intention: the part of whichever Eye is open now (the stand-in registry), as EyeBook.pair gives."""
        _Model.made += 1
        self.choices = tuple(choices)
        self.pair = types.SimpleNamespace(warp=_opened().setdefault("eye", _Eye()))
        self.taught = 0
        self.ready = True

    def kept(self) -> dict:
        """Intention: nothing kept beside the part, so replay teaches the ledger again."""
        return {}

    def mark(self, kept) -> None:
        """Intention: nothing to write beside a stand-in part."""

    def probabilities(self, features) -> dict:
        """Intention: every choice alike."""
        return {c: 1.0 / len(self.choices) for c in self.choices}

    def learn(self, features, outcome, live=False) -> None:
        """Intention: counted only."""
        self.taught += 1


_REGISTRY: dict = {}


def _opened() -> dict:
    """Intention: the stand-in for warp_eye._registry - the Eyes open in this process."""
    return _REGISTRY


def _with_stand_ins(monkeypatch) -> None:
    """Intention: the stand-in Eye module loaded, and the decider making stand-in parts."""
    _REGISTRY.clear()
    module = types.ModuleType("projects.behemoth_eye.eye.warp_eye")
    module._registry = _opened
    monkeypatch.setitem(sys.modules, "projects.behemoth_eye.eye.warp_eye", module)
    monkeypatch.setattr(decider_module, "DecisionModel", _Model)


def test_putting_the_eye_down_frees_it_even_while_a_decider_was_using_it(tmp_path, monkeypatch):
    """Intention: after the Eye is put down, nothing of the decision points keeps it alive."""
    _with_stand_ins(monkeypatch)
    point = Decisions(tmp_path).get("will_pass", ("yes", "no"))
    point.ask({"kind:build": 1.0}, {"yes": 0.5, "no": 0.5})
    eye = weakref.ref(_REGISTRY["eye"])
    assert _put_down_the_eye(save=True) is True
    gc.collect()
    assert eye() is None, "the decider still holds the Eye that was put down"


def test_a_decider_let_go_keeps_its_open_decisions_and_comes_back(tmp_path, monkeypatch):
    """Intention: a decision asked before the Eye was put down is still settled after, and learned from."""
    _with_stand_ins(monkeypatch)
    point = Decisions(tmp_path).get("will_pass", ("yes", "no"))
    asked = point.ask({"kind:build": 1.0}, {"yes": 0.5, "no": 0.5})
    _put_down_the_eye(save=True)
    assert point.model is None
    point.settle(asked["id"], "yes")
    assert point.model is not None and point.model.taught == 1
    assert asked["id"] not in point.open
    assert set(point.ask({"kind:build": 1.0}, {"yes": 0.5, "no": 0.5})["probabilities"]) == {"yes", "no"}
