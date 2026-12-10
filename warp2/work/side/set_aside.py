# WARP3/warp2/work/side/set_aside.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/set_aside.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons.body - the sound, picture and video lesson turns),
#              warp2/work/side/eye_from_models.py (one_turn - the Eye taught from the models' answers);
#              warp2/work/side/tests/test_a_turns_receipt_names_the_adapters_it_set_aside.py.
#  Uses      : projects/behemoth_eye/eye/adapters.py (Adapters.retirements - one line per adapter set aside, with its
#              own last held-back score, BUILD_LOG 2828/2830), read only.
#  Description:
#    WHICH ADAPTERS A TURN SET ASIDE, ON THE TURN'S RECEIPT. When a side's width changes, its adapter is set aside
#    and a fresh one starts (adapters.py writes the line). A turn's receipt now names the lines written during that
#    turn - so a round that starts an adapter fresh says so, with the old one's held-back score beside it, and a
#    drop in that part's score is read as a fresh start, not as the Eye getting worse.
#  User intention (Andrew, 2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.11).
# ============================================================================
"""The adapters a turn set aside, counted from the turn's start."""
from __future__ import annotations


class SetAside:
    """Intention: where the Eye's line of set-aside adapters stood when the turn began, and the lines after it."""

    def __init__(self, book) -> None:
        """Intention: how many lines there were at the start (none for an Eye saved before the lines existed)."""
        self.book = book
        self.before = len(self._lines())

    def _lines(self) -> list:
        """Intention: the Eye's lines as they are now; none when the Eye has no adapters or no lines yet."""
        eye = getattr(getattr(self.book, "warp", None), "eye", None)
        return list(getattr(getattr(eye, "adapters", None), "retirements", None) or [])

    def this_turn(self) -> list:
        """Intention: the lines written since the turn began - each adapter set aside, its widths and its score."""
        return self._lines()[self.before:]
