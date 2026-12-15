# WARP3/projects/behemoth_eye/eye/tests/test_the_company_is_read_again_only_after_a_fire.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_company_is_read_again_only_after_a_fire.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye._company_in); torch.
#  Description:
#    Eye._company_in reads every concept the hierarchy brings as company. It
#    built "what the looks see" (empty.seen_by for every look) again for EVERY
#    concept, even when nothing had fired since the last build, so the same
#    numbers were made hundreds of times per piece. On 2026-11-07 a train_pairs
#    turn ran over 2 h (6x its usual) re-reading its kept set this way after a
#    restart (py-spy: half the time in seen_by). Now the reading is built once
#    and built again only after a concept fires (fires change what is seen), so
#    every concept is read on exactly the same numbers as before (BUILD_LOG 1384).
#  User intention (Andrew, 2026-11-05, "number 2"): the whole company is read,
#    "with no cap on how many" - this keeps every concept, only stops repeats.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


class _Empty:
    """Intention: a token layer that counts its reads and whose reading changes when something is added."""

    def __init__(self) -> None:
        """Intention: nothing added yet, no reads yet."""
        self.reads, self.added = 0, []

    def seen_by(self, look, shape):
        """Intention: what a look sees: its own number plus how many things were added."""
        self.reads += 1
        return torch.full((3,), float(look) + len(self.added)), {}

    def add(self, name, look, shape, size, strength, why, born) -> None:
        """Intention: a fired concept is written in, so later reads see it."""
        self.added.append((name, look))


class _Pair:
    """Intention: a concept pair that remembers what it was shown and fires at the looks it is told to."""

    def __init__(self, fire_at: set) -> None:
        """Intention: which looks it fires at; what it saw."""
        self.fire_at, self.shown = fire_at, []

    def strength(self, inputs, aside=True):
        """Intention: strong at its firing looks, weak elsewhere. Takes `aside` as the real pair does (concepts.py);
        a stand-in keeps nothing aside (BUILD_LOG 2971)."""
        self.shown.append(inputs.clone())
        return torch.tensor([0.9 if i in self.fire_at else -0.9 for i in range(inputs.shape[0])])


def _eye(pairs: dict, company: list):
    """Intention: the smallest stand-in for an Eye that _company_in can run on."""
    return SimpleNamespace(
        concept_hierarchy=SimpleNamespace(company=lambda own, rel: list(company)),
        concept_relations=None,
        prerequisites=SimpleNamespace(tree=lambda n: []),
        concept_activation=SimpleNamespace(shares=lambda s: {}, fires=lambda *a: False),
        concept_cycle=SimpleNamespace(state=lambda *a: None),
        concepts=SimpleNamespace(pairs=pairs),
        settings={"fire_point": 0.5, "activation_point": 0.5})


def _run(pairs: dict, company: list):
    """Intention: one company read over two looks; the empty layer after it."""
    from projects.behemoth_eye.eye.eye import Eye
    empty, looks = _Empty(), [0, 1]
    data = SimpleNamespace(shape=(4,), size=4)
    adapted = torch.zeros(2, 2)
    seen = Eye._company_in(_eye(pairs, company), adapted, empty, looks, data, ["own"], True)
    return seen, empty


def test_nothing_fires_so_the_looks_are_read_once():
    """Intention: three concepts, none fire: the looks are read once (2 reads), not once per concept (6)."""
    pairs = {n: _Pair(set()) for n in ("a", "b", "c")}
    seen, empty = _run(pairs, ["a", "b", "c"])
    assert seen == ["a", "b", "c"]
    assert empty.reads == 2


def test_a_fire_makes_the_next_concept_read_the_new_reading():
    """Intention: b fires at look 0; c is shown the reading WITH b in it, exactly as before the change."""
    pairs = {"a": _Pair(set()), "b": _Pair({0}), "c": _Pair(set())}
    seen, empty = _run(pairs, ["a", "b", "c"])
    assert empty.added == [("b", 0)]
    assert empty.reads == 4
    assert torch.equal(pairs["a"].shown[0], pairs["b"].shown[0])
    assert float(pairs["c"].shown[0][0, 2]) == 1.0 and float(pairs["c"].shown[0][1, 2]) == 2.0


def test_a_concept_without_a_pair_is_skipped_and_costs_no_read():
    """Intention: a company name with no pair is passed over and does not make the looks be read."""
    pairs = {"b": _Pair(set())}
    seen, empty = _run(pairs, ["x", "b", "y"])
    assert seen == ["b"]
    assert empty.reads == 2
