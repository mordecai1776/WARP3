# WARP3/projects/behemoth_eye/eye/growth/measure.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/measure.py
#  Used by   : growth/cycle.py, growth/meta.py.
#  Uses      : eye/eye.py (Eye.readings, Eye.held).
#  Description:
#    How well the Eye does on pieces it was never taught: every fifth piece a
#    person teaches is held back (Eye.teach). For each held piece, the Eye
#    reads it as it would see it (its settings, its activation layer, its
#    pairs) and is right when it fires the concept exactly when the piece is
#    that concept. The measure is the share it gets right. It is what the
#    creation cycle compares before and after a change — never the training
#    loss, never a pair's own report.
#    Each held piece reads ONLY its own concept's pair (BUILD_LOG 1587): the
#    score asks "did this concept fire, and only when it should", so the
#    strength of every other woken pair was read and thrown away. Whether the
#    concept woke is still the activation layer's own pick over all concepts,
#    so the score is the very same number; a train_eye turn on 2026-11-13 spent
#    80+ minutes reading every woken pair inside token-collision trials.
#  User intention (the Eye's knowledge): "Every learning change goes through
#    probe -> measure -> commit or roll back."
# ============================================================================
"""The Eye's score on held-back pieces."""
from __future__ import annotations


def score(eye) -> tuple:
    """Intention: (share right, how many held pieces) — (None, 0) when nothing is held back to measure on."""
    right, total = 0, 0
    for name, taken, is_it in eye.held_pieces():
        if name not in eye.concepts.pairs:
            continue
        # Intention (BUILD_LOG 1587): only this concept's strength is used, so only its pair is read; `active`
        # is still the activation layer's pick over every concept, so the score is unchanged.
        # Intention (BUILD_LOG 2513): held examples measure growth; they never enter the self-training queue.
        strengths, active = eye.readings(taken, names=[name], aside=False)
        fired = name in active and strengths.get(name, -1.0) > eye.settings["fire_point"]
        right += int(fired == bool(is_it))
        total += 1
    return (right / total if total else None), total
