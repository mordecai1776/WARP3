# WARP3/projects/behemoth_eye/eye/token_collision.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/token_collision.py
#  Used by   : eye/token_concepts.py (TokenConcepts.spawn - a held token whose
#              name is already another pair's), eye/tests/
#              test_two_pairs_claiming_one_token.py.
#  Uses      : the Eye (growth.trial - one change, measured on held-back
#              pieces, kept or undone; teach_looks).
#  Description:
#    TWO PAIRS CLAIMING ONE TOKEN. A numbered synthetic pair made before
#    BUILD_LOG 1508 can hold a token that another pair is already named for.
#    Making the token's pair a second time was a name collision, and
#    train_eye died on it (2026-11-11 11:16: "there is already a pair for
#    's5'"). BUILD_LOG 1517 stopped the crash by teaching the named pair and
#    letting the token go, unmeasured. Here the two are settled by evidence:
#      * tried as THE SAME concept: the pair of that name is taught the token
#        here and the holder lets the token go - one change, through the
#        creation cycle's trial, so it is measured on held-back pieces and
#        kept only if the score did not drop (growth/cycle.py);
#      * if the trial is undone, they are DIFFERENT: both stay as they are,
#        the token stays with its holder, and the token is not tried again
#        this run. When the trial was MEASURED (pieces were held back and
#        the score dropped) the answer is kept with the Eye
#        (token_concepts.py kept/restore, BUILD_LOG 1595c), so the next
#        turn - a new process - does not measure it again. Undone only
#        because nothing was held back is no evidence, and is not kept.
#    Every decision is a growth receipt (what was tried, the score before
#    and after, how many pieces were held back, kept or undone).
#    Not here yet: a separate NAME for the second of two different concepts
#    (asked of Andrew 2026-11-11), and moving a merged-away pair to
#    pairs_retired (no pair is retired by this path: the holder still holds
#    its other tokens).
#  User intention (Andrew, 2026-11-11 15:31): "Build a proper system for when
#    two concepts take the same token. Never crash on a name collision ...
#    Decide by evidence whether the two are the same concept ... or different
#    concepts ... Gate every merge on held-out pieces and keep it only if the
#    held-out score doesn't drop. Log each decision in the journal."
#    BUILD_LOG 1531.
# ============================================================================
"""Two pairs claiming one token: tried as one concept on held-back pieces, kept or left apart - never a crash."""
from __future__ import annotations


class TokenCollision:
    """Intention: the settling of a held token whose name another pair already has."""

    def __init__(self) -> None:
        """Intention: nothing settled yet; tokens found to be different concepts are remembered for this run."""
        self.apart: set = set()
        # Intention (BUILD_LOG 1595c): the ones of `apart` that a held-back score decided - what is kept with the Eye.
        self.measured: set = set()
        self.settled = 0

    def settle(self, eye, token: str, holder, sides: dict, here, away, tags) -> dict | None:
        """Try the held token and the pair named for it as one concept; the trial's receipt, or None if left alone.

        Intention: the evidence is the held-back score. The change is the merge itself (the named pair learns the
        token's place here, the holder lets it go); the trial keeps it only if the score on pieces the Eye never
        learned from did not drop, and undoes it exactly otherwise.
        """
        token = str(token)
        if token in self.apart or token not in eye.concepts.pairs:
            return None

        def change(pair=token, held_by=holder):
            eye.teach_looks(pair, sides, here, away, tags)
            held_by.holds.pop(token, None)

        receipt = eye.growth.trial(
            eye, "token collision", token,
            f"{holder.name} holds the token {token!r} and a pair is already named {token!r}: tried as one concept",
            change, touched=[token, holder.name])
        self.settled += 1
        if not str(receipt.get("decision", "")).startswith("kept"):
            self.apart.add(token)
            if receipt.get("before") is not None and receipt.get("after") is not None:
                self.measured.add(token)
        return receipt
