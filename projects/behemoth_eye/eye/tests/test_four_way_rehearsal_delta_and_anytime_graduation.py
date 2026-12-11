# WARP3/projects/behemoth_eye/eye/tests/test_four_way_rehearsal_delta_and_anytime_graduation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_four_way_rehearsal_delta_and_anytime_graduation.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye four_way, learn_to_say, hierarchy delta save, warp2/work/side/eye_from_models.py (BUILD_LOG 2847).
#  Description:
#    Checks joint-support correlation in four_way, watched rehearsal in
#    learn_to_say, paced hierarchy delta save, and anytime-valid graduation.
#  User intention (Andrew, project standard): "Each file will also have a
#    header that will have all files that are using said file and what files
#    it uses."
# ============================================================================
"""Tests for Build 2847: joint-support shrinkage correlation in four_way.py, watched rehearsal anchors in
learn_to_say, paced hierarchy save + delta log compaction, and anytime-valid LIL graduation bounds."""
from __future__ import annotations

import json
import torch


# Intention: four way sparse cooccurrence does not saturate to clamped half.
def test_four_way_sparse_cooccurrence_does_not_saturate_to_clamped_half():
    from projects.behemoth_eye.eye.relations.book import RelationBook

    book = RelationBook()
    # Two concepts seen mostly separately (50 looks each), sharing only 2 moderate looks.
    # Old code mixed xy/c with marginal means over all n=52 looks, violating Cauchy-Schwarz and clamping to +-1.
    for _ in range(50):
        book.saw({"a": torch.tensor([0.1]), "c_only": torch.tensor([0.2])})
        book.saw({"b": torch.tensor([0.1]), "d_only": torch.tensor([0.2])})
    book.saw({"a": torch.tensor([0.8, 0.7]), "b": torch.tensor([0.8, 0.7])})

    rel = book.relation("a", "b")
    assert abs(rel["synonym"]) < 0.49, f"sparse co-occurrence should not clamp to +-0.5: {rel}"
    assert abs(rel["value"]) < 0.24, f"sparse co-occurrence should not saturate to +-0.25: {rel}"


# Intention: learn to say interleaves watched rehearsal anchors.
def test_learn_to_say_interleaves_watched_rehearsal_anchors():
    from projects.behemoth_eye.eye.heads.web import WEB
    from projects.behemoth_eye.eye.warp_eye import WarpEye

    warp = WarpEye(None, device="cpu")
    hi = warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)
    tm = warp.piece([{"name": "user", "weight": 1.0, "says": "what time is it", "holds": []}], WEB)
    warp.watched = [{"prompt": warp._prompt_tags(hi), "words": ["hello", "!"], "lessons": 2, "right": 0}]

    anchors, anchor_rows = warp._rehearsal_anchors(tm, warp._prompt_tags(tm))
    assert len(anchors) == 1 and anchors[0]["words"] == ["hello", "!"]
    assert len(anchor_rows) == 1 and anchor_rows[0].shape[0] == 3


# Intention: hierarchy save paces and logs delta then compacts.
def test_hierarchy_save_paces_and_logs_delta_then_compacts(tmp_path):
    from projects.behemoth_eye.eye.warp_eye import WarpEye

    warp = WarpEye.for_state(tmp_path)
    try:
        warp.save(force=True)
        assert (warp.home / "hierarchy.json").is_file()
        assert (warp.home / "concept_web.json").is_file()

        # Second save with nothing moved skips full hierarchy rebuild.
        warp.save(force=True)
        assert warp.save_carry.get("how") == "kept"

        # Delta append and compact cycle.
        warp._append_delta("hierarchy.delta.jsonl", {"key": "k1", "reason": "waited"})
        delta_path = warp.home / "hierarchy.delta.jsonl"
        assert delta_path.is_file()
        row = json.loads(delta_path.read_text(encoding="utf-8").strip())
        assert row["key"] == "k1" and row["reason"] == "waited"
        warp._compact_delta("hierarchy.delta.jsonl")
        assert not delta_path.exists()
    finally:
        WarpEye.forget(tmp_path)


# Intention: anytime valid graduation resists small sample peeking.
def test_anytime_valid_graduation_resists_small_sample_peeking():
    from warp2.work.side.eye_from_models import standing_of

    # Small lucky streak (2/2) graduated under fixed 1-SE (0.5335 > 0.5),
    # but must NOT falsely graduate under the time-uniform LIL bound (0.483 < 0.5).
    assert not standing_of({"asked": 2, "right": 2})["graduated"]
    # Chance (50%) never graduates.
    assert not standing_of({"asked": 50, "right": 25})["graduated"]
    # Sustained high accuracy graduates cleanly.
    strong = standing_of({"asked": 15, "right": 14})
    assert strong["graduated"] and strong["lower_bound"] > strong["chance"]
