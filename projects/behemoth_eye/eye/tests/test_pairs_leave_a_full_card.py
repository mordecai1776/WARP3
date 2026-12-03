# WARP3/projects/behemoth_eye/eye/tests/test_pairs_leave_a_full_card.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_pairs_leave_a_full_card.py
#  Used by   : pytest (or the plain runner).
#  Uses      : projects/behemoth_eye/eye/keeping.py (make_room, release, the
#              deferred load), eye/concepts.py (ConceptPair._used); torch.
#  Description:
#    When the card holds more than its own size, the concept pair used
#    longest ago leaves it — written first when it learned since, so nothing
#    is lost — and is read back from its file when next used. A stand-in
#    measure counts pairs in place of bytes, so this runs on a processor.
#  User intention (Andrew): the Eye grows to many concepts on one card; only
#    what is used is loaded. 2026-10-16 standing grant: get everything in
#    working order (build log 319: train_eye out of card memory, 13.91 GiB
#    held on an 8 GiB card).
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.concepts import CONCEPT_INPUT  # noqa: E402


def _saved_eye(names="abcd"):
    """Intention: an Eye saved and read back, so every pair waits on disk as the warp's do."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    return keeping.load(home / "eye.pt", "cpu"), home / keeping.PAIRS


def _card_of(eye, size):
    """Intention: a stand-in card — what it holds is how many pairs are in memory; its size is `size`."""
    return lambda device: (sum(c.peek_pair() is not None for c in eye.concepts.pairs.values()), size)


def test_the_pair_used_longest_ago_leaves_and_keeps_what_it_learned():
    """Intention: over the card's size, the oldest pair goes; it learned since it was written, and that is kept."""
    eye, folder = _saved_eye()
    pairs = eye.concepts.pairs
    pairs["a"].learn(torch.randn(4, CONCEPT_INPUT), [True, False, True, False])
    learned = keeping._fingerprint(pairs["a"].pair)
    pairs["b"].pair, pairs["c"].pair
    gone = keeping.make_room(eye, folder, "cpu", measure=_card_of(eye, 2))
    assert gone == ["a"]
    assert pairs["a"].peek_pair() is None
    assert pairs["b"].peek_pair() is not None and pairs["c"].peek_pair() is not None
    assert keeping._fingerprint(pairs["a"].pair) == learned


def test_a_pair_in_use_now_is_the_last_to_go():
    """Intention: a pair used again is marked again, so the next oldest goes first."""
    eye, folder = _saved_eye()
    pairs = eye.concepts.pairs
    pairs["a"].pair, pairs["b"].pair, pairs["c"].pair, pairs["a"].pair
    assert keeping.make_room(eye, folder, "cpu", measure=_card_of(eye, 2)) == ["b"]


def test_reading_a_pair_back_makes_room_first():
    """Intention: the deferred load itself lets the oldest pair go, before it reads, when the card is over its size."""
    eye, _ = _saved_eye()
    pairs = eye.concepts.pairs
    old = keeping.card
    keeping.card = _card_of(eye, 2)
    try:
        pairs["a"].pair, pairs["b"].pair, pairs["c"].pair
        assert all(pairs[n].peek_pair() is not None for n in "abc")
        pairs["d"].pair
        assert pairs["a"].peek_pair() is None
        assert all(pairs[n].peek_pair() is not None for n in "bcd")
    finally:
        keeping.card = old


def test_the_card_is_not_emptied_when_letting_go_does_not_help():
    """Intention: when what the card holds does not fall (something else holds the memory), one pair goes and it stops."""
    eye, folder = _saved_eye()
    pairs = eye.concepts.pairs
    pairs["a"].pair, pairs["b"].pair, pairs["c"].pair
    assert keeping.make_room(eye, folder, "cpu", measure=lambda device: (10, 2)) == ["a"]
    assert pairs["b"].peek_pair() is not None and pairs["c"].peek_pair() is not None


def test_off_the_card_nothing_leaves():
    """Intention: on a processor, while this process is within the machine's memory, every pair stays (build log 320)."""
    eye, folder = _saved_eye()
    eye.concepts.pairs["a"].pair
    assert keeping.make_room(eye, folder, "cpu") == []
    assert eye.concepts.pairs["a"].peek_pair() is not None
