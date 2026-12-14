# WARP3/warp2/room/tests/test_what_is_held_is_let_go_the_moment_memory_is_short.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_what_is_held_is_let_go_the_moment_memory_is_short.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/lets_go.py (Holdings, moment), warp2/room/budget.py (Budget), warp2/room/give_back.py
#              (OwnMemory), projects/behemoth_eye/eye/relations/book.py (RelationBook).
#  Description:
#    BUILD_LOG 2296. Checks: what a process holds and can get back is let go largest first and only as much as is
#    short; a holder that is gone is not counted or kept alive; one look (`moment`) lets go nothing while the
#    machine has room and the shortfall when it has not; giving memory back lets go of everything held first; an
#    Eye's relation book tells of the tables it works out, they are let go, and asked again they are the same.
#    BUILD_LOG 2931: the book's table is held as its pairs, and is compared kind by kind in full. The check
#    that a Gram's sums spill to disk was retired (archive/2026-12-14_relations_read_by_pair/retired_tests/):
#    since BUILD_LOG 2922 a Gram keeps its sums as pairs, which are small and are not spilled.
#  User intention (Andrew, 2026-11-26 21:36): "The memory should be able to be adaptive moment to moment".
# ============================================================================
from __future__ import annotations

import gc
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / "projects"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from warp2.room.budget import Budget  # noqa: E402
from warp2.room.lets_go import HOLDINGS, Holdings, moment  # noqa: E402


class _Holder:
    """Intention: something holding `size` bytes it can get back."""

    def __init__(self, size: int) -> None:
        self.size = size


def _drop(holder: _Holder) -> None:
    holder.size = 0


def test_the_largest_goes_first_and_only_as_much_as_is_short():
    holdings = Holdings()
    small, big, mid = _Holder(10), _Holder(100), _Holder(50)
    for holder, what in ((small, "small"), (big, "big"), (mid, "mid")):
        holdings.hold(holder, lambda h: h.size, _drop, what)
    assert holdings.held() == [("big", 100), ("mid", 50), ("small", 10)]
    done = holdings.let_go(120)
    assert done == {"freed": 150, "let_go": [("big", 100), ("mid", 50)]} and small.size == 10
    assert holdings.let_go()["let_go"] == [("small", 10)] and holdings.held() == []


def test_a_holder_that_is_gone_is_not_kept_alive_or_counted():
    holdings = Holdings()
    holder = _Holder(40)
    holdings.hold(holder, lambda h: h.size, _drop, "gone soon")
    del holder
    gc.collect()
    assert holdings.held() == [] and holdings.let_go() == {"freed": 0, "let_go": []}


def test_one_look_lets_go_nothing_with_room_and_the_shortfall_without():
    holdings = Holdings()
    a, b = _Holder(300), _Holder(200)
    holdings.hold(a, lambda h: h.size, _drop, "a")
    holdings.hold(b, lambda h: h.size, _drop, "b")
    roomy = Budget(free=lambda: 1000, owed=lambda: 400, held=lambda: 0)
    assert moment(roomy, holdings) == {"short": 0, "freed": 0, "let_go": []} and a.size == 300
    tight = Budget(free=lambda: 300, owed=lambda: 550, held=lambda: 0)
    done = moment(tight, holdings)
    assert done["short"] == 250 and done["let_go"] == [("a", 300)] and b.size == 200


def test_giving_memory_back_lets_go_of_what_is_held_first():
    from warp2.room.give_back import OwnMemory
    holder = _Holder(123)
    HOLDINGS.hold(holder, lambda h: h.size, _drop, "test holder")
    OwnMemory().give_back()
    assert holder.size == 0


def test_an_eyes_relation_tables_are_let_go_and_worked_out_again_the_same():
    from behemoth_eye.eye.relations.book import RelationBook
    book = RelationBook()
    gen = torch.Generator().manual_seed(0)
    for _ in range(8):
        book.saw({n: torch.rand(1, generator=gen) * 2 - 1 for n in ("a", "b", "c")})
    # Intention (BUILD_LOG 2931): the table is held as its pairs (relations/pair_table.py); each kind is compared in
    # full, as it was when the table itself was full.
    before = {k: v.dense().clone() for k, v in book.table().items()}
    book.reading()
    assert book.worked_out_bytes() > 0
    assert ("relation tables", book.worked_out_bytes()) in HOLDINGS.held()
    HOLDINGS.let_go()
    assert book._table is None and book._read is None and book.worked_out_bytes() == 0
    after = book.table()
    assert before and all(torch.equal(after[k].dense(), v) for k, v in before.items())


def test_a_childs_room_is_read_again_each_time_it_is_asked(monkeypatch):
    """Intention (BUILD_LOG 2301): a child handed a room sizes its work to what it holds now and what a new piece
    of work may take now - tighter when the machine got tight, wider when room came free - not to the number of
    its first second; when it cannot read itself, to the room it was handed."""
    from warp2.room import mine

    class _Room:
        def __init__(self, new: int) -> None:
            self.new = new

        def reading(self, held: bool = True) -> dict:
            return {"new": self.new}
    monkeypatch.delenv(mine.ROOM_ENV, raising=False)
    assert mine.my_room(_Room(5000)) == 5000                       # not a child: what new work may take now
    monkeypatch.setenv(mine.ROOM_ENV, "3000")
    assert mine.my_room(_Room(1000), held=2000) == 3000
    assert mine.my_room(_Room(0), held=2000) == 2000               # the machine got tight
    assert mine.my_room(_Room(9000), held=2000) == 11000           # room came free
    monkeypatch.setattr(mine, "_held_by_me", lambda: None)
    assert mine.my_room(_Room(9000)) == 3000                       # cannot read itself: as handed


def test_what_needs_calm_is_let_go_only_between_pieces_of_work():
    """Intention (BUILD_LOG 2302): a holding that needs calm (a network's learning state, which a step in the
    middle of learning is using) is not offered to the beat and not let go by it; it goes when the process gives
    memory back between pieces of work."""
    holdings = Holdings()
    any_moment, needs_calm = _Holder(100), _Holder(500)
    holdings.hold(any_moment, lambda h: h.size, _drop, "any moment")
    holdings.hold(needs_calm, lambda h: h.size, _drop, "needs calm", calm=True)
    assert holdings.held() == [("any moment", 100)]
    assert holdings.let_go() == {"freed": 100, "let_go": [("any moment", 100)]} and needs_calm.size == 500
    assert holdings.let_go(calm=True)["let_go"] == [("needs calm", 500)] and needs_calm.size == 0


def test_every_networks_idle_learning_state_is_told_once_and_only_for_calm():
    import sys
    from behemoth_eye.pairs import rest

    class _Net:
        pass
    net = _Net()
    net.model = torch.nn.Linear(16, 16)
    net.optimizer = torch.optim.AdamW(net.model.parameters())
    net.model(torch.rand(2, 16)).sum().backward()
    net.optimizer.step()
    rest.enlist(net)
    told = sys.modules["_pop_rest_registry"].told
    assert told is not None and told.would_free() > 0
    assert "networks at rest" not in [what for what, _ in HOLDINGS.held()]     # never offered to the beat
    rest.learned(net)
    assert told.would_free() == 0                                              # learning this turn: not counted
