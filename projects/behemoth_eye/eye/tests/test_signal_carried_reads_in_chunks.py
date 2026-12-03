# WARP3/projects/behemoth_eye/eye/tests/test_signal_carried_reads_in_chunks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_signal_carried_reads_in_chunks.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/signal_carried.py (SignalCarried, CHUNK_ROWS),
#              eye/space.py (names_vector, SPACE_WIDTH); torch.
#  Description:
#    BUILD_LOG 924. The muse-464 check reads each look again with one
#    sub-concept tag left out. Live on 2026-10-29 one picture made 3.9
#    million such rows at once (7.8 GB) and the runner grew past 28 GB.
#    These tests hold the check to CHUNK_ROWS rows per read, and show the
#    book (readers, reads, moved) comes out exactly as reading them all at
#    once did. They fail on the old code (one read of every row).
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

PAIRS = {"cat": 1, "cat paw": 1, "cat ear": 1, "cat tail": 1}


class _Reader:
    """A stand-in pair: its answer depends on the tag part; it notes how many rows each read had."""

    def __init__(self) -> None:
        self.sizes: list = []

    def strength(self, inputs, aside=True):
        self.sizes.append(int(inputs.shape[0]))
        return torch.tanh(inputs[:, -SPACE_WIDTH:].abs().sum(dim=1) * 0.37 + inputs[:, 0])


def _looks(count: int):
    """Intention: `count` looks, each with three sub-concept tags at amounts that differ by look."""
    seen, rows = [], []
    for i in range(count):
        present = {"cat paw": 0.1 + (i % 7) * 0.05, "cat ear": 0.2 + (i % 5) * 0.03, "cat tail": 0.3}
        seen.append((None, present))
        rows.append(torch.cat([torch.tensor([float(i % 11) / 11.0, 1.0, 0.5, 0.0]), names_vector(present)]))
    return torch.stack(rows), seen


def _all_at_once(reader, concept, inputs, where, seen):
    """Intention: the old way, kept here as the reference — every row read in one go."""
    book: dict = {}
    rows, whose, base = [], [], []
    for i in where:
        present = seen[i][1]
        for name, amount in present.items():
            if name == reader or abs(float(amount)) <= 0.0 or not signal_carried.is_subconcept(name, PAIRS):
                continue
            rest = {k: v for k, v in present.items() if k != name}
            tag = names_vector(rest)
            rows.append(torch.cat([inputs[i, :inputs.shape[1] - tag.shape[0]], tag]))
            whose.append(name)
            base.append(i)
    before = concept.strength(inputs[base], aside=False)
    after = concept.strength(torch.stack(rows), aside=False)
    for name, a, b in zip(whose, before.tolist(), after.tolist()):
        entry = book.setdefault(name, [0, 0.0])
        entry[0] += 1
        entry[1] += abs(float(a) - float(b))
    return book


def test_no_read_holds_more_than_chunk_rows(monkeypatch):
    """Intention: with many looks, every read is at most CHUNK_ROWS rows (the old code read all 3 x 50 rows at once)."""
    monkeypatch.setattr(signal_carried, "CHUNK_ROWS", 16, raising=False)
    inputs, seen = _looks(50)
    reader = _Reader()
    SignalCarried().heard("cat", reader, inputs, list(range(50)), seen, PAIRS)
    assert reader.sizes, "nothing was read"
    assert max(reader.sizes) <= 16
    assert sum(reader.sizes) == 2 * 150


def test_the_book_is_the_same_as_reading_all_at_once(monkeypatch):
    """Intention: chunked reads give the same readers, reads and moved as one read of everything."""
    monkeypatch.setattr(signal_carried, "CHUNK_ROWS", 7, raising=False)
    inputs, seen = _looks(40)
    where = list(range(0, 40, 1))
    book = SignalCarried()
    book.heard("cat", _Reader(), inputs, where, seen, PAIRS)
    expected = _all_at_once("cat", _Reader(), inputs, where, seen)
    assert set(book.book) == set(expected)
    for name, (reads, moved) in expected.items():
        assert book.book[name].reads == reads
        assert abs(book.book[name].moved - moved) < 1e-9
        assert book.book[name].readers == {"cat"}


def test_the_cap_is_a_few_thousand_rows():
    """Intention: the live cap keeps one chunk of 512-wide rows near 8 MB, far from the 7.8 GB seen."""
    assert 0 < signal_carried.CHUNK_ROWS <= 8192
