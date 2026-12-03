# WARP3/warp2/tags/dehydrated/tests/test_sent_segments_do_not_reduce_the_remaining_count.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_sent_segments_do_not_reduce_the_remaining_count.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane.total, used by keep_the_kg_small receipts); pytest; pathlib.
#  Description:
#    Completed originals may leave the lane for deep storage; their saved records still count as done,
#    but cannot cancel new pending work.
#  User intention (Andrew, 2026-11-12): "The small form of the kg should be the only thing there".
# ============================================================================
"""Moving completed originals away must not make the remaining work negative."""
import pytest

from warp2.tags.dehydrated.whole_lane import WholeLane


@pytest.mark.parametrize("pending", [False, True])
def test_completed_original_sent_away_does_not_cancel_pending_work(tmp_path, pending):
    """Intention: an absent completed original stays done; only an uncompleted closed segment is left."""
    tags = tmp_path / "tags"
    archive = tags / "archive"
    archive.mkdir(parents=True)
    original = archive / "tags-000001.jsonl"
    original.write_bytes(b"completed original\n")
    done = {original.name: {"was": 19, "bytes": 5, "page_bytes": 3, "entries": 1}}
    lane = WholeLane(tags, say=lambda text: None)
    assert lane.total(done)["left"] == 0
    deep = tmp_path / "deep"
    deep.mkdir()
    original.rename(deep / original.name)
    if pending:
        (archive / "tags-000002.jsonl").write_bytes(b"not kept yet\n")
    total = lane.total(done)
    assert total["done"] == 1
    assert total["left"] == int(pending)
    assert total["was"] == 19 and total["now"] == 8
