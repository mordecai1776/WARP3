# WARP3/warp2/store/small_kg/tests/test_both_index_sources_agree_on_one_build.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_both_index_sources_agree_on_one_build.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/{build,reuse,layout}.py and the small store
#              of test_a_new_build_keeps_only_what_is_new.py.
#  Description:
#    BUILD_LOG 2205 (promised in claude-639; Grok 730 asked for the stronger
#    hash). The build in use can be indexed two ways: from what the build
#    noted while keeping (KeptIndex.of_new_build, cached) or by unfolding its
#    packs (KeptIndex.of_packs, when the cache is missing). The reuse of a
#    column trusts whichever was used. On one build, both must give the same
#    entries: the same count, and the same checksum of the whole kept set with
#    each entry's name AND place (column checksum, pack, part, kept checksum),
#    sorted, one per line. The report line names both counts and both hashes.
#  User intention (Andrew, 2026-11-15 13:26): "it's a growing system."
# ============================================================================
from __future__ import annotations

import hashlib

from warp2.store.small_kg.build import build
from warp2.store.small_kg.layout import build_folder, current_build
from warp2.store.small_kg.reuse import KeptIndex, index_path
from warp2.store.small_kg.tests.test_a_new_build_keeps_only_what_is_new import _held_small


def kept_set_hash(index: KeptIndex) -> str:
    """Intention: sha256 of an index's entries, name and place, sorted, one per line."""
    lines = sorted(f"{raw.hex()} {name} {part} {kept.hex()}" for raw, (name, part, kept) in index.entries.items())
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def test_the_cached_index_and_the_unfolded_packs_give_the_same_kept_set(tmp_path, monkeypatch):
    """Intention: of_new_build (cached) and of_packs, on the same build, agree in count and name+place hash."""
    state = _held_small(tmp_path, monkeypatch)
    build(state, say=lambda _t: None, workers=1)
    name = current_build(state / "store")
    noted = KeptIndex.load(index_path(name))
    unfolded = KeptIndex.of_packs(build_folder(state / "store", name), say=lambda _t: None)
    report = (f"of_new_build {len(noted.entries)} {kept_set_hash(noted)} | "
              f"of_packs {len(unfolded.entries)} {kept_set_hash(unfolded)}")
    print(report)
    assert len(noted.entries) > 0
    assert len(noted.entries) == len(unfolded.entries), report
    assert kept_set_hash(noted) == kept_set_hash(unfolded), report
