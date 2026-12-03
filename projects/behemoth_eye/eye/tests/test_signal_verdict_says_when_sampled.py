# WARP3/projects/behemoth_eye/eye/tests/test_signal_verdict_says_when_sampled.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_signal_verdict_says_when_sampled.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/signal_carried.py (SignalCarried), eye/errors/error_concept.py (MEASURE),
#              eye/space.py (names_vector, SPACE_WIDTH); torch.
#  Description:
#    BUILD_LOG 943. Since 937/938 a connection is read on a share of its
#    places. The record now says so: `sampled` is True when reads < places,
#    False when every place was read. Fails on the old code (no `sampled`).
#  User intention (Andrew, muse-464, 2026-10-23): "We also need to make sure
#    that the subconcept network systems connects in a way that works."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.signal_carried import SignalCarried  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, names_vector  # noqa: E402

PAIRS = {"cat": 1, "cat paw": 1}


class _Reader:
    """Intention: a stand-in pair whose strength follows its tag reading."""

    def strength(self, inputs, aside=True):
        """Intention: answers from the tag part of the row."""
        return torch.tanh(inputs[:, -SPACE_WIDTH:].abs().sum(dim=1))


def _book(count: int) -> SignalCarried:
    """Intention: a book where "cat paw" sat on `count` places and "cat" read them."""
    rows = [torch.cat([torch.ones(4), names_vector({"cat paw": 0.5})]) for _ in range(count)]
    seen = [(None, {"cat paw": 0.5}) for _ in range(count)]
    book = SignalCarried()
    book.fired("cat paw", PAIRS)
    book.heard("cat", _Reader(), torch.stack(rows), list(range(count)), seen, PAIRS)
    return book


def test_a_verdict_on_a_share_of_places_says_sampled(monkeypatch):
    """Intention: 400 places, a share of 40 measured: the record says sampled."""
    from behemoth_eye.eye.errors import error_concept  # noqa: E402
    monkeypatch.setattr(error_concept, "MEASURE", 40)
    got = _book(400).summary()["cat paw"]
    assert got["reads"] < got["places"] and got["sampled"] is True


def test_a_verdict_on_every_place_is_not_sampled(monkeypatch):
    """Intention: when the share covers every place, the record says not sampled."""
    from behemoth_eye.eye.errors import error_concept  # noqa: E402
    monkeypatch.setattr(error_concept, "MEASURE", 1000)
    got = _book(10).summary()["cat paw"]
    assert got["reads"] == got["places"] == 10 and got["sampled"] is False
