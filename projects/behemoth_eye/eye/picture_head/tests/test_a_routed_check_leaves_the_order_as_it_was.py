# WARP3/projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_leaves_the_order_as_it_was.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/tests/test_a_routed_check_leaves_the_order_as_it_was.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/picture_head/routed.py (RoutedCheck), eye/loops.py
#              (OrderBook).
#  Description:
#    A routed check teaches nothing: head.through records which kind went
#    first in the head's order book; after the check the book (and the
#    not-real head's) is exactly as it was, even if the head fails.
#  User intention: Muse-1039/1042, Claude-257 (2026-11-01): the routed check
#    is a record only. BUILD_LOG 1061.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import pytest

from projects.behemoth_eye.eye.loops import OrderBook
from projects.behemoth_eye.eye.picture_head.routed import RoutedCheck


class RecordingHead:
    """Intention: a head whose through records an order step, as through.py does after a kept step."""

    def __init__(self, fail: bool = False) -> None:
        self.fail, self.order = fail, OrderBook({"tally": {"lens": [2, 3.0]}})
        self.activation = SimpleNamespace(activates=lambda picture, fired=(): [],
                                          layer=SimpleNamespace(pair=None), kinds=lambda: [])
        self._other = SimpleNamespace(order=OrderBook())
        self.passed, self.parts, self.book = set(), {}, SimpleNamespace(pairs={})

    def through(self, eye, taken, reality=False, quiet=True):
        self.order.record("noise", 4)
        self._other.order.record("blur", 1)
        if self.fail:
            raise RuntimeError("the head broke")
        return taken


def test_the_order_book_is_put_back_after_the_check():
    """Intention: what through recorded is gone after the check, for this head and the not-real head."""
    head = RecordingHead()
    before, other_before = dict(head.order.tally), dict(head._other.order.tally)
    RoutedCheck().of(None, head, SimpleNamespace())
    assert head.order.tally == before
    assert head._other.order.tally == other_before


def test_the_order_book_is_put_back_even_when_the_head_fails():
    """Intention: a check that breaks still leaves the book as it was."""
    head = RecordingHead(fail=True)
    before = dict(head.order.tally)
    with pytest.raises(RuntimeError):
        RoutedCheck().of(None, head, SimpleNamespace())
    assert head.order.tally == before
