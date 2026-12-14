# WARP3/warp2/work/side/tree_need.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tree_need.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons.body - which label's clip a lesson turn teaches next);
#              warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py.
#  Uses      : the open Eye's own book of what fired on top of what (projects/behemoth_eye/eye/dependencies.py,
#              Dependencies.count), read through the lesson's Eye book; nothing is imported.
#  Description:
#    How much each label of a lesson part needs teaching, by how thin its
#    concept's tree is. A label's concept is "<part>: <label>" in the Eye;
#    what feeds it is counted in the Eye's own book (how many pairs it has
#    fired on top of). A concept nothing feeds needs teaching whole (1);
#    each thing that feeds it makes its need smaller (1 / (1 + how many)) -
#    a gradient, no bar. With no Eye to ask (a stand-in book in a test) every
#    label needs the same.
#  User intention (Andrew, 2026-12-13 13:51): "they should form trees that
#    funnel into bigger concepts". (17:33, to the list of what was not done -
#    "the lesson chooser by thinness"): "then continue".
# ============================================================================
"""Each label's need for teaching, from how many things feed its concept in the Eye."""
from __future__ import annotations


class TreeNeed:
    """A lesson part's labels, each with the need its concept's tree gives it."""

    def __init__(self, book, part: str) -> None:
        """Intention: the lesson's Eye book and the part taught; the Eye's own count of feeders is found once."""
        self.part = str(part)
        eye = getattr(getattr(book, "warp", None), "eye", None)
        self.count = getattr(getattr(eye, "concept_dependencies", None), "count", None)
        # Intention: a name that was merged leads to the pair that has it now (the Eye's own `named`).
        self.named = getattr(eye, "named", None) or str

    def feeders(self, label: str):
        """Intention: how many things feed this label's concept; None when there is no Eye to ask."""
        if self.count is None:
            return None
        return int(self.count(self.named(f"{self.part}: {label}")))

    def __call__(self, label: str) -> float:
        """Intention: the label's need - whole when nothing feeds its concept, smaller with each thing that does."""
        fed_by = self.feeders(label)
        return 1.0 if fed_by is None else 1.0 / (1.0 + fed_by)
