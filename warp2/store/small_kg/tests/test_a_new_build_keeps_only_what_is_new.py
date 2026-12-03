# WARP3/warp2/store/small_kg/tests/test_a_new_build_keeps_only_what_is_new.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_a_new_build_keeps_only_what_is_new.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/{build,reuse,layout,pack}.py, warp2/store/store.py,
#              warp2/tags/dehydrated/whole_lane.py.
#  Description:
#    BUILD_LOG 2194. A build of the small KG takes every column the build in
#    use already kept (found by the column's checksum, the kept bytes proven
#    unchanged by theirs) instead of keeping it by function again, and the
#    packs it writes are byte for byte the ones a build keeping everything
#    writes. A kept part changed on disk is not taken; it is kept again.
#  User intention (Andrew, 2026-11-15 13:26): "it's a growing system."
# ============================================================================
from __future__ import annotations

import random
import time

from warp2.store.small_kg.build import build
from warp2.store.small_kg.layout import build_folder, read_layout
from warp2.store.small_kg.reuse import INDEX, index_path
from warp2.store.small_kg.tests.test_the_kg_is_the_dehydrated_tag_one import _write
from warp2.store.store import Store


def _held_small(tmp_path, monkeypatch):
    """Intention: a store written and held small, its originals taken away; the state folder."""
    import warp2.record.journal as journal
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 40000)
    state, keys = tmp_path / "state", []
    store = Store(state)
    _write(store, random.Random(5), 700, keys)
    store.close()
    from warp2.tags.dehydrated.whole_lane import WholeLane
    tags = state / "store" / "tags"
    assert WholeLane(tags, say=lambda _t: None, form=2).run()["done"] >= 2
    for original in (tags / "archive").glob("tags-*.jsonl"):
        original.unlink()
    return state


def _packs(state):
    """Intention: every pack of the build in use, by name, as bytes."""
    return {p.name: p.read_bytes() for p in sorted(build_folder(state / "store").glob("*.pack"))}


def test_the_second_build_takes_every_unchanged_column_and_writes_the_same_packs(tmp_path, monkeypatch):
    """Intention: built twice over the same record, the second build keeps nothing again and its packs are the
    first's, byte for byte; the build's index is cached under its name."""
    state = _held_small(tmp_path, monkeypatch)
    build(state, say=lambda _t: None, workers=1)
    first = read_layout(state / "store")
    assert first["reused"] == 0 and first["columns"] > 0
    packs = _packs(state)
    from warp2.store.small_kg.layout import current_build
    assert index_path(current_build(state / "store")).name == INDEX
    assert index_path(current_build(state / "store")).is_file()
    time.sleep(1.1)
    build(state, say=lambda _t: None, workers=1)
    second = read_layout(state / "store")
    assert second["reused"] > 0 and second["reused"] >= second["columns"] - 1
    assert _packs(state) == packs


def test_a_changed_kept_part_is_not_taken(tmp_path, monkeypatch):
    """Intention: when the old build's kept bytes are not the ones its index saw, the column is kept again and the
    new build is still right."""
    state = _held_small(tmp_path, monkeypatch)
    build(state, say=lambda _t: None, workers=1)
    packs = _packs(state)
    from warp2.store.small_kg.reuse import KeptIndex
    from warp2.store.small_kg.layout import current_build
    path = index_path(current_build(state / "store"))
    index = KeptIndex.load(path)
    index.entries = {raw: (name, part, b"\0" * 16) for raw, (name, part, _kept) in index.entries.items()}
    index.save(path)
    time.sleep(1.1)
    build(state, say=lambda _t: None, workers=1)
    assert read_layout(state / "store")["reused"] == 0
    assert _packs(state) == packs


def test_with_no_cached_index_the_old_packs_are_indexed(tmp_path, monkeypatch):
    """Intention: a build in use with no cached index (made before BUILD 2194) is indexed from its packs once."""
    state = _held_small(tmp_path, monkeypatch)
    build(state, say=lambda _t: None, workers=1)
    from warp2.store.small_kg.layout import current_build
    index_path(current_build(state / "store")).unlink()
    packs = _packs(state)
    time.sleep(1.1)
    build(state, say=lambda _t: None, workers=1)
    assert read_layout(state / "store")["reused"] > 0
    assert _packs(state) == packs
