# WARP3/projects/behemoth_eye/eye/tests/test_a_token_that_already_has_a_pair_is_taught_not_made_again.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_token_that_already_has_a_pair_is_taught_not_made_again.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/token_concepts.py (TokenConcepts.spawn).
#  Description:
#    A token a holder still holds, whose own name is ALREADY a pair (made
#    earlier, by the same spelling), is taught to that pair and let go by its
#    holder. It is not made a second time. Before this, the Eye's train_eye
#    turn at 2026-11-11 17:16 UTC died after 597 s with
#    ValueError("there is already a pair for 's5'") (BUILD_LOG 1517).
#  User intention (Andrew, 2026-09-26): "It should try to spawn new concepts
#    from the tokens they see and that should be the concept of that token".
#    One token, one concept.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.token_concepts import TokenConcepts  # noqa: E402


class _Book:
    """Intention: the ConceptBook's rule that one name has one pair, and a holder that still holds the token."""

    def __init__(self):
        self.holder = SimpleNamespace(name="synthetic 4", kind="synthetic", holds={"s5": 3, "s6": 1})
        self.pairs = {"s5": SimpleNamespace(name="s5", kind="synthetic"), "synthetic 4": self.holder}

    def holder_of(self, token):
        return self.holder if token in self.holder.holds else None

    def add_synthetic(self, token, given_by):
        if token in self.pairs:
            raise ValueError(f"there is already a pair for {token!r}")
        self.pairs[token] = SimpleNamespace(name=token, kind="synthetic")
        return self.pairs[token]


def _eye():
    taught, grown = [], []
    eye = SimpleNamespace(
        # Intention (BUILD_LOG 1595c): the stand-in has what the Eye has - a turn clock; None is outside any turn.
        concepts=_Book(), aliases={}, clock=None, concept_hierarchy=SimpleNamespace(spread={}),
        concept_activation=SimpleNamespace(join=lambda name: None),
        named=lambda name: name,
        here_and_away=lambda sides, side, center, span: (["here"], ["away"]),
        teach_looks=lambda name, sides, here, away, tags: taught.append(name),
        growth=SimpleNamespace(record=lambda kind, name, why: grown.append((kind, name))))

    def trial(eye_, role, name, why, change, touched=()):
        """Intention (BUILD_LOG 1531): the change goes through the creation cycle's trial; here one that keeps it."""
        change()
        grown.append((role, name))
        return {"decision": "kept"}
    eye.growth.trial = trial
    return eye, taught, grown


def test_a_token_whose_name_is_already_a_pair_is_taught_to_it_not_made_again(monkeypatch):
    monkeypatch.setattr(TokenConcepts, "_answer", staticmethod(lambda *a, **k: 0.0))
    eye, taught, grown = _eye()
    tag = SimpleNamespace(name="s5", side="left", center=0, span=1)
    made = TokenConcepts().spawn(eye, {}, None, [tag])
    assert made == []
    assert taught == ["s5"]
    assert "s5" not in eye.concepts.holder.holds
    assert sorted(eye.concepts.pairs) == ["s5", "synthetic 4"]
    assert eye.aliases == {}
    assert grown and grown[0][1] == "s5"


def test_a_token_with_no_pair_is_still_made_its_own(monkeypatch):
    monkeypatch.setattr(TokenConcepts, "_answer", staticmethod(lambda *a, **k: 0.0))
    eye, taught, _ = _eye()
    eye.concepts.holder.holds["s7"] = 2
    made = TokenConcepts().spawn(eye, {}, None, [SimpleNamespace(name="s7", side="left", center=0, span=1)])
    assert made == ["s7"] and taught == ["s7"] and "s7" in eye.concepts.pairs
