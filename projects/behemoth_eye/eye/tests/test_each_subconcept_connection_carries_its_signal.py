# WARP3/projects/behemoth_eye/eye/tests/test_each_subconcept_connection_carries_its_signal.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_each_subconcept_connection_carries_its_signal.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/signal_carried.py, eye/space.py, eye/eye.py (Eye.see,
#              Seen.carried); torch.
#  Description:
#    The muse-464 check: when a pair fires where a sub-concept's tag sits,
#    the same look is read again with only that tag left out, and how far
#    the answer moved is what the connection carried. A reader that uses the
#    tag shows a move; a reader blind to it shows none, and a sub-concept
#    that fired with no move anywhere is named silent. Every look the Eye
#    takes now says, per sub-concept, what its connection carried.
#    (muse-614, BUILD_LOG 685) A parent that fired in the same cycle as its
#    sub-concept, or earlier, is named: it cannot read that sub-concept in
#    the same cascade. A parent that fires in a later cycle can.
#  User intention (Andrew, muse-464, 2026-10-23): "We also need to make sure
#    that the subconcept network systems connects in a way that works."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.signal_carried import SignalCarried, is_subconcept  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, names_vector  # noqa: E402

PAIRS = {"cat": 1, "cat paw": 1, "tree": 1}


class _Reader:
    """A stand-in pair: its answer is the size of the tag part of its input, or nothing if blind."""

    def __init__(self, blind: bool = False) -> None:
        self.blind, self.asides = blind, []

    def strength(self, inputs, aside=True):
        self.asides.append(aside)
        if self.blind:
            return torch.zeros(inputs.shape[0])
        return torch.tanh(inputs[:, -SPACE_WIDTH:].abs().sum(dim=1))


def _row(present):
    return torch.cat([torch.ones(4), names_vector(present)]).reshape(1, -1)


def test_the_naming_rule_finds_sub_concepts_only():
    """Intention: "cat paw" is a sub-concept of "cat"; "cat" and "tree" are not sub-concepts."""
    assert is_subconcept("cat paw", PAIRS)
    assert not is_subconcept("cat", PAIRS)
    assert not is_subconcept("tree", PAIRS)


def test_a_reader_that_uses_the_tag_shows_the_signal_carried():
    """Intention: leaving the sub-concept's tag out moves the reader; only measuring reads are made."""
    present = {"cat paw": 0.8, "tree": 0.3}
    book, reader = SignalCarried(), _Reader()
    book.fired("cat paw", PAIRS)
    book.heard("cat", reader, _row(present), [0], [(None, present)], PAIRS)
    got = book.summary()["cat paw"]
    assert got["fired"] and got["readers"] == ["cat"] and got["reads"] == 1
    assert got["moved"] > 0.0 and got["carries"]
    assert "tree" not in book.summary()  # not a sub-concept, not measured
    assert reader.asides and all(a is False for a in reader.asides)
    assert book.silent() == []


def test_a_sub_concept_that_moves_nothing_is_named_silent():
    """Intention: fired, read, but the reader is blind to it: the connection does not carry."""
    present = {"cat paw": 0.8}
    book = SignalCarried()
    book.fired("cat paw", PAIRS)
    book.heard("cat", _Reader(blind=True), _row(present), [0], [(None, present)], PAIRS)
    assert book.summary()["cat paw"]["carries"] is False
    assert book.silent() == ["cat paw"]


def test_every_look_says_what_each_sub_concept_carried():
    """Intention: Eye.see returns the cascade's book (a dict per sub-concept), even when it is empty."""
    eye = Eye(slots=2, device="cpu")
    for name in ("cat", "cat paw"):
        eye.define(name, f"the {name}", "test")
    data, meta = eye.heads.readers[WEB].read({"fur": 1.0, "paw": 1.0})
    seen = eye.see(eye.heads.take(WEB, data, meta), quiet=True)
    assert isinstance(seen.carried, dict)
    for record in seen.carried.values():
        # BUILD_LOG 937: "places" — every place it could have been read on.
        # 2026-11-26 (BUILD_LOG 2279): "sampled" is in every record (signal_carried.py as_dict) - this check only
        # passed while nothing fired on a new Eye; with each pair's own activation node something does.
        assert set(record) == {"fired", "readers", "reads", "places", "sampled", "moved", "carries",
                               "parents_fired_first"}


def test_a_parent_that_fired_first_is_named_and_cannot_be_served():
    """Intention (muse-614): parent fired in cycle 0, sub-concept in cycle 1 — the parent is named as fired first."""
    book = SignalCarried()
    book.fired("cat", PAIRS, 0)
    book.fired("cat paw", PAIRS, 1)
    assert book.summary()["cat paw"]["parents_fired_first"] == ["cat"]
    assert book.parent_unserved() == ["cat paw"]


def test_a_parent_in_the_same_cycle_is_fired_first_too():
    """Intention: tags put on in a cycle are read only from the next cycle, so the same cycle counts as too early."""
    book = SignalCarried()
    book.fired("cat paw", PAIRS, 2)
    book.fired("cat", PAIRS, 2)
    assert book.parent_unserved() == ["cat paw"]


def test_a_parent_firing_in_a_later_cycle_can_be_served():
    """Intention: sub-concept first, parent in a later cycle — not named; a parent that never fired is not named either."""
    book = SignalCarried()
    book.fired("cat paw", PAIRS, 0)
    book.fired("cat", PAIRS, 1)
    assert book.summary()["cat paw"]["parents_fired_first"] == []
    assert book.parent_unserved() == []
    other = SignalCarried()
    other.fired("cat paw", PAIRS, 0)
    assert other.parent_unserved() == []
