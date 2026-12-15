# WARP3/projects/behemoth_eye/eye/node_fit.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/node_fit.py
#  Used by   : eye/lesson_look.py (FitUntilStill.lesson - after the label's pair is fitted, its node is);
#              eye/tests/test_a_labels_node_is_fitted_with_its_pair.py.
#  Uses      : eye/divide_out.py (LessonRows.states - the lesson's states kept this turn), eye/turn_clock.py (over),
#              the Eye's concept_activation (its nodes: shares, fires, settle, refuse).
#  Description:
#    A LABEL'S ACTIVATION NODE IS FITTED AS ITS PAIR IS. When the Eye looks, a concept's pair is run only if its
#    activation node says yes for the piece. A lesson fitted the label's PAIR on everything of the lesson kept
#    this turn until it stopped rising (FitUntilStill), but gave its NODE one step - yes on the one piece just
#    looked at - and a no only where the label had fired wrongly. Measured on a small Eye (2026-12-14, 3 labels,
#    18 lessons, 24 fresh pieces): the pairs alone named 23 of 24 right, the look 7; the right label's node
#    said yes in 9 of 24 looks; the node of the label taught last said yes on every piece (0.713 to 0.716
#    whatever the piece was), so the look answered that label or nothing. Here the node is taught on the same
#    kept pieces its pair was fitted on - yes on the label's own, no on the other labels' - one pass after
#    another, each pass measured, until every one is on the right side or a pass no longer helps. No number of
#    passes is set; the turn's end stops it.
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other"; 2026-12-06 16:24: "a steady line of improvement. That is our goal post"; 20:58: "what it takes for a
#    single node to learn a concept".
# ============================================================================
"""A label's activation node fitted on the lesson's kept states, as its pair is fitted on their rows."""
from __future__ import annotations

from .divide_out import LessonRows
from .turn_clock import over


class NodeFit:
    """The label's node taught yes on its own kept pieces and no on the other labels', until it stops improving."""

    @staticmethod
    def right(eye, name: str, kept: list) -> int:
        """Intention: on how many kept states the node is on the right side - yes for the label's own, no for
        another label's."""
        nodes, point = eye.concept_activation, eye.settings["activation_point"]
        count = 0
        for label, state in kept:
            says = nodes.fires(nodes.shares(state, [name]), name, point)
            count += int(says == (label == name))
        return count

    @classmethod
    def lesson(cls, eye, task: str, name: str) -> dict | None:
        """Intention: the node fitted on this lesson's states kept this turn; None when nothing is kept, the label
        has no node, or the kept pieces are all the label's own (there is no "is not" to teach)."""
        nodes = eye.concept_activation
        kept = LessonRows.states(eye, task)
        asked = getattr(nodes, "shares", None)
        if not kept or asked is None or name not in asked(kept[0][1], [name]):
            return None
        if all(label == name for label, _ in kept) or not any(label == name for label, _ in kept):
            return None
        # Intention: the kept states are held on the CPU; the nodes read them where the nodes are.
        device = getattr(getattr(getattr(nodes, "store", None), "w", None), "device", None)
        if device is not None:
            kept = [(label, state.to(device)) for label, state in kept]
        point, clock = eye.settings["activation_point"], getattr(eye, "clock", None)
        before = best = cls.right(eye, name, kept)
        passes = 0
        while best < len(kept) and not over(clock):
            for label, state in kept:
                if label == name:
                    nodes.settle(state, name, point)
                else:
                    nodes.refuse(state, [name])
            passes += 1
            now = cls.right(eye, name, kept)
            if now <= best:
                break
            best = now
        return {"passes": passes, "of": len(kept), "right_before": before, "right_after": cls.right(eye, name, kept)}
