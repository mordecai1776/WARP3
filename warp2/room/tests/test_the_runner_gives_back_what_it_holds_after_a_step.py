# WARP3/warp2/room/tests/test_the_runner_gives_back_what_it_holds_after_a_step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_runner_gives_back_what_it_holds_after_a_step.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/room/inline.py (_give_back); warp2/room/lets_go.py (Holdings);
#              warp2/models/free_card.py (_put_down_the_eye, stood in for).
#  Description:
#    THE RUNNER'S GIVE-BACK LETS GO OF EVERYTHING IT HOLDS AND CAN GET BACK. Seen live 2026-12-13: review_research
#    grew the runner 4.4 -> 23.2 GB, the give-back let go 1.3 GB (only the Eye and the collector), and every child
#    step was then refused for room for hours. The give-back runs between pieces of work, so what is told to
#    lets_go.HOLDINGS - the calm holdings too (networks at rest) - is let go as well as the Eye.
#  User intention (Andrew, 2026-11-26 21:36): "The memory should be able to be adaptive moment to moment".
#    BUILD_LOG 2911.
# ============================================================================
"""The inline give-back lets go of the Eye and of every holding, calm ones included."""
from warp2.room import inline, lets_go


class _Held:
    """Intention: a stand-in for something held that can be got back."""

    def __init__(self, size: int) -> None:
        """Intention: how many bytes it holds now."""
        self.size = size


def test_the_give_back_lets_go_of_calm_holdings_and_the_eye(monkeypatch):
    """Intention: a calm holding (only let go between pieces of work) and a plain one both go; the Eye goes too."""
    from warp2.models import free_card
    eye = []
    monkeypatch.setattr(free_card, "_put_down_the_eye", lambda save=True: eye.append(save) or True)
    holdings = lets_go.Holdings()
    monkeypatch.setattr(lets_go, "HOLDINGS", holdings)
    calm, plain = _Held(5_000), _Held(7_000)

    def drop(h: _Held) -> int:
        """Intention: let the stand-in go; the bytes let go."""
        was, h.size = h.size, 0
        return was
    holdings.hold(calm, lambda h: h.size, drop, "networks at rest", calm=True)
    holdings.hold(plain, lambda h: h.size, drop, "relation tables")
    inline._give_back()
    assert eye == [True]
    assert calm.size == 0
    assert plain.size == 0
