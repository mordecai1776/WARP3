# WARP3/projects/behemoth_eye/eye/kg_hold.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/kg_hold.py
#  Used by   : eye/warp_eye.py (WarpEye.sync_from_kg_blocks - each KG block example passes here before it is kept);
#              eye/tests/test_kg_block_examples_are_held_back_too.py.
#  Uses      : nothing outside the part it is given (its warp, its Eye, its count) - no torch here; the caller
#              passes HOLD_EVERY (warp_eye.py) and HELD_PIECES (eye.py).
#  Description:
#    THE KG'S BLOCK EXAMPLES FOLLOW THE SAME HOLD RULE AS EVERY LESSON. Every fifth example a part is given is
#    held back for measuring, never trained on (warp_eye.py HOLD_EVERY, EyePart.learn). The blocks a training
#    turn pulls from the KG (sync_from_kg_blocks) were KEPT straight into the part's set, never counted and never
#    held, so "blocks: text", "chat", "math", ... trained on 18 examples and had nothing to be measured on:
#    the 17:34 UTC train_eye receipt had 16 of 20 block parts at watched 0, gate "unmeasured" (Grok 984,
#    handoff 2026-12-04 20:58). Here each such example is counted with the part's own count; every fifth is
#    held back for each of the part's classes (is / is not), and its key is written beside the part
#    ("held_keys") so the same example, pulled again, stays held and is never kept for training.
#    COUNTED ONCE (BUILD_LOG 2642, Grok 987 via Muse 3120): the sync knows an example only while it is in the
#    part's pending set; one trained and let go (to replay) and pulled from the KG again was counted again and
#    could be HELD - a piece already trained on, measured as if never seen (recall, not learning). Each key let
#    through for training is now written down ("kg_kept_keys") and never counted or held again. Two counters,
#    "kg_counted" (new KG examples counted) and "kg_held" (of them held), are kept beside the part, so after a
#    turn anyone can tell "no new KG data came" (kg_counted did not rise) from "it came but nothing was held"
#    (kg_counted rose by 5 or more while kg_held did not).
#  User intention (Andrew, 2026-11-01): the held-back pieces, never trained on, are how training is judged.
#    Standing rule: nothing is thrown away - a held example is kept, as a held piece.
# ============================================================================
"""KG block examples held back by the same every-fifth rule as every other lesson of the Eye."""
from __future__ import annotations


class KgHold:
    """Intention: decides, for one example a KG block brings, whether it is held back (and holds it) or kept."""

    def __init__(self, hold_every: int, modality: str, remember: int) -> None:
        """Intention: the hold rule's step (HOLD_EVERY), the form the KG's examples come in (WEB), and how many held
        keys a part remembers - the Eye's own held pieces per concept (eye.py HELD_PIECES): a key is remembered as
        long as its piece can still be among the held ones, so an example still held is never kept for training."""
        self.every = int(hold_every)
        self.modality = str(modality)
        self.remember = int(remember)

    def held_back(self, part, tags, label: str, key: str) -> bool:
        """True when this example is held back (now, or already before) and must not be kept for training.

        Intention: an example held before stays held, and is not counted again; one let through for training before
        is let through again, never counted, never held; a new one is counted with the part's own count (`seen`,
        kept in parts.json), and every `every`-th is held for each class of the part.
        """
        record = part.warp.parts[part.name]
        keys = record.setdefault("held_keys", [])
        if key in keys:
            return True
        # Intention (BUILD_LOG 2642): an example once let through for training is never counted again, so it can
        # never become a held piece; it is not held back now either (it was trained on).
        kept = record.setdefault("kg_kept_keys", [])
        if key in kept:
            return False
        part.seen += 1
        record["kg_counted"] = int(record.get("kg_counted", 0)) + 1
        if part.seen % self.every:
            kept.append(key)
            return False
        piece = part.warp.piece(tags, self.modality)
        for c in part.classes:
            part.eye.hold(part.concept(c), piece, str(c) == str(label))
        keys.append(key)
        del keys[:-self.remember]
        record["kg_held"] = int(record.get("kg_held", 0)) + 1
        return True
