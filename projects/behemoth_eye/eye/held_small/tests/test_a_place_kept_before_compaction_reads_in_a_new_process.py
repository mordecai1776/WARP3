# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_place_kept_before_compaction_reads_in_a_new_process.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_place_kept_before_compaction_reads_in_a_new_process.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/book.py (TensorBook), eye/held_small/compact.py (compact, sweep); numpy.
#  Description:
#    A pair's small form (.tags) keeps each tensor's whole place, written before the book was compacted. A process
#    that opens the book AFTER the compaction (and the sweep) must still read that tensor from where it is now - the
#    index is asked for a place on a page compaction retired. Seen 2026-11-22 03:04 UTC on the live Eye: master.pt,
#    painter.pt and others "not read from its small form (the tensor book's page-e2.bin holds 0 of the 32 bytes)",
#    so every pair saved before the compaction fell back to its .pt file.
#  User intention (Andrew, 2026-11-21 19:10): "then do so" - the Eye run from its dehydrated form.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.compact import compact, sweep


def test_a_place_kept_before_compaction_reads_in_a_process_opened_after_it(tmp_path):
    home = tmp_path / "book"
    rng = np.random.default_rng(11)
    writer = TensorBook(home)
    kept = {}
    for k in range(40):
        values = rng.standard_normal((12 + k % 7, 6)).astype(np.float32)
        place = writer.place(values)          # the whole place, as a pair's .tags keeps it on disk
        writer.hold([place[0]])
        kept[place[0]] = (values, place)
    gone = list(kept)[::2]
    writer.let_go(gone)
    for tag in gone:
        del kept[tag]
    compact(writer, say=lambda _line: None)
    sweep(writer, say=lambda _line: None)     # the old pages are taken away
    writer.close()
    later = TensorBook(home)                  # a process started after the compaction
    for tag, (values, place) in kept.items():
        assert np.array_equal(later.at(place), values)
    assert not [p.name for p in home.glob("page-*.bin") if later._retired(p.name)]   # a read made no retired page again
    later.close()
