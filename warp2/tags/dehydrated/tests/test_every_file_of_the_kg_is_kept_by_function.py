# WARP3/warp2/tags/dehydrated/tests/test_every_file_of_the_kg_is_kept_by_function.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_every_file_of_the_kg_is_kept_by_function.py
#  Used by   : pytest.
#  Uses      : warp2/tags/dehydrated/{whole_lane,kept_record}.py, warp2/corpus/
#              convert/kg.py (keep_kg), warp2/equation_book/kept_files.py,
#              warp2/store/store.py, warp2/store/small_kg/build.py.
#  Description:
#    A record held small - its book, its entries, the corpus they are kept in -
#    has every file kept by function in place, and everything reads the same
#    afterwards: the lane's lines, the KG built from it, the store's answers.
#    A file bigger than a chunk is kept as chunks and comes back whole.
#  User intention (Andrew, 2026-11-15 13:59): "All of its files should be
#    stored through ... compression by function."
# ============================================================================
from __future__ import annotations

import os

from warp2.equation_book import kept_files
from warp2.store.small_kg.build import build
from warp2.store.small_kg.layout import record_home
from warp2.store.store import Store, store_home
from warp2.tags.dehydrated.kept_record import keep_record, waiting
from warp2.tags.dehydrated.whole_lane import WholeLane


def test_a_file_bigger_than_a_chunk_comes_back_whole(tmp_path):
    """Intention: a file of several chunks is kept as chunks and read back byte for byte."""
    raw = os.urandom(kept_files.CHUNK) + b"the same again " * (kept_files.CHUNK // 7)
    path = tmp_path / "big.bin"
    path.write_bytes(raw)
    kept_files.write(path, raw)
    assert kept_files.is_kept(path.read_bytes()[:8]) and kept_files.read(path) == raw


def test_the_record_is_kept_by_function_and_reads_the_same(tmp_path, monkeypatch):
    """Intention: every small file of the record kept in place; the lane, the KG built from it and the store's
    answers are the same before and after."""
    import warp2.record.journal as journal
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 30000)
    state = tmp_path / "state"
    store = Store(state)
    for i in range(400):
        store.assert_fact(f"thing:{i % 37}", "derives", f"thing:{(i * 7) % 37}")
        store.assert_fact(f"thing:{i % 37}", "has", attr="note", value=f"said {i}")
    store.flush_repeats()
    tags = store_home(state) / "tags"
    WholeLane(tags, say=lambda _t: None, form=2).run()
    from warp2.corpus.convert.kg import keep_kg
    home = record_home(store_home(state))
    keep_kg(home, say=lambda _t: None)
    lines_before = [line for path in store.lane.files() for line in store.lane._lines_of(path)]
    answers_before = [store.current(subject=f"thing:{i}") for i in range(37)]
    store.close()
    assert waiting(home)
    said = keep_record(home, say=lambda _t: None, workers=1)
    assert said["kept"] and not said["left_in_use"] and not waiting(home)
    again = Store(state)
    assert [line for path in again.lane.files() for line in again.lane._lines_of(path)] == lines_before
    build(state, say=lambda _t: None, workers=1)
    again = Store(state)
    assert again.kg.folded_facts > 0
    assert [again.current(subject=f"thing:{i}") for i in range(37)] == answers_before
