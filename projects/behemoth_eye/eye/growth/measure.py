# WARP2/projects/behemoth_eye/eye/growth/measure.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/growth/measure.py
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
        strengths, active = eye.readings(taken)
        fired = name in active and strengths.get(name, -1.0) > eye.settings["fire_point"]
        right += int(fired == bool(is_it))
        total += 1
    return (right / total if total else None), total
