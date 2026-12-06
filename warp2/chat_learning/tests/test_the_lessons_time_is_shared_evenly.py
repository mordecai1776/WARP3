# WARP3/warp2/chat_learning/tests/test_the_lessons_time_is_shared_evenly.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/tests/test_the_lessons_time_is_shared_evenly.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/chat_learning/even_share.py (EvenShare); projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    A chat lesson's parts each get an even share of what is left of the turn when they start; what one leaves
#    goes on to the rest; outside a turn nothing is limited.
#  User intention (Andrew, 2026-12-05 19:31): "The chat should work and be trained the same way as the rest of
#    it". BUILD_LOG 2710.
# ============================================================================
"""The lessons' time is shared evenly."""
from __future__ import annotations


def test_each_part_gets_its_even_share_of_what_is_left():
    """Intention: three parts of a 90 s turn: about 30 s for the first, and what is left over two for the second."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from warp2.chat_learning.even_share import EvenShare
    with turn(90.0):
        share = EvenShare(3)
        first = share.next()
        second = share.next()
        last = share.next()
    assert 29.0 < first <= 30.0 and 44.0 < second <= 45.0 and 89.0 < last <= 90.0


def test_outside_a_turn_nothing_is_limited():
    """Intention: no turn, no limit."""
    from warp2.chat_learning.even_share import EvenShare
    assert EvenShare(3).next() is None
