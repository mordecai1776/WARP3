# WARP3/projects/behemoth_eye/eye/tests/test_a_kg_example_trained_on_is_never_held.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_kg_example_trained_on_is_never_held.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/kg_hold.py (KgHold) with the small stand-ins of test_kg_block_examples_are_held_back_too.py.
#  Description:
#    The sync knew a KG example only while it sat in the part's pending set. One trained and let go, then
#    pulled from the KG again, was counted again and could be held - a piece already trained on, measured as if
#    never seen. Now an example let through for training is never counted or held again, and the counters
#    kg_counted / kg_held say whether new KG data came and whether any was held (Grok 987). BUILD_LOG 2642.
#  User intention (Andrew, 2026-11-01): the held-back pieces, never trained on, are how training is judged.
# ============================================================================
from __future__ import annotations

from projects.behemoth_eye.eye.tests.test_kg_block_examples_are_held_back_too import _Part, _Warp


def test_an_example_let_through_once_is_never_counted_or_held_again():
    from projects.behemoth_eye.eye.kg_hold import KgHold
    warp = _Warp()
    part = _Part(warp)
    holder = KgHold(5, "web", 32)
    # Four new examples, all let through for training (trained, then let go from pending).
    assert [holder.held_back(part, {f"w{i}": 1.0}, "right", f"k{i}") for i in range(4)] == [False] * 4
    # The KG brings the same four again: none is counted, so none can become the fifth and be held.
    assert [holder.held_back(part, {f"w{i}": 1.0}, "right", f"k{i}") for i in range(4)] == [False] * 4
    assert warp.parts["blocks: text"]["seen"] == 4
    assert part.eye.held == []
    # A new one is the fifth: held.
    assert holder.held_back(part, {"w9": 1.0}, "right", "k9") is True
    record = warp.parts["blocks: text"]
    assert record["kg_counted"] == 5 and record["kg_held"] == 1
