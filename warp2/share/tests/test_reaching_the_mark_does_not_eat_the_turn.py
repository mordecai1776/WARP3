# WARP3/warp2/share/tests/test_reaching_the_mark_does_not_eat_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/tests/test_reaching_the_mark_does_not_eat_the_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/share/feed.py (FeedWriter), warp2/share/home.py (ShareHome), warp2/share/sides_view.py
#              (ShareSides), warp2/graph_play/sides.py (PUBLIC).
#  Description:
#    The feed's seconds are for reading: a lane that takes longer to reach the first entry after the mark than the
#    whole turn has (as the live lane's held-small segment did - 33.5 s against 30 s) still has its facts read and
#    written for the turn's seconds from that first entry, and how long the reaching took is said. The turn still ends
#    on time once reading has begun. The share step says it is behind while more of the lane waits than a turn reads.
#  User intention (Andrew, 2026-11-23 19:33: "Then get it to update it" - the public KG feed on GitHub stalled).
#    BUILD_LOG 2221.
# ============================================================================
from __future__ import annotations

from warp2.graph_play.sides import PUBLIC
from warp2.share.feed import FeedWriter
from warp2.share.home import ShareHome
from warp2.share.sides_view import ShareSides


class _Clock:
    """Intention: a clock the lane moves - reaching the mark takes `reach` seconds, each entry after it `each`."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class _SlowToReach:
    """Intention: a lane of public facts whose first entry after the mark costs more than the turn has."""

    def __init__(self, clock: _Clock, count: int, reach: float, each: float) -> None:
        self.clock, self.count, self.reach, self.each = clock, count, reach, each

    def _facts_after(self, mark):
        self.clock.now += self.reach
        for seq in range(mark + 1, self.count):
            self.clock.now += self.each
            yield {"seq": seq, "fact": "assert", "row": {"key": f"k{seq}", "subject": "concept:cat", "relation": "has",
                                                          "attr": f"a{seq}", "value": seq}}

    def payload(self, row):
        raise KeyError(row)

    def _stood(self, key):
        return None


def _home(tmp_path):
    return ShareHome(tmp_path / "WARP3", tmp_path / "state", machine="a", share_dir=tmp_path / "share")


def test_a_lane_slow_to_reach_its_mark_is_still_read_for_the_turn(tmp_path):
    clock = _Clock()
    lane = _SlowToReach(clock, count=1000, reach=33.5, each=0.1)
    wrote = FeedWriter(lane, _home(tmp_path), sides=ShareSides({"concept:cat": PUBLIC}), clock=clock).write(30.0)
    assert 33.5 <= wrote["seconds_to_reach_the_mark"] <= 33.6
    assert 290 <= wrote["read"] <= 302 and wrote["written"] == wrote["read"]     # 30 s of reading at 0.1 s an entry
    assert clock.now <= 33.6 + 30.0 + 0.1                                      # and it ends on time once reading began


def test_the_next_turn_carries_on_from_where_this_one_stopped(tmp_path):
    clock, home = _Clock(), _home(tmp_path)
    sides = ShareSides({"concept:cat": PUBLIC})
    first = FeedWriter(_SlowToReach(clock, 1000, 33.5, 0.1), home, sides=sides, clock=clock).write(30.0)
    second = FeedWriter(_SlowToReach(clock, 1000, 33.5, 0.1), home, sides=sides, clock=clock).write(30.0)
    assert second["to_seq"] > first["to_seq"] and second["chunk"] == first["chunk"] + 1
    assert int(home.marks()["written_seq"]) == second["to_seq"]


def test_the_share_step_is_behind_while_more_waits_than_a_turn_reads(tmp_path):
    from types import SimpleNamespace
    from warp2.work.side.share import ShareStep
    root, state = tmp_path / "WARP3", tmp_path / "state"
    end = {"seq": 5000}
    lane = SimpleNamespace(_last_entry=lambda: end)
    step = ShareStep(SimpleNamespace(root=root, state=state, loop=SimpleNamespace(store=SimpleNamespace(lane=lane))))
    assert not step.behind()                                   # a feed not begun is not behind
    home = ShareHome(root, state)
    home.keep_marks({"written_seq": 1000, "last_turn_read": 300})
    assert step.behind()                                       # 4,000 waiting, a turn reads 300
    home.keep_marks({"written_seq": 4800, "last_turn_read": 300})
    assert not step.behind()                                   # what waits fits in one turn
