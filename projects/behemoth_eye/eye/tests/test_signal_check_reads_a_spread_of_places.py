# WARP2/projects/behemoth_eye/eye/tests/test_signal_check_reads_a_spread_of_places.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_signal_check_reads_a_spread_of_places.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/signal_carried.py (SignalCarried, reads_for, spread), eye/errors/error_concept.py (MEASURE),
#              eye/space.py (names_vector, SPACE_WIDTH); torch.
#  Description:
#    BUILD_LOG 937. The muse-464 check read every place a sub-concept's tag
#    sat on, again, for every pair that fired there: about 3.9 million
#    extra reads on one full-size picture, and the picture step went from
#    about 660 s to 1,440-1,570 s. Each connection (one reader, one
#    sub-concept) is now read on Andrew's measuring share of its places, spread
#    evenly, and the book keeps how many places it had in all. A connection
#    that carries still shows it; a blind reader still shows silent. These
#    tests fail on the old code (every place read; no `places`).
#  User intention (Andrew, muse-464, 2026-10-23): "We also need to make sure
#    that the subconcept network systems connects in a way that works."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import signal_carried  # noqa: E402
from behemoth_eye.eye.signal_carried import SignalCarried  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, names_vector  # noqa: E402

PAIRS = {"cat": 1, "cat paw": 1, "cat ear": 1}


class _Reader:
    """A stand-in pair that counts every row it reads; blind ones answer nothing."""

    def __init__(self, blind: bool = False) -> None:
        self.blind, self.rows = blind, 0

    def strength(self, inputs, aside=True):
        self.rows += int(inputs.shape[0])
        if self.blind:
            return torch.zeros(inputs.shape[0])
        return torch.tanh(inputs[:, -SPACE_WIDTH:].abs().sum(dim=1))


def _looks(count: int):
    """Intention: `count` looks, each with two sub-concept tags."""
    seen, rows = [], []
    for i in range(count):
        present = {"cat paw": 0.4 + (i % 3) * 0.1, "cat ear": 0.3}
        seen.append((None, present))
        rows.append(torch.cat([torch.ones(4), names_vector(present)]))
    return torch.stack(rows), seen


def test_each_connection_reads_andrews_share_of_its_places(monkeypatch):
    """Intention (BUILD_LOG 938): 500 places, two sub-concepts, the lesson measure pinned to 100 of 500 places:
    each connection is read on 100 places (x2: with and without), never on all 500."""
    from behemoth_eye.eye.errors import error_concept  # noqa: E402 — the path this file imports the Eye by
    monkeypatch.setattr(error_concept, "MEASURE", 100)
    inputs, seen = _looks(500)
    reader, book = _Reader(), SignalCarried()
    book.heard("cat", reader, inputs, list(range(500)), seen, PAIRS)
    assert reader.rows == 2 * 2 * 100
    for name in ("cat paw", "cat ear"):
        got = book.summary()[name]
        assert got["reads"] == 100 and got["places"] == 500


def test_the_reads_are_andrews_measuring_share_of_the_picture(monkeypatch):
    """Intention: a connection found on half a picture's places gets half of MEASURE; a tiny one is read at least once;
    one found on fewer places than its share is read on all of them."""
    from behemoth_eye.eye.errors import error_concept  # noqa: E402 — the path this file imports the Eye by
    monkeypatch.setattr(error_concept, "MEASURE", 20000)
    assert signal_carried.reads_for(262654, 262654) == 20000
    assert signal_carried.reads_for(131327, 262654) == 10000
    assert signal_carried.reads_for(3, 262654) == 1
    assert signal_carried.reads_for(5, 10) == 5
    assert signal_carried.reads_for(0, 10) == 0


def test_a_carrying_connection_still_carries_and_a_blind_one_is_silent():
    """Intention: the spread read still finds the signal, and still names a blind connection silent."""
    inputs, seen = _looks(300)
    book = SignalCarried()
    book.fired("cat paw", PAIRS)
    book.heard("cat", _Reader(), inputs, list(range(300)), seen, PAIRS)
    assert book.summary()["cat paw"]["carries"]
    blind = SignalCarried()
    blind.fired("cat paw", PAIRS)
    blind.heard("cat", _Reader(blind=True), inputs, list(range(300)), seen, PAIRS)
    assert blind.silent() == ["cat paw"]


def test_the_spread_runs_from_first_to_last_in_order():
    """Intention: evenly spaced, first and last kept, no repeats; all kept when there are few."""
    got = signal_carried.spread(list(range(1000)), 64)
    assert len(got) == 64 and got[0] == 0 and got[-1] == 999 and got == sorted(set(got))
    assert signal_carried.spread([3, 5], 64) == [3, 5]
