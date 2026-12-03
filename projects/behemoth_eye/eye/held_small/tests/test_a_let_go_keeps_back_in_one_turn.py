# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_let_go_keeps_back_in_one_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_let_go_keeps_back_in_one_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/book.py (TensorBook let_go, _free_all), eye/held_small/kept_back.py (KeptBack.batch);
#              numpy, pytest.
#  Description:
#    Every tensor one let-go frees is kept back in ONE write turn of the kept-back book, not two turns for each tensor
#    (BUILD_LOG 2413: the Eye's save of 1,384 trained pairs took 3,897 s, nearly all of it those turns). Each still
#    reads back the same. If keeping one back fails, none is kept back and none is freed - nothing is lost.
#  User intention (Andrew, 2026-11-23 22:03: "all should be saved so none are lost"); "find out, do not guess".
# ============================================================================
"""A let-go keeps back all it frees in one turn, and all or nothing."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import numpy as np
import pytest

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.kept_back import KeptBack


def _kept_five(home):
    """Intention: a book holding five distinct tensors, each pointed at once, and its kept-back book opened."""
    book = TensorBook(home)
    rng = np.random.default_rng(7)
    values = [rng.standard_normal((16, 8)).astype(np.float32) for _ in range(5)]
    tags = [book.place(v)[0] for v in values]
    book.hold(tags)
    return book, values, tags, book.kept_back()


def test_every_tensor_one_let_go_frees_is_kept_back_in_one_turn(tmp_path):
    book, values, tags, kept = _kept_five(tmp_path / "book")
    turns = []
    took = kept.book.writer_note.took
    kept.book.writer_note.took = lambda *a, **k: (turns.append(1), took(*a, **k))[1]
    assert book.let_go(tags) == 5
    assert len(turns) == 1                                       # one write turn of the kept-back book, not ten
    for tag, value in zip(tags, values):
        assert not book.has(tag)
        assert kept.versions(tag) == 1 and np.array_equal(kept.read(tag, book), value)
    book.close()


def test_a_failed_keep_back_keeps_nothing_back_and_frees_nothing(tmp_path, monkeypatch):
    book, values, tags, kept = _kept_five(tmp_path / "book")
    calls = []
    keep = KeptBack.keep

    def failing(self, row, bytes_):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disk went away")
        return keep(self, row, bytes_)

    monkeypatch.setattr(KeptBack, "keep", failing)
    with pytest.raises(OSError):
        book.let_go(tags)
    monkeypatch.setattr(KeptBack, "keep", keep)
    assert all(book.has(tag) for tag in tags)                    # nothing freed ...
    assert kept.index.execute("SELECT COUNT(*) FROM kept").fetchone()[0] == 0   # ... and nothing half kept back
    assert book.let_go(tags) == 5                                # the counts were rolled back too: it works again
    assert all(np.array_equal(kept.read(t, book), v) for t, v in zip(tags, values))
    book.close()
