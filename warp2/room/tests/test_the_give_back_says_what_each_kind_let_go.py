# WARP3/warp2/room/tests/test_the_give_back_says_what_each_kind_let_go.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_give_back_says_what_each_kind_let_go.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/room/inline.py (InlineGrowth, _give_back); warp2/room/lets_go.py (Holdings);
#              warp2/models/free_card.py (_put_down_the_eye, stood in for).
#  Description:
#    THE GIVE-BACK SPLIT BY KIND, ON THE STEP'S OWN LINE. review_research grew the runner 4.4 -> 23.2 GB and the
#    give-back left 21.9 GB held, with nothing saying which holder kept it. Now the step's line says, kind by
#    kind, what each holding told to HOLDINGS let go and what each still holds after the give-back; growth that
#    neither names is held by something never told. With no give-back the split is None (unknown, never nought).
#  User intention (Andrew, 2026-11-26 21:36): "The memory should be able to be adaptive moment to moment".
#    BUILD_LOG 2912; Muse 3695.
# ============================================================================
"""The inline give-back names, kind by kind, what was let go and what stayed."""
from warp2.room import inline, lets_go

MB = 2**20


class _Held:
    """Intention: a stand-in for something held that can be got back."""

    def __init__(self, size: int) -> None:
        """Intention: how many bytes it holds now."""
        self.size = size


class _Budget:
    """Intention: a room reading with a fixed amount of new room."""

    def __init__(self, new: int) -> None:
        """Intention: the room left, in bytes."""
        self.new = new

    def reading(self, held=False) -> dict:
        """Intention: the one field InlineGrowth reads."""
        return {"new": self.new}


class _Peaks:
    """Intention: where a step's growth would be kept; nothing to keep here."""

    def record(self, verb, grew) -> None:
        """Intention: kept nowhere."""


def test_the_runner_give_back_says_what_went_and_what_stayed(monkeypatch):
    """Intention: a holding that lets go shows under let_go_mb; one that will not shows under still_held_mb."""
    from warp2.models import free_card
    monkeypatch.setattr(free_card, "_put_down_the_eye", lambda save=True: True)
    holdings = lets_go.Holdings()
    monkeypatch.setattr(lets_go, "HOLDINGS", holdings)
    tables, stuck = _Held(300 * MB), _Held(900 * MB)

    def drop(h: _Held) -> None:
        """Intention: let the stand-in go."""
        h.size = 0
    holdings.hold(tables, lambda h: h.size, drop, "relation tables", calm=True)
    holdings.hold(stuck, lambda h: h.size, lambda h: None, "judge models")
    said = inline._give_back()
    assert dict(said["let_go"]) == {"relation tables": 300 * MB, "judge models": 900 * MB}
    assert dict(said["still_held"]) == {"judge models": 900 * MB}
    sizes = iter([(8192 * MB, None)])
    step = inline.InlineGrowth(_Peaks(), "review_research", budget=_Budget(0), give_back=lambda: said,
                               own=lambda: 7000 * MB)
    step.read = lambda: next(sizes)
    step.before, step.peak_before = 4096 * MB, None
    line = step.ended()
    assert line["give_back_by_kind"] == {"let_go_mb": {"relation tables": 300, "judge models": 900},
                                         "still_held_mb": {"judge models": 900}}


def test_with_no_give_back_the_split_is_unknown():
    """Intention: a step whose growth fit the room gives nothing back; its split is None, not an empty nought."""
    sizes = iter([(4200 * MB, None)])
    step = inline.InlineGrowth(_Peaks(), "learn_code", budget=_Budget(10**12), give_back=lambda: {"let_go": []},
                               own=lambda: 4200 * MB)
    step.read = lambda: next(sizes)
    step.before, step.peak_before = 4096 * MB, None
    assert step.ended()["give_back_by_kind"] is None
