# WARP3/warp2/wise_men/blocks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/blocks.py
#  Used by   : warp2/wise_men/rounds.py (WiseRound).
#  Uses      : warp2/train/training_blocks.py (TrainingBlock, the ingestor's
#              record_block), warp2/util.py (sha256_hex, now_iso).
#  Description:
#    Every question and every answer goes into the standard weighted training
#    blocks, with its votes tagged on as features. Domain "chat". The words
#    to learn are kept as `gold_behavior`, which warp2/train/dataset.py reads
#    as training text, and the block's intent is what was asked for (for an
#    answer, the question). The weight follows the overall vote: -1 gives
#    0.05, 0 gives 0.5, 1 gives 1.0. Low-scored items are still kept as
#    blocks (nothing is thrown away); the dataset only copies blocks at 0.5
#    and up, so only what the voters scored at or above even is copied.
#  User intention (Andrew, 2026-10-08):
#    "All of that is tagged to the question and they are all added to
#    training" ... "then they all train on everything with the standard
#    weighted block system of training we have".
# ============================================================================
from __future__ import annotations

from warp2.train.training_blocks import TrainingBlock
from warp2.util import now_iso, sha256_hex

# Intention: what a question block teaches a model to do.
ASK = "Ask one question that would teach something worth knowing."


def weight_of(overall: float) -> float:
    """Intention: the vote, -1..1, as a block weight, 0.05..1."""
    return max(0.05, min(1.0, (float(overall) + 1.0) / 2.0))


class WiseBlocks:
    """Questions and answers, with their votes, written as weighted training blocks."""

    def __init__(self, ingestor) -> None:
        """Intention: the loop's one ingestor, so these blocks live with all the others."""
        self.ingestor = ingestor

    def _write(self, kind: str, intent: str, words: str, by: str, categories: dict,
               overall: float, extra: dict) -> str:
        """Intention: one block — the words to learn, what they were for, and every category's vote."""
        bid = sha256_hex(f"wise:{kind}:{by}:{intent}:{words}:{now_iso()}".encode("utf-8"))[:16]
        block = TrainingBlock(
            block_id=bid,
            domain="chat",
            subject=f"wise_men:{kind}",
            intent=intent,
            positive={"gold_behavior": words, "by": by, "categories": dict(categories),
                      "overall": float(overall), **extra},
            negative={"weak_in": sorted(c for c, s in categories.items() if s < 0)},
            weight=weight_of(overall),
            features={f"category:{c}": float(s) for c, s in categories.items()},
            provenance={"source": "3 wise men", "by": by},
            modality="text",
            modalities=["text"],
            modality_payload={"text": words},
        )
        return self.ingestor.record_block(block)

    def question(self, text: str, by: str, categories: dict, overall: float) -> str:
        """Intention: a question and its votes, teaching how to ask a good one."""
        return self._write("question", ASK, text, by, categories, overall, {})

    def answer(self, question: str, text: str, by: str, categories: dict, overall: float,
               best: bool) -> str:
        """Intention: an answer and its votes, under its question; the best is marked."""
        return self._write("answer", question, text, by, categories, overall, {"best": bool(best)})
