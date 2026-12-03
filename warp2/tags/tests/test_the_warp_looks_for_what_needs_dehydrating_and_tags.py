# WARP3/warp2/tags/tests/test_the_warp_looks_for_what_needs_dehydrating_and_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_the_warp_looks_for_what_needs_dehydrating_and_tags.py
#  Used by   : pytest.
#  Uses      : warp2/tags/needing.py, warp2/corpus/convert/state_text.py, warp2/store/store.py.
#  Description:
#    A look finds the state's files that no corpus holds and the KG's things
#    that no tag derives, goes on from where it stopped, and keeps the totals
#    of a whole sweep. It changes nothing.
#  User intention (Andrew, 2026-11-20 02:47): "it should have a step that is
#    just trying to look for things that need the right tags". BUILD_LOG 0250n.
# ============================================================================
"""The look for what is not dehydrated yet and what has no tag yet."""
from __future__ import annotations

from warp2.corpus.convert.state_text import keep_state_text
from warp2.record.kept_file import read_kept
from warp2.store.store import Store, store_home
from warp2.tags import needing
from warp2.util import encode_exact


def test_a_look_finds_files_not_dehydrated_and_things_with_no_tag_and_changes_nothing(tmp_path):
    state = tmp_path / "state"
    (state / "journals").mkdir(parents=True)
    (state / "journals" / "kept.log").write_bytes(b"a line that is kept\n" * 3000)
    keep_state_text(state, say=lambda *_a, **_k: None)
    (state / "journals" / "new.log").write_bytes(b"a line written after the keeping\n" * 3000)
    store = Store(store_home(state))
    try:
        store.assert_fact("finding:tagged", "has", attr="summary", value="has a tag")
        store.assert_fact("tag:topic=sizes", "derives", "finding:tagged")
        store.assert_fact("finding:bare", "has", attr="summary", value="has no tag")
    finally:
        store.close()
    said = needing.look(state, 60.0)
    assert said["finished"] and said["worst_not_dehydrated"][0][0] == "journals"
    whole = read_kept(state / "work" / "needs_tags.json", None)["last_whole_sweep"]
    assert whole["not_dehydrated"]["journals"]["example"] == "journals/new.log"
    assert "journals/kept.log" not in str(whole["not_dehydrated"])
    assert whole["no_tag"]["finding"] == {"count": 1, "example": "finding:bare"}
    assert (state / "journals" / "new.log").exists()                               # nothing changed
    part = needing.look(state, 0.0)                                                # no time: nothing looked at, place kept
    assert not part["finished"] and part["files_seen"] == 0


def test_a_look_can_be_kept_in_a_receipt_exactly(tmp_path):
    """BUILD_LOG 2141: the look's answer held tuples; the receipt refused it and the runner stopped (2026-11-20 11:47)."""
    state = tmp_path / "state"
    (state / "journals").mkdir(parents=True)
    (state / "journals" / "new.log").write_bytes(b"a line not kept yet\n" * 3000)
    store = Store(store_home(state))
    try:
        store.assert_fact("finding:bare", "has", attr="summary", value="has no tag")
    finally:
        store.close()
    said = needing.look(state, 60.0)
    assert said["worst_not_dehydrated"] and said["worst_no_tag"]
    encode_exact(said)                                                             # raises on the old code


def test_files_walked_to_their_end_are_not_walked_again_in_the_same_sweep(tmp_path, monkeypatch):
    """BUILD_LOG 2378: each look walked every file again to find its place; on the live state that took longer than
    the look had, so the KG's things stood at 147 and no sweep ever finished (2026-11-27 to 11-28)."""
    state = tmp_path / "state"
    (state / "journals").mkdir(parents=True)
    (state / "journals" / "new.log").write_bytes(b"a line not kept yet\n" * 3000)
    store = Store(store_home(state))
    try:
        store.assert_fact("finding:bare", "has", attr="summary", value="has no tag")
    finally:
        store.close()
    things, walks = needing._things, []
    monkeypatch.setattr(needing, "_things", lambda store, sweep, until: False)     # a look with no time left for things
    first = needing.look(state, 60.0)
    kept = read_kept(state / "work" / "needs_tags.json", None)["sweep"]
    assert not first["finished"] and kept["files_done"] and kept["files_seen"] == first["files_seen"] > 0
    files = needing._files
    monkeypatch.setattr(needing, "_files", lambda *a: walks.append(a) or files(*a))
    monkeypatch.setattr(needing, "_things", things)
    second = needing.look(state, 60.0)                                             # the next look: things only
    assert second["finished"] and walks == [] and second["files_seen"] == first["files_seen"]
    assert read_kept(state / "work" / "needs_tags.json", None)["sweep"]["files_done"] is False   # a new sweep walks again
