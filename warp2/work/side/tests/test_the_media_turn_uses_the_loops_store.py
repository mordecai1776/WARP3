# WARP3/warp2/work/side/tests/test_the_media_turn_uses_the_loops_store.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_media_turn_uses_the_loops_store.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/shared.py (Shared), warp2/work/side/
#              keep_kg_small.py (KeepKgSmallStep) and the loop's own store.
#  Description:
#    The media part of KeepKgSmallStep, called by the side-step round. The
#    live Shared has no store attribute; media facts belong to the loop's
#    existing store, as the other side steps' facts do.
#    (The header was put in the tree's form by BUILD_LOG 1601c: written
#    without the Pathway / Used by / Uses lines as the tree's own rule reads
#    them, this file failed warp2/tests/test_the_tree_keeps_its_discipline.py
#    for everyone. Nothing below the header was changed.)
#    (BUILD_LOG 2448: the fake WholeLane.run now answers with "left", "was"
#    and "now" as the real one does.)
#  User intention (Andrew, 2026-09-18): "make sure all of the parts are hooked
#    up inside of it".
# ============================================================================
"""The media turn receives the same store as its owning loop."""
from types import SimpleNamespace

import pytest

from warp2.work.side.keep_kg_small import KeepKgSmallStep
from warp2.work.side.shared import Shared


def test_media_ingest_receives_the_real_shared_loops_store(tmp_path, monkeypatch):
    """Intention: reach the media handoff with a real Shared, without moving originals or loading models."""
    from warp2.tags.dehydrated.design_search import WebTagDesignSearch
    from warp2.tags.dehydrated.whole_lane import WholeLane
    from warp2.tags.dehydrated.deep_storage import DeepStorage
    from warp2.house.held_small.keep import KeepAll
    from warp2.tags.media import door

    store = object()
    shared = Shared(SimpleNamespace(root=tmp_path, state=tmp_path / "state", store=store))
    monkeypatch.setattr(WebTagDesignSearch, "run", lambda *a, **k: None)
    # Intention (BUILD_LOG 2448): the fake lane answers in the real lane's shape. WholeLane.run always returns
    # WholeLane.total(...) - done, left, was, now, stopped - and keep_kg_small reads "left" from it; the old fake
    # gave only stopped and done, so this test died on KeyError 'left' before it reached the media door.
    monkeypatch.setattr(WholeLane, "run", lambda *a, **k: {"stopped": "", "done": 0, "left": 0, "was": 0, "now": 0})
    monkeypatch.setattr(DeepStorage, "send", lambda *a, **k: {"why": "", "sent": 0, "removed": 0, "left": 0})
    monkeypatch.setattr(KeepAll, "separate_epoch", lambda *a, **k: None)
    # Intention (BUILD_LOG 2448): the step grew parts between the lane and the media door (deep storage freeing, the
    # KG corpus, the book pages, the small-KG fold and the keeping process it starts, the models' books). Each is
    # stood in for here with the shape the step reads from it, so this test still reaches the media door without
    # starting a process, opening the Eye's book or touching anything but tmp_path.
    from warp2.corpus.convert import kg as kg_convert
    from warp2.corpus.convert import kg_book
    from warp2.tags.dehydrated import small_to_deep, kept_record
    from warp2.store.small_kg import fold
    monkeypatch.setattr(DeepStorage, "free", lambda *a, **k: {"removed": 0, "bytes": 0})
    monkeypatch.setattr(kg_convert, "keep_kg", lambda *a, **k: {"parts": [], "segments": 0})
    monkeypatch.setattr(small_to_deep, "send_small", lambda *a, **k: {"why": "", "left": 0})
    monkeypatch.setattr(small_to_deep, "free_small", lambda *a, **k: None)
    monkeypatch.setattr(kg_book, "keep_book_pages", lambda *a, **k: {"files": 0})
    monkeypatch.setattr(fold, "start_fold", lambda *a, **k: {"started": False})
    monkeypatch.setattr(kept_record, "start_keeping", lambda *a, **k: {"started": False})
    monkeypatch.setattr(KeepKgSmallStep, "_model_books", lambda *a, **k: [])
    monkeypatch.setattr(KeepKgSmallStep, "_epochs", staticmethod(lambda *a, **k: {"house models": None, "eye": None}))

    class ReachedMedia(Exception):
        """Stop after verifying the dependency, before any production-like side effects."""

    def ingest(state, *, record_kg, seconds):
        """Intention: require the caller's existing store and state at the media boundary."""
        assert state == shared.state
        assert record_kg is store
        raise ReachedMedia

    monkeypatch.setattr(door, "media_door_of", lambda *a: SimpleNamespace(ingest_state_media=ingest))
    with pytest.raises(ReachedMedia):
        KeepKgSmallStep(shared).body()
