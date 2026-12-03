# WARP3/warp2/train/tests/test_a_short_answer_is_still_taught.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_a_short_answer_is_still_taught.py
#  Used by   : pytest.
#  Uses      : warp2/train/dataset.py (GroundTruthSynthesizer._kg_block_examples),
#              warp2/wise_men/blocks.py (WiseBlocks), warp2/train/training_blocks.py,
#              warp2/store/store.py.
#  Description:
#    A short correct answer reaches the training text; an empty one does not.
#  User intention (Andrew, 2026-10-08):
#    "WARP should learn math the same way it learns logic" — a right answer
#    is worth learning however short it is.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.dataset import GroundTruthSynthesizer
from warp2.train.training_blocks import TrainingBlockIngestor
from warp2.wise_men.blocks import WiseBlocks


def _examples(tmp_path, words):
    """Intention: write one well-voted answer, then read it the way training does."""
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state / "store.db")
    WiseBlocks(TrainingBlockIngestor(state, store=store)).answer(
        "What is 7 times 8?", words, by="judge", categories={"correct": 1.0},
        overall=1.0, best=True)
    return GroundTruthSynthesizer(tmp_path / "root", state, store=store)._kg_block_examples()


def test_a_short_right_answer_is_training_text(tmp_path):
    """Intention: the fix — "56" was under the old ten-character floor and never taught."""
    got = _examples(tmp_path, "56")
    assert [row["response"] for row in got] == ["56"]


def test_an_empty_answer_is_not_training_text(tmp_path):
    """Intention: nothing to learn from blank words."""
    assert _examples(tmp_path, "   ") == []
